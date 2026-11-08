import gzip
import json
from datetime import date
from pathlib import Path

import pytest

from ingest.bundesliga.parsers import ParseError, parse_player, parse_sitemap


FIXTURES = Path(__file__).parent / "fixtures"


def _oku(ad):
    with gzip.open(FIXTURES / ad, "rt", encoding="utf-8") as f:
        return f.read()


def test_kane():
    s = parse_player(_oku("bl_player_harry-kane.html.gz"))
    assert s["name"] == "Harry Kane" and s["dfl_id"].startswith("DFL-OBJ-")
    assert (s["league"], s["season"]) == ("GER1", "2026/2027")
    assert (s["matches"], s["distance_km"], s["sprints"], s["intensive_runs"], s["top_speed"]) == (9, 89.3, 34, 318, 32.09)
    assert isinstance(s["birth_date"], date) and s["club_dfl_id"].startswith("DFL-CLU-")


def test_jatta_dogum():
    s = parse_player(_oku("bl_player_bakery-jatta.html.gz"))
    assert s["birth_date"] == date(1998, 6, 6)
    assert (s["matches"], s["distance_km"], s["sprints"]) == (3, 12.7, 16)


def test_kumbedi_ger2():
    s = parse_player(_oku("bl_player_sael-kumbedi.html.gz"))
    assert s["league"] == "GER2" and s["leagues"] == {"GER2"}
    assert (s["matches"], s["distance_km"]) == (7, 73.6)


def test_sitemap():
    sluglar = parse_sitemap(_oku("bl_sitemap_player.xml.gz"))
    assert sluglar[0] == "terem-moffi" and len(sluglar) == 50


def test_bozuk_sayfa():
    with pytest.raises(ParseError):
        parse_player("<html></html>")


def test_istatistik_yok():
    durum = {"a": {"b": {"id": "DFL-OBJ-1", "names": {"full": "Yeni Oyuncu", "alias": None}, "birth": {"date": "2005-01-02"},
                         "club": {"externalClubIds": {"dflDatalibraryClubId": "DFL-CLU-1"}},
                         "seasons": {"DFL-SEA-1": {"competitions": {"DFL-COM-000001": {}}}}}},
             "s": {"DFL-COM-000001": {"season": {"seasonId": "DFL-SEA-1", "name": "2026-2027"}, "seasonState": "running"}}}
    html = f'<script id="ng-state" type="application/json">{json.dumps(durum)}</script>'
    s = parse_player(html)
    assert s["matches"] == 0 and s["distance_km"] is None and s["league"] == "GER1"
