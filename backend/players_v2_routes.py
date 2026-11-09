from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from psycopg2.extras import RealDictCursor

from competition_names import competition_name
from db import get_connection
from features.match_profile import ESIK_DAKIKA, SATIR, SUTUN
from ingest.leagues import BY_KEY


# Potansiyel modeli bugünkü değeri girdi olarak kullanır; değer o günden beri 1,5 kattan fazla
# değiştiyse tahmin geçersizdir (yeniden eğitime kadar gösterilmez)
POTANSIYEL_GUNCEL = "p.market_value_eur BETWEEN pt.value_now_eur / 1.5 AND pt.value_now_eur * 1.5"


router = APIRouter(
    prefix="/api/v2/players",
    tags=["Oyuncular (v2)"]
)

Pozisyon = Literal["Goalkeeper", "Defender", "Midfield", "Attack"]


def _json(satir):
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in satir.items()}


def _sorgula(sorgu, parametreler):
    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sorgu, parametreler)
            return [_json(s) for s in cur.fetchall()]
    finally:
        conn.close()


def _oyuncu_var_mi(player_id):
    if not _sorgula("SELECT 1 FROM core.players WHERE id = %s;", (player_id,)):
        raise HTTPException(status_code=404, detail=f"Oyuncu bulunamadı: {player_id}")


@router.get("/search")
def search_players(
    q: str | None = Query(default=None, min_length=2, description="İsim (aksan duyarsız)"),
    position: Pozisyon | None = None,
    competition: str | None = Query(default=None, description="Lig anahtarı, ör. TUR1"),
    region: str | None = Query(default=None, description="top5, turkey, europe2, balkans, south_america"),
    age_min: int | None = Query(default=None, ge=14, le=50),
    age_max: int | None = Query(default=None, ge=14, le=50),
    max_value: int | None = Query(default=None, ge=0, description="En yüksek piyasa değeri (€)"),
    include_inactive: bool = Query(default=False, description="Emekli/kadrosuz oyuncuları da getir"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    kosullar = []
    parametreler = {"limit": limit, "offset": offset}

    if not include_inactive:
        kosullar.append("p.is_active")

    if q:
        # Benzerlik (yazım hatası toleransı) veya içerme
        kosullar.append("(p.search_name %% core.search_norm(%(q)s) "
                        "OR p.search_name LIKE '%%' || core.search_norm(%(q)s) || '%%')")
        parametreler["q"] = q

    if position:
        kosullar.append("p.position = %(position)s")
        parametreler["position"] = position

    if competition:
        kosullar.append("c.key = %(competition)s")
        parametreler["competition"] = competition

    if region:
        kosullar.append("c.region = %(region)s")
        parametreler["region"] = region

    if age_min is not None:
        kosullar.append("p.date_of_birth <= (current_date - make_interval(years => %(age_min)s))")
        parametreler["age_min"] = age_min

    if age_max is not None:
        kosullar.append("p.date_of_birth > (current_date - make_interval(years => %(age_max)s + 1))")
        parametreler["age_max"] = age_max

    if max_value is not None:
        kosullar.append("p.market_value_eur <= %(max_value)s")
        parametreler["max_value"] = max_value

    where = ("WHERE " + " AND ".join(kosullar)) if kosullar else ""
    siralama = (
        "similarity(p.search_name, core.search_norm(%(q)s)) DESC, p.market_value_eur DESC NULLS LAST"
        if q else "p.market_value_eur DESC NULLS LAST, p.name"
    )

    sorgu = f"""
        SELECT p.id, p.name, p.date_of_birth,
               date_part('year', age(p.date_of_birth))::int AS age,
               p.position, p.sub_position, p.nationality, p.foot, p.height_cm,
               p.market_value_eur, p.contract_until, p.is_active, p.last_seen_date,
               p.tm_id, p.fotmob_id,
               cl.name AS club, c.key AS competition_key, c.name AS competition,
               c.country, c.region, c.data_level,
               count(*) OVER () AS total
        FROM core.players p
        LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        {where}
        ORDER BY {siralama}
        LIMIT %(limit)s OFFSET %(offset)s;
    """

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sorgu, parametreler)
            satirlar = cur.fetchall()
    finally:
        conn.close()

    toplam = satirlar[0]["total"] if satirlar else 0

    return {
        "ok": True,
        "total": toplam,
        "limit": limit,
        "offset": offset,
        "players": [_json({k: v for k, v in s.items() if k != "total"}) for s in satirlar],
    }


@router.get("/{player_id}")
def get_player_route(player_id: int):
    """Web ucu: profil + Bundesliga sezon koşu toplamı."""

    return get_player(player_id, bundesliga=True)


def get_player(player_id: int, bundesliga: bool = False):
    """Profil: kimlik, kulüp, lig, veri seviyesi, pozisyonlar, güncel sezon, aktif sakatlık.

    bundesliga=True yalnız web ucunda: asistan bu fonksiyonu doğrudan çağırıyor ve 8.8 ölçümü bitene kadar
    asistanın cevabı değişmemeli (koşu cümleleri yalnız Premier Lig için yazılmış).
    """

    satirlar = _sorgula(
        """
        SELECT p.id, p.name, p.date_of_birth, date_part('year', age(p.date_of_birth))::int AS age,
               p.nationality, p.position, p.sub_position, p.foot, p.height_cm,
               p.contract_until, p.market_value_eur, p.is_active, p.last_seen_date,
               p.tm_id, p.fotmob_id,
               cl.id AS club_id, cl.name AS club,
               c.key AS competition_key, c.name AS competition, c.country, c.region,
               c.tier, c.data_level
        FROM core.players p
        LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        WHERE p.id = %s;
        """,
        (player_id,),
    )

    if not satirlar:
        raise HTTPException(status_code=404, detail=f"Oyuncu bulunamadı: {player_id}")

    oyuncu = satirlar[0]

    oyuncu["positions"] = _sorgula(
        "SELECT position, label, matches, is_main, pitch_x, pitch_y FROM core.player_positions "
        "WHERE player_id = %s ORDER BY is_main DESC, matches DESC NULLS LAST;",
        (player_id,),
    )

    # En güncel FotMob sezonu (per-90 ve yüzdelik dilimlerle)
    guncel = _sorgula(
        "SELECT league_ref, season, minutes, stats FROM core.player_season_stats "
        "WHERE player_id = %s AND source = 'fotmob' ORDER BY season DESC, updated_at DESC LIMIT 1;",
        (player_id,),
    )
    oyuncu["current_season"] = guncel[0] if guncel else None
    # FotMob sezonunda koşu yoksa aynı sezonun Bundesliga koşu toplamı (bundesliga.com) eklenir
    sezon = oyuncu["current_season"]
    if bundesliga and sezon and "physical_metrics_distance_covered" not in (sezon["stats"] or {}):
        if bl := bundesliga_kosu(player_id, sezon["season"]):
            sezon["stats"] = {**(sezon["stats"] or {}), **bl}
            sezon["physical_source"] = "bundesliga"

    # Bitiş tarihi olmayan veya bugünden sonra biten sakatlık = şu an sakat
    aktif = _sorgula(
        "SELECT injury_raw, body_part, category, date_from, date_until, days_out FROM core.player_injuries "
        "WHERE player_id = %s AND date_from <= current_date "
        "AND (date_until IS NULL OR date_until >= current_date) "
        "ORDER BY date_from DESC LIMIT 1;",
        (player_id,),
    )
    oyuncu["current_injury"] = aktif[0] if aktif else None

    risk = _sorgula(
        "SELECT p_injury_180, p_injury_365, percentile, model, factors, computed_at "
        "FROM core.player_injury_risk WHERE player_id = %s;",
        (player_id,),
    )
    oyuncu["injury_risk"] = risk[0] if risk else None

    deger = _sorgula(
        # Oran güncel piyasa değerine göre: adil değer modeli piyasa değerini girdi olarak kullanmaz
        "SELECT v.fair_value_eur, p.market_value_eur, "
        "       v.fair_value_eur::float8 / NULLIF(p.market_value_eur, 0) AS ratio, v.confidence, v.factors, v.computed_at "
        "FROM core.player_valuation v JOIN core.players p ON p.id = v.player_id WHERE v.player_id = %s;",
        (player_id,),
    )
    oyuncu["valuation"] = deger[0] if deger else None

    potansiyel = _sorgula(
        f"SELECT p.market_value_eur AS value_now_eur, round(p.market_value_eur * pt.growth_factor) AS value_2y_eur, "
        f"       pt.growth_factor, pt.percentile, pt.factors "
        f"FROM core.player_potential pt JOIN core.players p ON p.id = pt.player_id "
        f"WHERE pt.player_id = %s AND {POTANSIYEL_GUNCEL};",
        (player_id,),
    )
    oyuncu["potential"] = potansiyel[0] if potansiyel else None

    rol = _sorgula("SELECT position_group, probability, role FROM core.player_roles WHERE player_id = %s;", (player_id,))
    oyuncu["role"] = rol[0] if rol else None

    return {"ok": True, "player": oyuncu}


@router.get("/{player_id}/history")
def get_player_history(player_id: int):
    """Değer geçmişi, transferler, sezon özetleri (tüm kaynaklar), sakatlık geçmişi."""

    _oyuncu_var_mi(player_id)

    sezonlar = _sorgula(
        "SELECT source, league_ref, season, minutes, stats FROM core.player_season_stats "
        "WHERE player_id = %s ORDER BY season DESC, minutes DESC NULLS LAST;",
        (player_id,),
    )

    for s in sezonlar:
        s["league"] = competition_name(s["league_ref"])

    return {
        "ok": True,
        "market_values": _sorgula(
            "SELECT date, value_eur, club_name FROM core.player_market_values "
            "WHERE player_id = %s ORDER BY date;",
            (player_id,),
        ),
        "transfers": _sorgula(
            "SELECT date, season, from_club_name, to_club_name, fee_eur, market_value_eur "
            "FROM core.player_transfers WHERE player_id = %s ORDER BY date DESC NULLS LAST;",
            (player_id,),
        ),
        "seasons": sezonlar,
        "injuries": _sorgula(
            "SELECT season, injury_raw, body_part, category, severity, date_from, date_until, days_out, games_missed "
            "FROM core.player_injuries WHERE player_id = %s ORDER BY date_from DESC NULLS LAST;",
            (player_id,),
        ),
    }


@router.get("/{player_id}/matches")
def get_player_matches(player_id: int, limit: int = Query(default=60, ge=1, le=200)):
    """Son maçlar (FotMob). rating NULL ise o ligde detaylı veri yoktur."""

    _oyuncu_var_mi(player_id)

    maclar = _sorgula(
        "SELECT match_id, date, league_ref, league_name, is_home, minutes, "
        "goals, assists, yellow_cards, red_cards, rating, on_bench "
        "FROM core.player_matches WHERE player_id = %s ORDER BY date DESC NULLS LAST LIMIT %s;",
        (player_id, limit),
    )

    for m in maclar:
        m["league"] = competition_name(m["league_ref"], yedek=m.pop("league_name"))

    return {"ok": True, "matches": maclar}


@router.get("/{player_id}/shots")
def get_player_shots(player_id: int):
    """Güncel sezon şut haritası. x: 0-105 (kaleye doğru), y: 0-68."""

    _oyuncu_var_mi(player_id)

    return {
        "ok": True,
        "shots": _sorgula(
            "SELECT shot_id, season, minute, x, y, xg, xgot, result, shot_type, situation "
            "FROM core.player_shots WHERE player_id = %s ORDER BY minute;",
            (player_id,),
        ),
    }

GRUPLAR = {
    "goalkeeping": ["saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions", "punches"],
    "passing": ["passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa"],
    "attack": ["touches", "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed"],
    "defense": ["tackles", "interceptions", "recoveries", "clearances", "blocks", "dribbled_past"],
    "duels": ["duels_won", "ground_duels", "aerial_duels", "was_fouled", "fouls"],
    "physical": ["distance", "running_distance", "sprint_distance", "sprints", "top_speed"],
}
GRUP_SIRASI = {"GK": ["goalkeeping", "passing", "physical"]}
GRUP_SIRASI_DIGER = ["passing", "attack", "defense", "duels", "physical"]
EN_BUYUK_ISTATISTIK = {"top_speed"}       # 90 dk değeri yok; dönemin en büyüğü "value"da


def _gosterilir(v):
    return bool(v) and (v.get("p90") is not None or v.get("value") is not None)


def bundesliga_kosu(player_id, sezon=None):
    """Oyuncunun Bundesliga koşu toplamı (physical_metrics_* anahtarları); sezon verilmezse en yenisi. Yoksa None."""

    satir = _sorgula(
        "SELECT stats FROM core.player_season_stats WHERE player_id = %s AND source = 'bundesliga' "
        "AND (%s::text IS NULL OR season = %s) ORDER BY season DESC, updated_at DESC LIMIT 1;",
        (player_id, sezon, sezon),
    )
    if not satir:
        return None
    return {k: v for k, v in (satir[0]["stats"] or {}).items() if k.startswith("physical_metrics_")} or None


def bundesliga_12m(bl):
    """Bundesliga sezon toplamı → 12 ay profilinin koşu anahtarları (kaynak etiketiyle)."""

    if not bl:
        return {}
    sonuc = {}
    for anahtar, ad in (("physical_metrics_distance_covered", "distance"), ("physical_metrics_number_of_sprints", "sprints")):
        if (x := bl.get(anahtar)) and x.get("per90") is not None:
            sonuc[ad] = {"p90": x["per90"], "percentile": x.get("pct90"), "source": "bundesliga"}
    if (x := bl.get("physical_metrics_topspeed")) and x.get("value") is not None:
        sonuc["top_speed"] = {"p90": None, "value": x["value"], "percentile": x.get("pct90"), "source": "bundesliga"}
    return sonuc


def _sezonda_kosu_var(player_id):
    """FotMob sezon istatistiğinde koşu varsa profil onu gösterir; maç profilindeki fiziksel grup tekrar olmasın."""

    # Profilin "current_season" ile aynı satır: en yeni FotMob sezonu, eşitlikte en son güncellenen
    satir = _sorgula(
        "SELECT stats ? 'physical_metrics_distance_covered' AS var FROM core.player_season_stats "
        "WHERE player_id = %s AND source = 'fotmob' ORDER BY season DESC, updated_at DESC LIMIT 1;",
        (player_id,),
    )
    return bool(satir and satir[0]["var"])


def fiziksel_maclar(cur, player_id, n=5, kaynak="fotmob"):
    """Oyuncunun koşu verisi olan son n maçı, yeniden eskiye (rakip adı team_matches'ten)."""

    cur.execute(
        """
        SELECT s.date, s.competition_ref, tm.opponent_name, s.minutes, s.distance, s.sprints, s.top_speed
        FROM core.match_player_stats s
        LEFT JOIN core.team_matches tm ON tm.source = s.source AND tm.match_id = s.match_id AND tm.team_ref = s.team_ref
        WHERE s.source = %s AND s.player_id = %s AND s.distance IS NOT NULL
        ORDER BY s.date DESC NULLS LAST, s.match_id DESC LIMIT %s;
        """,
        (kaynak, player_id, n),
    )
    return [{"date": None if d is None else str(d), "competition": lig, "competition_name": competition_name(lig),
             "opponent": rakip, "minutes": dk, "distance": mesafe, "sprints": sprint, "top_speed": hiz}
            for d, lig, rakip, dk, mesafe, sprint, hiz in cur.fetchall()]


def _isi_haritasi(izgara, ort, mac_sayisi):
    if not mac_sayisi or not izgara:
        return None

    return {"grid": izgara, "cols": SUTUN, "rows": SATIR, "avg": ort, "matches": mac_sayisi}


def sezon_etiketi(season, competition_ref):
    """Sezon kimliğini (başlangıç yılı) gösterim etiketine çevirir; Güney Amerika ligleri takvim yılıdır."""

    if season is None:
        return None

    lig = BY_KEY.get(competition_ref)

    if lig is not None and lig.region == "south_america":
        return str(season + 1)

    return f"{season}/{(season + 1) % 100:02d}"


def son_maclar(cur, player_id, n=5):
    """Oyuncunun FotMob maç satırları, yeniden eskiye (asistanın "son maçlarda nasıl" cevabı için)."""

    cur.execute(
        "SELECT date, competition_ref, minutes, rating, goals, assists, xg FROM core.match_player_stats "
        "WHERE source = 'fotmob' AND player_id = %s AND minutes > 0 AND date IS NOT NULL "
        "ORDER BY date DESC, match_id DESC LIMIT %s;",
        (player_id, n),
    )
    return [{"date": str(d), "competition": lig, "competition_name": competition_name(lig), "minutes": dk, "rating": r, "goals": g, "assists": a, "xg": xg}
            for d, lig, dk, r, g, a, xg in cur.fetchall()]


@router.get("/{player_id}/physical-matches")
def get_player_physical_matches(player_id: int, n: int = Query(default=5, ge=1, le=20)):
    """Koşu verisi olan son maçlar (şimdilik yalnız Premier Lig): km, sprint, en yüksek hız."""

    _oyuncu_var_mi(player_id)
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            return {"ok": True, "matches": fiziksel_maclar(cur, player_id, n)}
    finally:
        conn.close()


@router.get("/{player_id}/match-profile")
def get_player_match_profile(player_id: int):
    """Maç istatistikleri özeti (90 dk değeri, yüzdelik) ve ısı haritası; oyuncunun kulübünün liginin son sezonu."""

    _oyuncu_var_mi(player_id)

    satirlar = _sorgula(
        "SELECT pmp.*, coalesce(pmp.season = (SELECT max(tm.season) FROM core.team_matches tm "
        "                                     WHERE tm.source = 'fotmob' AND tm.competition_ref = pmp.competition_ref), "
        "                       false) AS guncel "
        "FROM core.player_match_profile pmp "
        "JOIN core.players p ON p.id = pmp.player_id "
        "LEFT JOIN core.clubs c ON c.id = p.current_club_id "
        "WHERE pmp.player_id = %s "
        "ORDER BY CASE WHEN pmp.competition_ref = c.competition_key THEN 0 ELSE 1 END, "
        "         pmp.season DESC, pmp.minutes DESC LIMIT 1;",
        (player_id,),
    )

    if not satirlar:
        return {
            "ok": True,
            "coverage": {"stats": False, "heatmap": False},
            "season": None, "season_label": None, "competition": None, "competition_name": None, "current": False, "club_id": None, "position_group": None,
            "matches": None, "minutes": None, "peer_count": None, "min_minutes": None,
            "groups": None, "heatmap": None,
        }

    s = satirlar[0]
    istatistikler = s["stats"] or {}
    sira = GRUP_SIRASI.get(s["position_group"], GRUP_SIRASI_DIGER)
    gruplar = []

    if "physical" in sira and _sezonda_kosu_var(player_id):
        sira = [g for g in sira if g != "physical"]

    for grup in sira:
        liste = [
            {"key": k, "p90": v["p90"], "pct": v.get("pct"), "percentile": v.get("percentile"),
             **({"value": v.get("value")} if k in EN_BUYUK_ISTATISTIK else {})}
            for k in GRUPLAR[grup]
            if _gosterilir(v := istatistikler.get(k))
        ]
        if liste:
            gruplar.append({"key": grup, "stats": liste})

    sezon = _isi_haritasi(s["heat_season"], s["avg_season"], s["heat_matches_season"])
    son5 = _isi_haritasi(s["heat_last5"], s["avg_last5"], s["heat_matches_last5"])

    return {
        "ok": True,
        "coverage": {"stats": bool(gruplar), "heatmap": sezon is not None},
        "season": s["season"], "season_label": sezon_etiketi(s["season"], s["competition_ref"]),
        "competition": s["competition_ref"],
        "competition_name": competition_name(s["competition_ref"]), "current": s["guncel"], "club_id": s["club_id"],
        "position_group": s["position_group"], "matches": s["matches"], "minutes": s["minutes"],
        "peer_count": s["peer_count"], "min_minutes": ESIK_DAKIKA,
        "groups": gruplar,
        "heatmap": {"season": sezon, "last5": son5} if sezon else None,
    }


@router.get("/{player_id}/profile-12m")
def get_player_profile_12m_route(player_id: int):
    """Web ucu: 12 ay profili + maçta koşu yoksa Bundesliga sezon toplamı."""

    return get_player_profile_12m(player_id, bundesliga=True)


def get_player_profile_12m(player_id: int, bundesliga: bool = False):
    """Son 12 ayın profili: 90 dk değerleri, yüzdelikler, lig kırılımı, ısı haritası, bölgeler, son maçlar.

    bundesliga=True yalnız web ucunda (asistan doğrudan çağırıyor; bkz. get_player).
    """

    _oyuncu_var_mi(player_id)

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT id, name FROM core.players WHERE id = %s;", (player_id,))
            oyuncu = cur.fetchone()
            cur.execute(
                "SELECT pp.*, c.name AS club_name FROM core.player_profile_12m pp "
                "LEFT JOIN core.clubs c ON c.id = pp.club_id WHERE pp.player_id = %s;",
                (player_id,),
            )
            s = cur.fetchone()

        with conn.cursor() as cur:
            recent = son_maclar(cur, player_id)
    finally:
        conn.close()

    temel = {"ok": True, "player": {"id": oyuncu["id"], "name": oyuncu["name"]}, "min_minutes": ESIK_DAKIKA}

    if s is None:
        return {
            **temel,
            "coverage": {"stats": False, "heatmap": False},
            "window": None, "competition": None, "competition_name": None, "club": None, "position_group": None,
            "matches": None, "minutes": None, "peer_count": None,
            "leagues": [], "stats": None, "heat": None, "zones": None, "recent": recent,
        }

    istatistikler = {k: v for k, v in (s["stats"] or {}).items() if _gosterilir(v)}
    if bundesliga and not set(istatistikler) & {"distance", "sprints", "top_speed"}:   # maçta koşu yok: Bundesliga
        istatistikler.update(bundesliga_12m(bundesliga_kosu(player_id)))
    heat = _isi_haritasi(s["heat"], None, s["heat_matches"])
    heat = {k: v for k, v in heat.items() if k != "avg"} if heat else None

    return {
        **temel,
        "coverage": {"stats": bool(istatistikler), "heatmap": heat is not None},
        "window": {"start": s["window_start"].isoformat(), "end": s["window_end"].isoformat()},
        "competition": s["competition_ref"], "competition_name": competition_name(s["competition_ref"]),
        "club": {"id": s["club_id"], "name": s["club_name"]} if s["club_id"] is not None else None,
        "position_group": s["position_group"], "matches": s["matches"], "minutes": s["minutes"],
        "peer_count": s["peer_count"],
        "leagues": [{**lig, "competition_name": competition_name(lig["competition_ref"])} for lig in s["leagues"] or []],
        "stats": istatistikler,
        "heat": heat,
        "zones": s["zones"] if heat else None,
        "recent": recent,
    }


LIG_ELO_FARKI = 100
DEGER_KATI = 4


def ayni_seviyede(hedef, aday):
    """Benzer oyuncu hedefle aynı seviyede mi: ligi ±100 Elo, değeri ¼–4 kat içinde.

    Benzerlik oyun tarzına bakar, seviyeye bakmaz (Haaland → Kolombiya ligindeki bir forvet).
    Bilgisi eksik aday elenmez: bilinmeyen, "farklı seviye" demek değildir.
    """

    he, ae = hedef.get("league_elo"), aday.get("league_elo")
    if he is not None and ae is not None and abs(he - ae) > LIG_ELO_FARKI:
        return False

    hv, av = hedef.get("market_value_eur"), aday.get("market_value_eur")
    if hv and av and not hv / DEGER_KATI <= av <= hv * DEGER_KATI:
        return False

    return True


_SEVIYE_SUTUNLARI = """
    q.market_value_eur,
    (SELECT mean_elo FROM core.league_strength ls
      WHERE ls.league_ref = cl.competition_key ORDER BY season DESC LIMIT 1) AS league_elo
"""


@router.get("/{player_id}/similar")
def get_similar_players(player_id: int, limit: int = Query(default=10, ge=1, le=50),
                        level: Literal["same", "all"] = "same"):
    """Oyun profiline göre en benzer oyuncular (aynı pozisyon grubu).

    level=same: sadece benzer seviyedekiler (lig gücü + piyasa değeri), level=all: hepsi.
    Kayıtlı en yakın 50 aday süzülür; aynı seviyede az aday kalabilir.
    """

    _oyuncu_var_mi(player_id)

    hedef = _sorgula(
        f"""
        SELECT {_SEVIYE_SUTUNLARI}
        FROM core.players q LEFT JOIN core.clubs cl ON cl.id = q.current_club_id
        WHERE q.id = %s;
        """,
        (player_id,),
    )[0]
    adaylar = _sorgula(
        f"""
        SELECT q.id, q.name, date_part('year', age(q.date_of_birth))::int AS age, q.position, q.sub_position,
               cl.name AS club, c.name AS competition, c.data_level,
               s.score, s.rank, v.fair_value_eur, v.confidence,
               {_SEVIYE_SUTUNLARI}
        FROM core.player_similar s
        JOIN core.players q ON q.id = s.similar_id
        LEFT JOIN core.clubs cl ON cl.id = q.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        LEFT JOIN core.player_valuation v ON v.player_id = q.id
        WHERE s.player_id = %s AND q.is_active
        ORDER BY s.rank;
        """,
        (player_id,),
    )

    secilen = [a for a in adaylar if level == "all" or ayni_seviyede(hedef, a)]
    model = _sorgula("SELECT model FROM core.player_similar WHERE player_id = %s LIMIT 1;", (player_id,))

    return {"ok": True, "level": level, "candidates": len(adaylar), "players": secilen[:limit],
            "model": model[0]["model"] if model else None}
