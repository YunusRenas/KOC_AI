import gzip
from pathlib import Path

import pandas as pd
import pytest

from ingest.fotmob.parsers import parse_match
from ingest.match_loader import dakika, dizilis, fotmob_tablolari, kaggle_olay_turu, yaz


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("ham, beklenen", [
    ("4-3-3 Attacking", "4-3-3"), ("4-4-2 double 6", "4-4-2"), ("3-5-2 flat", "3-5-2"),
    ("4-2-3-1", "4-2-3-1"), ("4-1-2-1-2", "4-1-2-1-2"), (None, None), ("", None), ("Diamond", None),
])
def test_dizilis(ham, beklenen):
    assert dizilis(ham) == beklenen


def test_dakika():
    assert dakika(0, None) == 90
    assert dakika(0, 63) == 63
    assert dakika(63, None) == 27
    assert dakika(80, 95) == 10          # uzatmada çıkan: normal süreye göre
    assert dakika(None, None) is None


@pytest.mark.parametrize("tur, aciklama, beklenen", [
    ("Goals", ", Right-footed shot, 1. Tournament Goal Assist: , Pass, 1. Tournament Assist", ("goal", False)),
    ("Goals", ", Penalty, 1. Tournament Goal Assist: , Penalty: Fouled player", ("goal", True)),
    ("Goals", ", Header, 1. Goal of the Season Assist: , Penalty: Fouled player", ("goal", False)),
    ("Goals", ", Own-goal", ("own_goal", False)),
    ("Cards", "1. Yellow card  , Foul", ("yellow", False)),
    ("Cards", "Second yellow  , Foul", ("second_yellow", False)),
    ("Cards", "Red card  , Violent conduct", ("red", False)),
    ("Substitutions", "", (None, False)),
])
def test_kaggle_olay_turu(tur, aciklama, beklenen):
    assert kaggle_olay_turu(tur, aciklama) == beklenen


def _ham(*adlar):
    veri = {"info": [], "teams": [], "lineups": [], "events": [], "shots": [], "unavailable": [],
            "player_stats": [], "touches": []}

    for ad in adlar:
        with gzip.open(FIXTURES / f"fm_match_{ad}.html.gz", "rt", encoding="utf-8") as f:
            r = parse_match(f.read())
        veri["info"].append({**r["match"], "competition_key": ad[:4], "season": "2026/2027"})
        for k in ("teams", "lineups", "events", "shots", "unavailable", "player_stats"):
            veri[k].extend(r[k])

    return {k: pd.DataFrame(v) for k, v in veri.items()}


def test_fotmob_tablolari():
    t = fotmob_tablolari(_ham("TUR1_5904767", "MKD1_5804949"))

    trabzon = next(m for m in t["matches"] if m["team_ref"] == "fm:9752")
    assert (trabzon["goals_for"], trabzon["goals_against"], trabzon["is_home"]) == (2, 0, True)
    assert trabzon["xg_for"] == pytest.approx(2.41) and trabzon["xg_against"] == pytest.approx(1.32)
    assert trabzon["season"] == 2026 and trabzon["competition_ref"] == "TUR1"

    # Alt seviye maç: takım satırı var, diziliş yok
    assert {m["formation"] for m in t["matches"] if m["competition_ref"] == "MKD1"} == {None}
    assert len(t["matches"]) == 4

    onana = next(o for o in t["players"] if o["name"] == "André Onana")
    assert onana["minutes"] == 90 and onana["position"] == "11"

    assert {e["team_ref"] for e in t["unavailable"]} <= {"fm:9752", "fm:10188"}
    assert len(t["shots"]) == 32


def test_fotmob_tablolari_oyuncu_istatistikleri():
    t = fotmob_tablolari(_ham("TUR1_5904767"))

    assert len(t["player_stats"]) > 20
    assert all(s["team_ref"].startswith("fm:") and s["player_ref"].startswith("fm:") for s in t["player_stats"])
    assert all(s["season"] == 2026 and s["competition_ref"] == "TUR1" and s["source"] == "fotmob"
               for s in t["player_stats"])
    assert t["player_stats"][0]["date"] is not None
    assert t["touches"] == []


def test_fotmob_tablolari_takim_kimligi_bos_olabilir():
    ham = _ham("TUR1_5904767")
    ham["player_stats"].loc[0, "team_fotmob_id"] = float("nan")
    t = fotmob_tablolari(ham)

    assert t["player_stats"][0]["team_ref"] is None
    assert all(s["team_ref"].startswith("fm:") for s in t["player_stats"][1:])


@pytest.mark.db
def test_yaz_eslesmeyen_oyuncu_null():
    import numpy as np

    from db import get_connection
    from ingest.match_loader import eslemeler

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.clubs (name, fotmob_id) VALUES ('Pytest FM Kulup', 987650001) RETURNING id;")
            kulup_id = cur.fetchone()[0]
            cur.execute("INSERT INTO core.players (name, fotmob_id) VALUES ('Pytest FM Oyuncu', 987650002) RETURNING id;")
            oyuncu_id = cur.fetchone()[0]

            def satir(oyuncu_fm, **ek):
                return {"source": "pytest_fm", "match_id": 987659999, "team_ref": "fm:987650001",
                        "player_ref": f"fm:{oyuncu_fm}", "date": "2026-08-01", "season": 2026,
                        "competition_ref": "TUR1", **ek}

            tablolar = {
                "matches": [], "players": [], "events": [], "shots": [], "unavailable": [],
                "player_stats": [satir(987650002, name="A", goals=1.0, passes_ok=3.0, passes_total=4.0),
                                 satir(987650003, name="B", is_goalkeeper=True)],
                "touches": [satir(987650002, xs=[1.5, 2.5], ys=[3.0, 4.0]), satir(987650003, xs=[5.0], ys=[6.0])],
            }
            yaz(cur, "pytest_fm", tablolar, eslemeler(cur))

            cur.execute("SELECT player_ref, player_id, club_id, goals, passes_ok FROM core.match_player_stats "
                        "WHERE source = 'pytest_fm' ORDER BY player_ref;")
            assert cur.fetchall() == [("fm:987650002", oyuncu_id, kulup_id, 1.0, 3.0), ("fm:987650003", None, kulup_id, None, None)]

            cur.execute("SELECT player_id, xs, ys FROM core.match_player_touches WHERE source = 'pytest_fm' ORDER BY player_ref;")
            ilk, ikinci = cur.fetchall()
            assert ilk == (oyuncu_id, [1.5, 2.5], [3.0, 4.0]) and ikinci[0] is None
    finally:
        conn.rollback()
        conn.close()


def test_fotmob_tablolari_fiziksel_tasinir():
    ham = _ham("TUR1_5904767")
    ham["player_stats"].loc[0, "distance"] = 10500.0
    t = fotmob_tablolari(ham)
    assert t["player_stats"][0]["distance"] == 10500.0
    assert t["player_stats"][1]["distance"] is None          # aynı maçta değeri olmayan → NaN → None


@pytest.mark.db
def test_yaz_fiziksel_sutunlar():
    from db import get_connection
    from ingest.match_loader import eslemeler

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            satir = {"source": "pytest_fm", "match_id": 987659998, "team_ref": "fm:987650001", "player_ref": "fm:987650004",
                     "date": "2026-08-01", "season": 2026, "competition_ref": "ENG1", "name": "F",
                     "distance": 10500.0, "running_distance": 2100.0, "sprint_distance": 150.0, "sprints": 9.0, "top_speed": 33.1}
            eski = {**{k: v for k, v in satir.items() if k not in ("distance", "running_distance", "sprint_distance",
                                                                   "sprints", "top_speed")},
                    "player_ref": "fm:987650005", "name": "G"}      # eski parquet: fiziksel sütun yok
            yaz(cur, "pytest_fm", {"matches": [], "players": [], "events": [], "shots": [], "unavailable": [],
                                   "player_stats": [satir, eski], "touches": []}, eslemeler(cur))
            cur.execute("SELECT name, distance, running_distance, sprint_distance, sprints, top_speed FROM core.match_player_stats "
                        "WHERE source = 'pytest_fm' ORDER BY name;")
            assert cur.fetchall() == [("F", 10500.0, 2100.0, 150.0, 9.0, pytest.approx(33.1)), ("G", None, None, None, None, None)]
    finally:
        conn.rollback()
        conn.close()
