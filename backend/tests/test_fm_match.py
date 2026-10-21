import gzip
from datetime import date
from pathlib import Path

import pytest

from ingest.fotmob.parsers import ParseError, parse_match


FIXTURES = Path(__file__).parent / "fixtures"


def mac(ad):
    with gzip.open(FIXTURES / f"fm_match_{ad}.html.gz", "rt", encoding="utf-8") as f:
        return parse_match(f.read())


def test_tam_veri_mac():
    r = mac("TUR1_5904767")
    m = r["match"]

    assert (m["home_name"], m["away_name"]) == ("Trabzonspor", "Beşiktaş")
    assert (m["home_goals"], m["away_goals"], m["date"]) == (2, 0, date(2026, 10, 19))

    ev, dep = r["teams"]
    assert (ev["formation"], dep["formation"]) == ("4-2-3-1", "4-1-4-1")
    assert ev["xg"] == pytest.approx(2.41) and ev["possession"] == 38

    ilk11 = [o for o in r["lineups"] if o["starter"]]
    assert len(ilk11) == 22
    kaleci = next(o for o in ilk11 if o["name"] == "André Onana")
    assert (kaleci["x"], kaleci["y"]) == (0.1, 0.5)

    # Oyuna giren yedek: giriş dakikası var, saha konumu yok
    giren = next(o for o in r["lineups"] if o["name"] == "Tim Jabol-Folcarelli")
    assert (giren["starter"], giren["minute_in"], giren["x"]) == (False, 63, None)

    goller = [e for e in r["events"] if e["type"] == "goal"]
    assert [(g["minute"], g["situation"]) for g in goller] == [(21, "RegularPlay"), (71, "FastBreak")]
    assert goller[1]["assist_fotmob_id"] == 1374500

    assert len(r["shots"]) == 32 and all(0 <= s["x"] <= 105 for s in r["shots"])
    assert {e["type"] for e in r["unavailable"]} <= {"injury", "suspension", "international", None}


def test_orta_seviye_sut_yok_kadro_var():
    r = mac("SRB1_1000015153")

    assert r["teams"][0]["formation"] == "4-1-4-1" and r["teams"][0]["xg"] is None
    assert sum(o["starter"] for o in r["lineups"]) == 22
    assert r["shots"] == []
    assert any(e["type"] == "red" for e in r["events"])
    uzatma = [e for e in r["events"] if e["added"]]
    assert uzatma and uzatma[0]["minute"] == 90


def test_alt_seviye_sadece_goller():
    r = mac("MKD1_5804949")

    assert r["lineups"] == [] and r["teams"][0]["formation"] is None
    assert [(e["type"], e["minute"], e["added"]) for e in r["events"]] == [("goal", 38, 0), ("goal", 45, 3)]


def test_bozuk_sayfa():
    with pytest.raises(ParseError):
        parse_match("<html></html>")
