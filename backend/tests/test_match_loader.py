import gzip
from pathlib import Path

import pandas as pd
import pytest

from ingest.fotmob.parsers import parse_match
from ingest.match_loader import dakika, dizilis, fotmob_tablolari, kaggle_olay_turu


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
    veri = {"info": [], "teams": [], "lineups": [], "events": [], "shots": [], "unavailable": []}

    for ad in adlar:
        with gzip.open(FIXTURES / f"fm_match_{ad}.html.gz", "rt", encoding="utf-8") as f:
            r = parse_match(f.read())
        veri["info"].append({**r["match"], "competition_key": ad[:4], "season": "2026/2027"})
        for k in ("teams", "lineups", "events", "shots", "unavailable"):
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
