"""Takım maç verisini (rakip analizi için) core tablolarına yükler.

Kullanım:  python -m ingest.match_loader

Kaynaklar:
  - Kaggle/Transfermarkt: son GECMIS_SEZON sezon, takip edilen kulüplerin maçları
    (diziliş, ilk 11 + pozisyon adı, dakikalar, goller, kartlar). Şut/xG yok.
  - FotMob maç sayfaları (ingest.fotmob.matches): son iki sezon, takip edilen ligler
    (diziliş, saha konumlu ilk 11, reyting, olaylar, şut haritası, eksikler,
    oyuncu maç istatistikleri, ısı haritası dokunuşları).

Aynı maç iki kaynakta da varsa (takvim yılı ligleri: Kaggle Temmuz'a kadar, FotMob bu
sezonun tamamı) FotMob satırı tutulur. Her çalıştırmada tablolar baştan yazılır.
"""

import re

import duckdb
import pandas as pd
from psycopg2.extras import execute_values

from db import get_connection
from ingest.fotmob.matches import VERILER
from ingest.fotmob.oyuncu_mac import ISTATISTIK_SUTUNLARI
from ingest.fotmob.parsers import sezon_kimligi
from ingest.leagues import LEAGUES
from ingest.parquet_store import latest_snapshot
from ingest.paths import PARQUET_DIR
from ingest.runs import ingest_run


P = PARQUET_DIR / "kaggle_tm"
GECMIS_SEZON = 3          # Kaggle'dan alınacak son sezon sayısı
NORMAL_SURE = 90

_DIZILIS_RE = re.compile(r"^\s*(\d(?:-\d){2,4})")


def dizilis(ham):
    """'4-3-3 Attacking' → '4-3-3', '4-4-2 double 6' → '4-4-2'. Tanınmazsa None."""

    eslesme = _DIZILIS_RE.match(str(ham or ""))
    return eslesme.group(1) if eslesme else None


def dakika(minute_in, minute_out):
    """Oynanan süre (uzatmalar hariç normal süreye göre)."""

    if minute_in is None or pd.isna(minute_in):
        return None

    cikis = NORMAL_SURE if minute_out is None or pd.isna(minute_out) else min(int(minute_out), NORMAL_SURE)
    return max(0, cikis - min(int(minute_in), NORMAL_SURE))


def kaggle_olay_turu(tur, aciklama):
    """Kaggle olay türü + açıklama → (bizim tür, penaltı mı). Tanınmayan olay None."""

    aciklama = aciklama or ""

    if tur == "Goals":
        kendi = "Own-goal" in aciklama
        # ", Penalty, 1. Tournament Goal ..." — "Assist: , Penalty: Fouled player" penaltıyı kazanan
        penalti = aciklama.split("Assist:")[0].strip(" ,").startswith("Penalty")
        return ("own_goal" if kendi else "goal"), penalti

    if tur == "Cards":
        if "Second yellow" in aciklama:
            return "second_yellow", False
        if "Red card" in aciklama:
            return "red", False
        if "Yellow card" in aciklama:
            return "yellow", False

    return None, False


def _none(deger):
    try:
        if pd.isna(deger):
            return None
    except (TypeError, ValueError):
        pass
    return deger.item() if hasattr(deger, "item") else deger


# ---------------- eşleme tabloları ----------------

def eslemeler(cur):
    cur.execute("SELECT id, tm_id, fotmob_id FROM core.clubs;")
    kulupler = cur.fetchall()
    cur.execute("SELECT id, tm_id, fotmob_id FROM core.players WHERE tm_id IS NOT NULL OR fotmob_id IS NOT NULL;")
    oyuncular = cur.fetchall()

    return {
        "kulup": {**{f"tm:{t}": i for i, t, _ in kulupler if t}, **{f"fm:{f}": i for i, _, f in kulupler if f}},
        "oyuncu": {**{f"tm:{t}": i for i, t, _ in oyuncular if t}, **{f"fm:{f}": i for i, _, f in oyuncular if f}},
    }


# ---------------- FotMob ----------------

def _fotmob_oku():
    veriler = {"info": [], **{v: [] for v in VERILER}}

    for lg in LEAGUES:
        for veri in veriler:
            yol = latest_snapshot("fotmob", f"match_{veri}", lg.key) if lg.fotmob_id else None

            if yol is not None:
                df = pd.read_parquet(yol)
                if len(df):
                    veriler[veri].append(df)

    return {k: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for k, v in veriler.items()}


def fotmob_tablolari(veri):
    """Ham FotMob maç verisi → yüklenecek satırlar (club/player eşlemesi hariç)."""

    info, teams = veri["info"], veri["teams"]

    if info.empty:
        return {"matches": [], "players": [], "events": [], "shots": [], "unavailable": [],
                "player_stats": [], "touches": []}

    info = info.drop_duplicates("match_id", keep="last").set_index("match_id")
    teams = teams.drop_duplicates(["match_id", "team_fotmob_id"], keep="last")
    takim = {(r.match_id, r.team_fotmob_id): r for r in teams.itertuples()}
    maclar = []

    for mid, m in info.iterrows():
        for ev_mi, biz, rakip in ((True, m.home_fotmob_id, m.away_fotmob_id), (False, m.away_fotmob_id, m.home_fotmob_id)):
            t, r = takim.get((mid, biz)), takim.get((mid, rakip))
            maclar.append({
                "source": "fotmob", "match_id": int(mid),
                "team_ref": f"fm:{biz}", "team_name": m.home_name if ev_mi else m.away_name,
                "opponent_ref": f"fm:{rakip}", "opponent_name": m.away_name if ev_mi else m.home_name,
                "date": m.date, "season": sezon_kimligi(m.season), "competition_ref": m.competition_key,
                "is_home": ev_mi,
                "goals_for": _none(m.home_goals if ev_mi else m.away_goals),
                "goals_against": _none(m.away_goals if ev_mi else m.home_goals),
                "formation": dizilis(t.formation) if t is not None else None,
                "formation_raw": _none(t.formation) if t is not None else None,
                "coach": _none(t.coach) if t is not None else None,
                "xg_for": _none(t.xg) if t is not None else None,
                "xg_against": _none(r.xg) if r is not None else None,
                "possession": _none(t.possession) if t is not None else None,
                "shots_for": _none(t.shots) if t is not None else None,
                "shots_against": _none(r.shots) if r is not None else None,
            })

    oyuncular = [{
        "source": "fotmob", "match_id": int(o.match_id), "team_ref": f"fm:{o.team_fotmob_id}",
        "player_ref": f"fm:{o.player_fotmob_id}", "name": o.name, "starter": bool(o.starter),
        "position": None if _none(o.position_id) is None else str(int(o.position_id)),
        "x": _none(o.x), "y": _none(o.y),
        "minute_in": _none(o.minute_in), "minute_out": _none(o.minute_out),
        "minutes": dakika(_none(o.minute_in), _none(o.minute_out)), "rating": _none(o.rating),
    } for o in veri["lineups"].drop_duplicates(["match_id", "team_fotmob_id", "player_fotmob_id"]).itertuples()]

    olaylar = [{
        "source": "fotmob", "match_id": int(e.match_id), "team_ref": f"fm:{e.team_fotmob_id}", "type": e.type,
        "minute": _none(e.minute), "added": int(_none(e.added) or 0),
        "player_ref": f"fm:{int(e.player_fotmob_id)}" if _none(e.player_fotmob_id) else None,
        "assist_ref": f"fm:{int(e.assist_fotmob_id)}" if _none(e.assist_fotmob_id) else None,
        "situation": _none(e.situation), "penalty": bool(e.penalty),
    } for e in veri["events"].drop_duplicates().itertuples()]

    sutlar = [{
        "source": "fotmob", "match_id": int(s.match_id), "team_ref": f"fm:{s.team_fotmob_id}", "shot_id": int(s.shot_id),
        "player_ref": f"fm:{int(s.player_fotmob_id)}" if _none(s.player_fotmob_id) else None,
        "minute": _none(s.minute), "x": _none(s.x), "y": _none(s.y), "xg": _none(s.xg), "xgot": _none(s.xgot),
        "result": _none(s.result), "situation": _none(s.situation), "shot_type": _none(s.shot_type),
    } for s in veri["shots"].drop_duplicates("shot_id").itertuples()]

    # Maç bilgisi ortak; touches satırında takım yok, aynı maçtaki istatistik satırından alınır
    def kimlik(mid):
        return {"source": "fotmob", "date": info.at[mid, "date"], "season": sezon_kimligi(info.at[mid, "season"]),
                "competition_ref": info.at[mid, "competition_key"]}

    istatistik, takim_of = [], {}

    if not veri["player_stats"].empty:
        for p in veri["player_stats"].drop_duplicates(["match_id", "player_fotmob_id"], keep="last").to_dict("records"):
            if p["match_id"] not in info.index:
                continue
            satir = {k: _none(v) for k, v in p.items() if k not in ("team_fotmob_id", "player_fotmob_id")}
            takim_id = _none(p["team_fotmob_id"])
            satir.update(kimlik(p["match_id"]), match_id=int(p["match_id"]),
                         team_ref=None if takim_id is None else f"fm:{int(takim_id)}",
                         player_ref=f"fm:{int(p['player_fotmob_id'])}")
            istatistik.append(satir)
            takim_of[(satir["match_id"], satir["player_ref"])] = satir["team_ref"]

    dokunuslar = []

    touches = veri.get("touches")

    if touches is not None and not touches.empty:
        for t in touches.drop_duplicates(["match_id", "player_fotmob_id"], keep="last").to_dict("records"):
            if t["match_id"] not in info.index:
                continue
            ref = f"fm:{int(t['player_fotmob_id'])}"
            dokunuslar.append({
                **kimlik(t["match_id"]), "match_id": int(t["match_id"]), "player_ref": ref,
                "team_ref": takim_of.get((int(t["match_id"]), ref)),
                "xs": [float(x) for x in t["xs"]], "ys": [float(y) for y in t["ys"]],
            })

    # Takımın en son maçındaki eksik listesi (o maçta eksik yoksa liste boş kalır, eskisi taşınmaz)
    eksikler = []
    eksik = veri["unavailable"]

    if not eksik.empty:
        son_mac = {}
        for m in maclar:
            if m["date"] is not None and (m["team_ref"] not in son_mac or m["date"] > son_mac[m["team_ref"]][1]):
                son_mac[m["team_ref"]] = (m["match_id"], m["date"])

        for e in eksik.drop_duplicates(["match_id", "team_fotmob_id", "player_fotmob_id"]).itertuples():
            ref = f"fm:{e.team_fotmob_id}"
            if son_mac.get(ref, (None,))[0] != e.match_id:
                continue
            eksikler.append({
                "team_ref": ref, "player_ref": f"fm:{e.player_fotmob_id}", "name": e.name,
                "type": _none(e.type), "expected_return": _none(e.expected_return),
                "match_id": int(e.match_id), "as_of": son_mac[ref][1],
            })

    return {"matches": maclar, "players": oyuncular, "events": olaylar, "shots": sutlar, "unavailable": eksikler,
            "player_stats": istatistik, "touches": dokunuslar}


# ---------------- Kaggle ----------------

def _pq(tablo):
    return (P / f"{tablo}.parquet").as_posix()


def kaggle_tablolari(tm_kulupleri, son_sezon=None):
    """Takip edilen kulüplerin son GECMIS_SEZON sezondaki Kaggle maçları."""

    con = duckdb.connect()
    con.register("hedef", pd.DataFrame({"tm_id": sorted(tm_kulupleri)}))
    son_sezon = son_sezon or con.execute(f"SELECT max(season) FROM '{_pq('games')}'").fetchone()[0]
    ilk_sezon = son_sezon - GECMIS_SEZON + 1
    lig_anahtari = {lg.tm_code: lg.key for lg in LEAGUES if lg.tm_code}

    oyunlar = con.execute(
        f"""
        SELECT game_id, date, season, competition_id, home_club_id, away_club_id, home_club_name, away_club_name,
               home_club_goals, away_club_goals, home_club_formation, away_club_formation,
               home_club_manager_name, away_club_manager_name
        FROM '{_pq('games')}'
        WHERE season >= ? AND coalesce(competition_type, '') <> 'national_team_competition'
          AND home_club_goals IS NOT NULL
          AND (home_club_id IN (SELECT tm_id FROM hedef) OR away_club_id IN (SELECT tm_id FROM hedef))
        """,
        [ilk_sezon],
    ).df()
    con.register("oyunlar", oyunlar[["game_id"]])

    maclar = []

    for g in oyunlar.itertuples():
        yaris = lig_anahtari.get(g.competition_id, f"tm:{g.competition_id}")
        for ev_mi in (True, False):
            biz, rakip = (g.home_club_id, g.away_club_id) if ev_mi else (g.away_club_id, g.home_club_id)
            ham = g.home_club_formation if ev_mi else g.away_club_formation
            maclar.append({
                "source": "kaggle_tm", "match_id": int(g.game_id),
                "team_ref": f"tm:{biz}", "team_name": g.home_club_name if ev_mi else g.away_club_name,
                "opponent_ref": f"tm:{rakip}", "opponent_name": g.away_club_name if ev_mi else g.home_club_name,
                "date": g.date.date() if hasattr(g.date, "date") else g.date, "season": int(g.season),
                "competition_ref": yaris, "is_home": ev_mi,
                "goals_for": int(g.home_club_goals if ev_mi else g.away_club_goals),
                "goals_against": int(g.away_club_goals if ev_mi else g.home_club_goals),
                "formation": dizilis(ham), "formation_raw": _none(ham),
                "coach": _none(g.home_club_manager_name if ev_mi else g.away_club_manager_name),
                "xg_for": None, "xg_against": None, "possession": None, "shots_for": None, "shots_against": None,
            })

    kadro = con.execute(
        f"""
        WITH degisiklik AS (
            SELECT game_id, player_id AS cikan, player_in_id AS giren, minute
            FROM '{_pq('game_events')}'
            WHERE type = 'Substitutions' AND game_id IN (SELECT game_id FROM oyunlar)
        )
        SELECT l.game_id, l.club_id, l.player_id, l.player_name, l.position,
               l.type = 'starting_lineup' AS starter,
               (SELECT min(minute) FROM degisiklik d WHERE d.game_id = l.game_id AND d.giren = l.player_id) AS girdi,
               (SELECT min(minute) FROM degisiklik d WHERE d.game_id = l.game_id AND d.cikan = l.player_id) AS cikti
        FROM '{_pq('game_lineups')}' l
        WHERE l.game_id IN (SELECT game_id FROM oyunlar)
        """
    ).df()

    oyuncular = []

    for o in kadro.itertuples():
        girdi = 0 if o.starter else (None if pd.isna(o.girdi) or o.girdi < 0 else int(o.girdi))
        if girdi is None:
            continue  # oyuna girmeyen yedek
        cikti = None if pd.isna(o.cikti) or o.cikti < 0 else int(o.cikti)
        oyuncular.append({
            "source": "kaggle_tm", "match_id": int(o.game_id), "team_ref": f"tm:{o.club_id}",
            "player_ref": f"tm:{o.player_id}", "name": o.player_name, "starter": bool(o.starter),
            "position": _none(o.position), "x": None, "y": None,
            "minute_in": girdi, "minute_out": cikti, "minutes": dakika(girdi, cikti), "rating": None,
        })

    ham_olaylar = con.execute(
        f"""
        SELECT game_id, club_id, type, minute, player_id, player_assist_id, description
        FROM '{_pq('game_events')}'
        WHERE type IN ('Goals', 'Cards') AND game_id IN (SELECT game_id FROM oyunlar)
        """
    ).df()

    olaylar = []

    for e in ham_olaylar.itertuples():
        tur, penalti = kaggle_olay_turu(e.type, _none(e.description))
        if tur is None:
            continue
        olaylar.append({
            "source": "kaggle_tm", "match_id": int(e.game_id), "team_ref": f"tm:{e.club_id}", "type": tur,
            "minute": None if pd.isna(e.minute) or e.minute < 0 else int(e.minute), "added": 0,
            "player_ref": f"tm:{int(e.player_id)}" if _none(e.player_id) else None,
            "assist_ref": f"tm:{int(e.player_assist_id)}" if _none(e.player_assist_id) else None,
            "situation": "Penalty" if penalti else None, "penalty": penalti,
        })

    # Kaggle aynı maçta aynı oyuncuyu bazen iki kez listeliyor
    oyuncular = list({(o["match_id"], o["team_ref"], o["player_ref"]): o for o in oyuncular}.values())
    return {"matches": maclar, "players": oyuncular, "events": olaylar}


# ---------------- yazma ----------------

def _ekle(cur, tablo, satirlar, sutunlar):
    if satirlar:
        execute_values(
            cur,
            f"INSERT INTO core.{tablo} ({', '.join(sutunlar)}) VALUES %s ON CONFLICT DO NOTHING;",
            [tuple(s.get(k) for k in sutunlar) for s in satirlar],
            page_size=5000,
        )


MAC_SUTUNLARI = ["source", "match_id", "team_ref", "club_id", "team_name", "opponent_ref", "opponent_club_id",
                 "opponent_name", "date", "season", "competition_ref", "is_home", "goals_for", "goals_against",
                 "formation", "formation_raw", "coach", "xg_for", "xg_against", "possession", "shots_for", "shots_against"]
OYUNCU_SUTUNLARI = ["source", "match_id", "team_ref", "player_ref", "player_id", "name", "starter", "position",
                    "x", "y", "minute_in", "minute_out", "minutes", "rating"]
OLAY_SUTUNLARI = ["source", "match_id", "team_ref", "type", "minute", "added", "player_ref", "player_id",
                  "assist_ref", "assist_player_id", "situation", "penalty"]
SUT_SUTUNLARI = ["source", "match_id", "team_ref", "shot_id", "player_ref", "player_id", "minute", "x", "y",
                 "xg", "xgot", "result", "situation", "shot_type"]

ISTATISTIK_TABLO_SUTUNLARI = (["source", "match_id", "team_ref", "player_ref", "player_id", "club_id", "opta_id", "name",
                               "is_goalkeeper", "date", "season", "competition_ref"] + ISTATISTIK_SUTUNLARI)
DOKUNUS_SUTUNLARI = ["source", "match_id", "team_ref", "player_ref", "player_id", "club_id", "date", "season",
                     "competition_ref", "xs", "ys"]


def yaz(cur, kaynak, tablolar, esleme):
    kulup, oyuncu = esleme["kulup"], esleme["oyuncu"]

    for m in tablolar["matches"]:
        m["club_id"], m["opponent_club_id"] = kulup.get(m["team_ref"]), kulup.get(m["opponent_ref"])
    for o in tablolar["players"]:
        o["player_id"] = oyuncu.get(o["player_ref"])
    for e in tablolar["events"]:
        e["player_id"], e["assist_player_id"] = oyuncu.get(e["player_ref"]), oyuncu.get(e["assist_ref"])
    for s in tablolar.get("shots", []):
        s["player_id"] = oyuncu.get(s["player_ref"])
    for satir in tablolar.get("player_stats", []) + tablolar.get("touches", []):
        satir["player_id"], satir["club_id"] = oyuncu.get(satir["player_ref"]), kulup.get(satir["team_ref"])

    for tablo in ("team_matches", "match_players", "match_events", "match_shots",
                  "match_player_stats", "match_player_touches"):
        cur.execute(f"DELETE FROM core.{tablo} WHERE source = %s;", (kaynak,))

    _ekle(cur, "team_matches", tablolar["matches"], MAC_SUTUNLARI)
    _ekle(cur, "match_players", tablolar["players"], OYUNCU_SUTUNLARI)
    _ekle(cur, "match_events", tablolar["events"], OLAY_SUTUNLARI)
    _ekle(cur, "match_shots", tablolar.get("shots", []), SUT_SUTUNLARI)
    _ekle(cur, "match_player_stats", tablolar.get("player_stats", []), ISTATISTIK_TABLO_SUTUNLARI)
    _ekle(cur, "match_player_touches", tablolar.get("touches", []), DOKUNUS_SUTUNLARI)

    if kaynak == "fotmob":
        cur.execute("DELETE FROM core.team_unavailable;")
        eksik = [{**e, "club_id": kulup.get(e["team_ref"]), "player_id": oyuncu.get(e["player_ref"])}
                 for e in tablolar["unavailable"] if kulup.get(e["team_ref"])]
        _ekle(cur, "team_unavailable", eksik,
              ["club_id", "player_ref", "player_id", "name", "type", "expected_return", "match_id", "as_of"])


def tekillestir(cur):
    """Aynı kulübün aynı gün (±1) iki kaynakta görünen maçında Kaggle kopyasını siler."""

    cur.execute(
        """
        DELETE FROM core.team_matches k
        USING core.team_matches f
        WHERE k.source = 'kaggle_tm' AND f.source = 'fotmob'
          AND k.club_id = f.club_id AND abs(k.date - f.date) <= 1;
        """
    )
    silinen = cur.rowcount
    for tablo in ("match_players", "match_events"):
        cur.execute(
            f"""
            DELETE FROM core.{tablo} x
            WHERE x.source = 'kaggle_tm'
              AND NOT EXISTS (SELECT 1 FROM core.team_matches t WHERE t.source = 'kaggle_tm' AND t.match_id = x.match_id);
            """
        )
    return silinen


def calistir():
    with ingest_run("loader", "matches") as run:
        conn = get_connection()

        try:
            with conn.cursor() as cur:
                esleme = eslemeler(cur)
                tm_kulupleri = {int(k[3:]) for k in esleme["kulup"] if k.startswith("tm:")}

                kaggle = kaggle_tablolari(tm_kulupleri)
                yaz(cur, "kaggle_tm", kaggle, esleme)
                fotmob = fotmob_tablolari(_fotmob_oku())
                yaz(cur, "fotmob", fotmob, esleme)
                cift = tekillestir(cur)
            conn.commit()
        finally:
            conn.close()

        run.ok(len(kaggle["matches"]) + len(fotmob["matches"]))

    print(f"Kaggle: {len(kaggle['matches'])} takım-maç, {len(kaggle['players'])} oyuncu satırı, {len(kaggle['events'])} olay")
    print(f"FotMob: {len(fotmob['matches'])} takım-maç, {len(fotmob['players'])} oyuncu satırı, "
          f"{len(fotmob['events'])} olay, {len(fotmob['shots'])} şut, {len(fotmob['unavailable'])} eksik, "
          f"{len(fotmob['player_stats'])} oyuncu istatistiği, {len(fotmob['touches'])} dokunuş satırı")
    print(f"İki kaynakta çakışan {cift} Kaggle satırı silindi")


if __name__ == "__main__":
    calistir()
