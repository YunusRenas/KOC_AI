import gzip
from datetime import date
from pathlib import Path

import pytest

from ingest.fotmob.fixtures import collect, lig_adresi
from ingest.fotmob.parsers import available_seasons, parse_league_fixtures, sezon_kimligi
from ingest.http_client import FetchError
from ingest.runs import IngestRun


FIXTURES = Path(__file__).parent / "fixtures"


def sayfa(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize("sezon, kimlik", [("2026/2027", 2026), ("2026", 2025), ("", None), (None, None)])
def test_sezon_kimligi(sezon, kimlik):
    assert sezon_kimligi(sezon) == kimlik


def test_fikstur_ayristirma():
    sezon, maclar = parse_league_fixtures(sayfa("fm_league_48.html"))

    assert sezon == "2026/2027"
    assert len(maclar) == 552
    ilk = maclar[0]
    assert ilk["home_name"] == "Wolverhampton Wanderers"
    assert ilk["date"] == date(2026, 8, 14)
    assert (ilk["home_goals"], ilk["away_goals"], ilk["finished"]) == (2, 2, True)

    oynanmamis = [m for m in maclar if not m["finished"]]
    assert oynanmamis and all(m["home_goals"] is None for m in oynanmamis)


def test_sezon_listesi():
    assert available_seasons(sayfa("fm_league_48.html"))[:2] == ["2026/2027", "2025/2026"]


def test_gecmis_sezon_adresi_kodlanir():
    assert lig_adresi(48, "2025/2026").endswith("?season=2025%2F2026")


def test_toplayici_hatali_sezonu_atlar():
    html = sayfa("fm_league_48.html")

    class Istemci:
        def get_text(self, url, max_age=None):
            if "season=2024" in url:
                raise FetchError(url, "HTTP 503", 503)
            return html

    run = IngestRun(run_id=0)
    satirlar = collect("ENG2", 48, Istemci(), run, sezon_sayisi=3)

    assert run.items_ok == 2 and run.items_failed == 1
    assert all(s["competition_key"] == "ENG2" for s in satirlar)
