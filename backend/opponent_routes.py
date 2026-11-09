import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from psycopg2.extras import RealDictCursor

from db import get_connection
from ml.match_model import tahmin
from opponent import analiz
from opponent_play_veri import _df, oyun_verisi
from players_v2_routes import _json


router = APIRouter(prefix="/api/v2", tags=["Rakip analizi (v2)"])


def gorunen_ad(kulup_id_sutunu, yedek):
    """SQL ifadesi: FotMob'daki kulüp adı (Türkçe karakterli, kısa) varsa o, yoksa `yedek`.

    Sütun adları koddan gelir, kullanıcı girdisi değildir.
    """

    return (f"coalesce((SELECT f.team_name FROM core.team_matches f WHERE f.source = 'fotmob' "
            f"AND f.club_id = {kulup_id_sutunu} ORDER BY f.date DESC LIMIT 1), {yedek})")


def _temiz(deger):
    """numpy/pandas değerlerini JSON'a uygun hâle getirir (iç içe)."""

    if isinstance(deger, dict):
        return {k: _temiz(v) for k, v in deger.items()}
    if isinstance(deger, (list, tuple)):
        return [_temiz(v) for v in deger]
    if hasattr(deger, "isoformat"):
        return deger.isoformat()
    if hasattr(deger, "item"):
        return deger.item()
    if isinstance(deger, float) and pd.isna(deger):
        return None
    return deger


@router.get("/clubs/search")
def search_clubs(q: str = Query(..., min_length=2), limit: int = Query(default=8, ge=1, le=30)):
    """Takip edilen liglerdeki kulüpler (aksan duyarsız)."""

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT cl.id, {ad} AS name, c.key AS competition_key, c.name AS competition, c.country, c.data_level
                FROM core.clubs cl
                JOIN core.competitions c ON c.key = cl.competition_key
                WHERE core.search_norm(cl.name) LIKE '%%' || core.search_norm(%(q)s) || '%%'
                ORDER BY position(core.search_norm(%(q)s) IN core.search_norm(cl.name)), c.tier, cl.name
                LIMIT %(limit)s;
                """.replace("{ad}", gorunen_ad("cl.id", "cl.name")),
                {"q": q, "limit": limit},
            )
            return {"ok": True, "clubs": cur.fetchall()}
    finally:
        conn.close()


def kulup_bilgisi(cur, club_id):
    cur.execute(
        """
        SELECT cl.id, {ad} AS name, cl.tm_id, cl.fotmob_id, c.key AS competition_key, c.name AS competition,
               c.country, c.data_level,
               (SELECT round(elo) FROM core.club_ratings r
                WHERE (r.tm_club_id = cl.tm_id OR r.fotmob_team_id = cl.fotmob_id)
                ORDER BY r.last_match DESC NULLS LAST LIMIT 1) AS elo,
               (SELECT sum(market_value_eur) FROM core.players p WHERE p.current_club_id = cl.id AND p.is_active) AS squad_value_eur
        FROM core.clubs cl
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        WHERE cl.id = %s;
        """.replace("{ad}", gorunen_ad("cl.id", "cl.name")),
        (club_id,),
    )
    satir = cur.fetchone()

    if not satir:
        raise HTTPException(status_code=404, detail=f"Kulüp bulunamadı: {club_id}")

    return _json(satir)


def eksikler(cur, club_id):
    """FotMob'un son maç eksik listesi + Transfermarkt'ta şu an sakat görünen kadro oyuncuları."""

    cur.execute(
        """
        SELECT u.player_id, coalesce(p.name, u.name) AS name, u.type, u.expected_return, NULL::date AS until,
               u.as_of, p.position, p.sub_position, 'fotmob' AS source
        FROM core.team_unavailable u
        LEFT JOIN core.players p ON p.id = u.player_id
        WHERE u.club_id = %(c)s
        UNION ALL
        SELECT p.id, p.name, 'injury', NULL, i.date_until, i.date_from, p.position, p.sub_position, 'transfermarkt'
        FROM core.players p
        JOIN LATERAL (
            SELECT injury_raw, date_from, date_until FROM core.player_injuries
            WHERE player_id = p.id AND date_from <= current_date
              AND (date_until IS NULL OR date_until >= current_date)
            ORDER BY date_from DESC LIMIT 1
        ) i ON true
        WHERE p.current_club_id = %(c)s AND p.is_active
          -- Sakatlık başladıktan sonra maça çıktıysa Transfermarkt kaydı bayattır
          AND NOT EXISTS (
              SELECT 1 FROM core.match_players mp
              JOIN core.team_matches tm USING (source, match_id, team_ref)
              WHERE mp.player_id = p.id AND tm.date > i.date_from
          );
        """,
        {"c": club_id},
    )
    gorulen, sonuc = set(), []

    # FotMob satırları önce gelir (maç günü bilgisi daha güncel); aynı oyuncu ikinci kez eklenmez
    for s in cur.fetchall():
        anahtar = s["player_id"] or s["name"]
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(_json(s))

    return sonuc


def mac_verisi(cur, club_id, son):
    # Rakip adı kaynaklar arasında tek tip olsun diye kulüp tablosundan
    maclar = _df(
        cur,
        f"SELECT tm.*, {gorunen_ad('tm.opponent_club_id', 'oc.name')} AS opponent_core_name FROM core.team_matches tm "
        "LEFT JOIN core.clubs oc ON oc.id = tm.opponent_club_id "
        "WHERE tm.club_id = %s ORDER BY tm.date DESC LIMIT %s;",
        (club_id, son),
    )
    if not maclar.empty:
        maclar["opponent_name"] = maclar.pop("opponent_core_name").fillna(maclar.opponent_name)

    if maclar.empty:
        bos = pd.DataFrame()
        return maclar, bos, bos, bos

    anahtar = list(zip(maclar.source, maclar.match_id.astype(int), maclar.team_ref))
    ciftler = list({(s, m) for s, m, _ in anahtar})
    oyuncular = _df(
        cur,
        "SELECT mp.* FROM core.match_players mp "
        "JOIN unnest(%s::text[], %s::bigint[], %s::text[]) AS k(source, match_id, team_ref) "
        "USING (source, match_id, team_ref);",
        ([a[0] for a in anahtar], [a[1] for a in anahtar], [a[2] for a in anahtar]),
    )
    olaylar = _df(
        cur,
        "SELECT e.* FROM core.match_events e JOIN unnest(%s::text[], %s::bigint[]) AS k(source, match_id) "
        "USING (source, match_id);",
        ([c[0] for c in ciftler], [c[1] for c in ciftler]),
    )
    sutlar = _df(
        cur,
        "SELECT s.* FROM core.match_shots s JOIN unnest(%s::text[], %s::bigint[]) AS k(source, match_id) "
        "USING (source, match_id);",
        ([c[0] for c in ciftler], [c[1] for c in ciftler]),
    )
    return maclar, oyuncular, olaylar, sutlar


def takim_gucu(cur, club_id):
    """Tahmin girdisi: Elo + (varsa) lig içi hücum/savunma gücü."""

    cur.execute(
        """
        SELECT cl.id,
               (SELECT elo FROM core.club_ratings r WHERE r.tm_club_id = cl.tm_id OR r.fotmob_team_id = cl.fotmob_id
                ORDER BY r.last_match DESC NULLS LAST LIMIT 1) AS elo,
               s.league_ref, s.attack, s.defence, s.matches
        FROM core.clubs cl
        LEFT JOIN LATERAL (
            SELECT league_ref, attack, defence, matches FROM core.team_strength
            WHERE club_id = cl.id ORDER BY matches DESC LIMIT 1
        ) s ON true
        WHERE cl.id = %s;
        """,
        (club_id,),
    )
    satir = cur.fetchone()

    if not satir:
        raise HTTPException(status_code=404, detail=f"Kulüp bulunamadı: {club_id}")

    return {"elo": satir["elo"], "league": satir["league_ref"], "attack": satir["attack"],
            "defence": satir["defence"], "matches": satir["matches"]}


@router.get("/match/predict")
def predict_match(home: int = Query(..., description="Ev sahibi kulüp (core kimliği)"),
                  away: int = Query(..., description="Deplasman kulübü (core kimliği)")):
    """Galibiyet/beraberlik/mağlubiyet olasılığı, gol beklentisi, en olası skorlar."""

    if home == away:
        raise HTTPException(status_code=400, detail="Ev sahibi ve deplasman aynı kulüp olamaz")

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            ev, dep = takim_gucu(cur, home), takim_gucu(cur, away)
    finally:
        conn.close()

    if ev["elo"] is None or dep["elo"] is None:
        return {"ok": True, "prediction": None, "reason": "no_rating"}

    sonuc = tahmin(ev, dep)

    if sonuc is None:
        return {"ok": True, "prediction": None, "reason": "no_model"}

    return _temiz({"ok": True, "prediction": sonuc, "home": ev, "away": dep})


def takim_analizi(conn, club_id, last):
    """Kulüp bilgisi, eksikler, son `last` maçın analizi ve ham maç tabloları (taktik motoru da kullanır)."""

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        kulup = kulup_bilgisi(cur, club_id)
        kulup["strength"] = takim_gucu(cur, club_id)
        eksik = eksikler(cur, club_id)

    with conn.cursor() as cur:
        maclar, oyuncular, olaylar, sutlar = mac_verisi(cur, club_id, last)

        # Kulüpten ayrılmış oyuncular muhtemel 11'e girmesin
        ayrilan, eksik_ref = set(), set()
        if not oyuncular.empty:
            kimlikler = [int(x) for x in oyuncular.player_id.dropna().unique()]
            cur.execute(
                "SELECT id FROM core.players WHERE id = ANY(%s) AND current_club_id IS DISTINCT FROM %s;",
                (kimlikler, club_id),
            )
            giden = {r[0] for r in cur.fetchall()}
            eksik_id = {e["player_id"] for e in eksik if e["player_id"]}
            for ref, pid in zip(oyuncular.player_ref, oyuncular.player_id):
                if pd.notna(pid) and int(pid) in giden:
                    ayrilan.add(ref)
                if pd.notna(pid) and int(pid) in eksik_id:
                    eksik_ref.add(ref)
        cur.execute("SELECT player_ref FROM core.team_unavailable WHERE club_id = %s;", (club_id,))
        eksik_ref |= {r[0] for r in cur.fetchall()}

        sonuc = analiz(maclar, oyuncular, olaylar, sutlar, frozenset(eksik_ref), frozenset(ayrilan))             if not maclar.empty else None

        # Kilit oyunculara profil pozisyonu
        if sonuc and sonuc["key_players"]:
            ids = [o["player_id"] for o in sonuc["key_players"] if o["player_id"]]
            cur.execute("SELECT id, position, sub_position FROM core.players WHERE id = ANY(%s);", (ids,))
            poz = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
            for o in sonuc["key_players"]:
                o["position"], o["sub_position"] = poz.get(o["player_id"], (None, None))

    return {"club": kulup, "unavailable": eksik, "analysis": sonuc,
            "frames": (maclar, oyuncular, olaylar, sutlar), "excluded_refs": frozenset(eksik_ref | ayrilan)}


@router.get("/opponent/{club_id}")
def get_opponent(club_id: int, last: int = Query(default=10, ge=3, le=60, description="Son kaç maç")):
    conn = get_connection()

    try:
        t = takim_analizi(conn, club_id, last)
    finally:
        conn.close()

    return _temiz({"ok": True, "club": t["club"], "unavailable": t["unavailable"], "analysis": t["analysis"]})


@router.get("/opponent/{club_id}/physical")
def get_opponent_physical(club_id: int, mine: int | None = Query(default=None, description="Kendi kulübümüz (karşılaştırma için)")):
    """Maç başı takım koşusu, lig sırası, son 5 maç (yalnız koşu verisi olan liglerde; şimdilik Premier Lig)."""

    from takim_kosu import takim_kosu

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM core.clubs WHERE id = %s;", (club_id,))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Kulüp bulunamadı")

            takim = takim_kosu(cur, club_id, sezon_toplami=True)
            benim = takim_kosu(cur, mine, sezon_toplami=True) if mine is not None and mine != club_id else None
    finally:
        conn.close()

    return _temiz({"ok": True, "team": takim, "mine": benim})


@router.get("/opponent/{club_id}/play")
def get_opponent_play(club_id: int, last: int = Query(default=10, ge=3, le=60, description="Son kaç maç")):
    conn = get_connection()

    try:
        veri = oyun_verisi(conn, club_id, last)
    finally:
        conn.close()

    return _temiz({"ok": True, **veri})
