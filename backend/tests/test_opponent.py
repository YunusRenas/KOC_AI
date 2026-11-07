from datetime import date, timedelta

import pandas as pd
import pytest

from opponent import _dilim, analiz, dizilisler, gol_turleri, gol_zamanlari, kilit_oyuncular, muhtemel_11, ozet


def maclar(dizilisler_, skorlar, kaynak="fotmob"):
    """En yeni maç ilk sırada. Takım 'fm:1', rakipler 'fm:9xx'."""

    bugun = date(2026, 10, 20)
    return pd.DataFrame([{
        "source": kaynak, "match_id": 100 + i, "team_ref": "fm:1", "opponent_ref": f"fm:9{i:02d}",
        "opponent_name": f"Rakip {i}", "opponent_club_id": None, "date": bugun - timedelta(days=7 * i),
        "is_home": i % 2 == 0, "goals_for": gf, "goals_against": ga, "formation": d,
        "competition_ref": "TUR1", "xg_for": 1.5, "xg_against": 1.0, "possession": 55.0,
    } for i, (d, (gf, ga)) in enumerate(zip(dizilisler_, skorlar))])


# 4-4-2 konumları (x derinlik, y genişlik) ve FotMob benzeri pozisyon kodları
YERLESIM = [("11", 0.1, 0.5), ("32", 0.3, 0.9), ("34", 0.3, 0.6), ("36", 0.3, 0.4), ("38", 0.3, 0.1),
            ("72", 0.6, 0.9), ("74", 0.6, 0.6), ("76", 0.6, 0.4), ("78", 0.6, 0.1), ("104", 0.85, 0.6), ("106", 0.85, 0.4)]


def kadro(match_id, oyuncu_refleri):
    return [{
        "source": "fotmob", "match_id": match_id, "team_ref": "fm:1", "player_ref": ref, "player_id": None,
        "name": ref.upper(), "starter": True, "position": poz, "x": x, "y": y, "minutes": 90, "rating": 7.0,
    } for ref, (poz, x, y) in zip(oyuncu_refleri, YERLESIM)]


def test_ozet_ve_form():
    o = ozet(maclar(["4-4-2"] * 4, [(2, 0), (1, 1), (0, 3), (2, 1)]))

    assert (o["w"], o["d"], o["l"], o["goals_for"], o["goals_against"]) == (2, 1, 1, 5, 5)
    assert o["ppg"] == pytest.approx(7 / 4)
    assert o["clean_sheets"] == 1
    assert [f["result"] for f in o["form"]] == ["W", "D", "L", "W"]
    assert o["home"]["matches"] == 2 and o["away"]["matches"] == 2


def test_dizilis_sikligi_ve_esitlikte_en_yeni():
    d = dizilisler(maclar(["3-5-2", "4-4-2", "4-4-2", "3-5-2", None], [(1, 0)] * 5))

    assert [x["formation"] for x in d] == ["3-5-2", "4-4-2"]      # eşit sayı: en son kullanılan önce
    assert d[0]["matches"] == 2 and d[0]["share"] == pytest.approx(0.5)


@pytest.mark.parametrize("dk, dilim", [(1, 0), (15, 0), (16, 1), (45, 2), (46, 3), (90, 5), (0, 0), (None, None)])
def test_dilim(dk, dilim):
    assert _dilim(dk) == dilim


def test_gol_zamanlari_ve_turleri():
    m = maclar(["4-4-2"] * 2, [(2, 1), (1, 0)])
    olaylar = pd.DataFrame([
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 10, "situation": "FastBreak", "penalty": False},
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 45, "situation": "Penalty", "penalty": True},
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:900", "type": "own_goal", "minute": 80, "situation": None, "penalty": False},
        {"source": "fotmob", "match_id": 101, "team_ref": "fm:1", "type": "goal", "minute": 90, "situation": "FromCorner", "penalty": False},
        {"source": "fotmob", "match_id": 101, "team_ref": "fm:1", "type": "yellow", "minute": 30, "situation": None, "penalty": False},
    ])

    z = gol_zamanlari(m, olaylar)
    assert z["scored"] == [1, 0, 1, 0, 0, 1]
    assert z["conceded"] == [0, 0, 0, 0, 0, 1]

    t = gol_turleri(m, olaylar)
    assert t["scored"] == {"counter": 1, "penalty": 1, "corner": 1}
    assert t["conceded"] == {"own_goal": 1}


def test_kilit_oyuncu_iki_kaynakta_tek_satir():
    # Aynı oyuncu (id 42) eski maçta Transfermarkt, yeni maçta FotMob kimliğiyle kayıtlı
    m = pd.concat([maclar(["4-4-2"], [(1, 0)]), maclar(["4-4-2"], [(2, 0)], kaynak="kaggle_tm")], ignore_index=True)
    k = pd.DataFrame(kadro(100, ["fm:5", "fm:6"]) + [{**kadro(100, ["tm:5"])[0], "source": "kaggle_tm"}])
    k.loc[k.player_ref.isin(["fm:5", "tm:5"]), "player_id"] = 42
    olaylar = pd.DataFrame([
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 10, "player_ref": "fm:5", "assist_ref": "fm:6"},
        {"source": "kaggle_tm", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 20, "player_ref": "tm:5", "assist_ref": None},
        {"source": "kaggle_tm", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 30, "player_ref": "tm:5", "assist_ref": None},
    ])

    kilit = kilit_oyuncular(m, k, olaylar, pd.DataFrame())
    assert [(o["player_id"], o["goals"], o["apps"]) for o in kilit] == [(42, 3, 2), (None, 0, 1)]
    assert kilit[1]["assists"] == 1


def test_muhtemel_11_sakati_cikarir_yedegi_koyar():
    m = maclar(["4-4-2"] * 3, [(1, 0)] * 3)
    ilk = [f"p{i}" for i in range(11)]
    # En yeni iki maçta p10 yerine yedek forvet 'y10' oynadı; en eski maçta p10
    satirlar = kadro(100, ilk[:10] + ["y10"]) + kadro(101, ilk[:10] + ["y10"]) + kadro(102, ilk)
    oyuncular = pd.DataFrame(satirlar)

    xi = muhtemel_11(m, oyuncular)
    assert xi["formation"] == "4-4-2" and len(xi["players"]) == 11
    assert "y10" in {p["player_ref"] for p in xi["players"]}

    # y10 sakat: yerine aynı konumda oynamış p10 gelir
    xi = muhtemel_11(m, oyuncular, eksik_refler=frozenset({"y10"}))
    refler = {p["player_ref"] for p in xi["players"]}
    assert "y10" not in refler and "p10" in refler
    kaleci = next(p for p in xi["players"] if p["player_ref"] == "p0")
    assert kaleci["confidence"] == pytest.approx(1.0)


def test_kadro_yoksa_muhtemel_11_yok():
    m = maclar(["4-4-2"], [(0, 0)], kaynak="kaggle_tm")
    bos = pd.DataFrame(columns=["source", "match_id", "team_ref", "player_ref", "player_id", "name", "starter",
                                "position", "x", "y", "minutes", "rating"])
    assert muhtemel_11(m, bos) is None


def test_analiz_butunu():
    m = maclar(["4-4-2"] * 2, [(1, 0), (0, 0)])
    oyuncular = pd.DataFrame(kadro(100, [f"p{i}" for i in range(11)]) + kadro(101, [f"p{i}" for i in range(11)]))
    olaylar = pd.DataFrame([{"source": "fotmob", "match_id": 100, "team_ref": "fm:1", "type": "goal", "minute": 50,
                             "player_ref": "p9", "assist_ref": "p5", "situation": "RegularPlay", "penalty": False}])
    sutlar = pd.DataFrame([
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:1", "player_ref": "p9", "player_id": None, "x": 95.0,
         "y": 34.0, "xg": 0.4, "result": "Goal", "minute": 50, "situation": "RegularPlay"},
        {"source": "fotmob", "match_id": 100, "team_ref": "fm:900", "player_ref": "z", "player_id": None, "x": 80.0,
         "y": 30.0, "xg": 0.1, "result": "Miss", "minute": 60, "situation": "RegularPlay"},
    ])

    a = analiz(m, oyuncular, olaylar, sutlar)

    assert a["key_players"][0]["player_ref"] == "p9" and a["key_players"][0]["goals"] == 1
    assert next(k for k in a["key_players"] if k["player_ref"] == "p5")["assists"] == 1
    assert a["shots"]["xg_for"] == pytest.approx(0.4) and a["shots"]["xg_against"] == pytest.approx(0.1)
    assert a["coverage"] == {"lineups": True, "positions": True, "shots": True, "xg": True}


# ---------------- veritabanı ile ----------------

@pytest.mark.db
def test_dizilis_sikligi_kaggle_games_ile_birebir():
    """Plan kabul ölçütü: yüklenen dizilişler Kaggle games tablosuyla aynı sayıda."""

    import duckdb

    from db import get_connection
    from ingest.match_loader import dizilis
    from ingest.paths import PARQUET_DIR

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT team_ref, season, formation, count(*) FROM core.team_matches "
            "WHERE source = 'kaggle_tm' AND team_ref = 'tm:449' AND formation IS NOT NULL "
            "GROUP BY 1, 2, 3;"
        )
        bizde = {(r[1], r[2]): r[3] for r in cur.fetchall()}
        cur.execute(
            "SELECT tm.season, count(*) FROM core.team_matches tm JOIN core.clubs c ON c.id = tm.club_id "
            "WHERE tm.source = 'fotmob' AND c.tm_id = 449 GROUP BY 1;"
        )
        fotmob_sezon = dict(cur.fetchall())
    conn.close()

    if not bizde:
        pytest.skip("Kaggle maç verisi yüklenmemiş (python -m ingest.match_loader)")

    games = (PARQUET_DIR / "kaggle_tm" / "games.parquet").as_posix()
    satirlar = duckdb.sql(
        f"SELECT date, season, CASE WHEN home_club_id = 449 THEN home_club_formation ELSE away_club_formation END "
        f"FROM '{games}' WHERE (home_club_id = 449 OR away_club_id = 449) AND home_club_goals IS NOT NULL "
        f"AND season >= {min(s for s, _ in bizde)}"
    ).fetchall()
    kaynakta = {}
    for _, sezon, ham in satirlar:
        if dizilis(ham):
            kaynakta[(sezon, dizilis(ham))] = kaynakta.get((sezon, dizilis(ham)), 0) + 1

    # FotMob'un kapsadığı sezonlarda (8.7a'dan beri son 2 sezon) tekilleştirme Kaggle satırını
    # siler: o sezonların maçları FotMob'da aynı sayıda olmalı. Kalan sezonlar Kaggle ile birebir.
    for sezon in {s for s, _ in kaynakta} & set(fotmob_sezon):
        mac = sum(n for (s, _), n in kaynakta.items() if s == sezon)
        assert fotmob_sezon[sezon] >= mac, f"{sezon}: Kaggle {mac} maç, FotMob {fotmob_sezon[sezon]}"
        kaynakta = {k: n for k, n in kaynakta.items() if k[0] != sezon}

    assert bizde == kaynakta


@pytest.mark.db
def test_rakip_ve_tahmin_uclari(client):
    kulupler = client.get("/api/v2/clubs/search", params={"q": "trabzon"}).json()["clubs"]
    if not kulupler:
        pytest.skip("Kulüp verisi yok")

    kid = kulupler[0]["id"]
    cevap = client.get(f"/api/v2/opponent/{kid}", params={"last": 5})
    assert cevap.status_code == 200
    veri = cevap.json()
    assert veri["club"]["id"] == kid
    if veri["analysis"]:
        assert veri["analysis"]["summary"]["matches"] <= 5

    rakip = client.get("/api/v2/clubs/search", params={"q": "fenerbah"}).json()["clubs"][0]["id"]
    t = client.get("/api/v2/match/predict", params={"home": kid, "away": rakip}).json()
    if t["prediction"]:
        p = t["prediction"]
        assert p["home_win"] + p["draw"] + p["away_win"] == pytest.approx(1.0, abs=1e-3)

    assert client.get("/api/v2/match/predict", params={"home": kid, "away": kid}).status_code == 400
    assert client.get("/api/v2/opponent/999999999").status_code == 404


def test_sonraki_mac():
    from opponent import sonraki_mac

    f = pd.DataFrame([
        {"date": "2026-10-19", "finished": True, "home_fotmob_id": 1, "away_fotmob_id": 2, "home_name": "A", "away_name": "B", "competition_key": "TUR1"},
        {"date": "2026-11-01", "finished": False, "home_fotmob_id": 3, "away_fotmob_id": 1, "home_name": "C", "away_name": "A", "competition_key": "TUR1"},
        {"date": "2026-10-25", "finished": False, "home_fotmob_id": 1, "away_fotmob_id": 4, "home_name": "A", "away_name": "D", "competition_key": "CUP_UEL"},
    ])

    s = sonraki_mac(f, 1, date(2026, 10, 21))
    assert (s["opponent_name"], s["is_home"], s["competition"]) == ("D", True, "CUP_UEL")
    assert sonraki_mac(f, 99, date(2026, 10, 21)) is None
    assert sonraki_mac(pd.DataFrame(), 1, date(2026, 10, 21)) is None


def test_ozet_ev_deplasman_ayri():
    m = maclar(["4-4-2"] * 4, [(3, 0), (0, 1), (1, 1), (0, 2)])
    m["xg_for"] = [2.0, 0.5, 1.0, None]
    o = ozet(m)
    assert o["home"]["matches"] == 2 and o["home"]["gf_avg"] == 2.0 and o["home"]["ga_avg"] == 0.5
    assert o["home"]["xg_for_avg"] == 1.5 and o["home"]["xg_matches"] == 2
    assert o["away"]["gf_avg"] == 0.0 and o["away"]["xg_for_avg"] == 0.5 and o["away"]["xg_matches"] == 1
