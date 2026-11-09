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


def _eski_sezonlu_sayfa(ist_sezonu, yarisma="DFL-COM-000002"):
    """Sayfa bazen oyuncunun son oynadığı (eski) sezonun toplamını gömüyor; sezon kimliği yalnız adreste."""
    taban = f"/all/{yarisma}/seasons/{ist_sezonu}/stats"
    ist = {"matchesPlayed": {"value": 33}, "distanceCovered": {"value": 314.2}, "sprints": {"value": 520},
           "maximumSpeed": {"value": 34.35}}
    durum = {"a": {"b": {"id": "DFL-OBJ-1", "names": {"full": "Eski Sezon", "alias": None}, "birth": {"date": "1998-05-29"},
                         "club": {"externalClubIds": {"dflDatalibraryClubId": "DFL-CLU-8"}},
                         "seasons": {"DFL-SEA-0": {"competitions": {"DFL-COM-000002": {}}},
                                     "DFL-SEA-1": {"competitions": {"DFL-COM-000001": {}}}}}},
             "s": {"b": {"DFL-COM-000001": {"season": {"seasonId": "DFL-SEA-1", "name": "2026-2027"},
                                            "seasonState": "running"}}},
             "h1": {"b": ist, "u": f"https://wapp.bapi.bundesliga.com{taban}/playerPage/DFL-OBJ-1/seasonStats.json?donotcache"},
             f"_getDataFromFirebase-{taban}/playerPage/DFL-OBJ-1/seasonStats": ist,
             "h2": {"b": {"dflDatalibraryObjectId": "DFL-OBJ-1", "value": 1641},
                    "u": f"https://wapp.bapi.bundesliga.com{taban}/playerRankings/intensiveRuns/DFL-OBJ-1.json?donotcache"}}
    return f'<script id="ng-state" type="application/json">{json.dumps(durum)}</script>'


def test_eski_sezon_istatistigi_alinmaz():
    # Lochoshvili: sayfa 2025/26 2. Bundesliga toplamını (33 maç) veriyordu, bu sezona yazılıyordu
    s = parse_player(_eski_sezonlu_sayfa("DFL-SEA-0"))
    assert s["season"] == "2026/2027" and s["league"] == "GER1"
    assert (s["matches"], s["distance_km"], s["sprints"], s["intensive_runs"], s["top_speed"]) == (0, None, None, None, None)


def test_yuruyen_sezon_istatistigi_alinir():
    s = parse_player(_eski_sezonlu_sayfa("DFL-SEA-1", "DFL-COM-000001"))
    assert (s["matches"], s["distance_km"], s["intensive_runs"]) == (33, 314.2, 1641)


def test_ayni_sezonda_iki_yarisma_ligin_toplami_alinir():
    # Kış transferi: aynı sezonda GER1 ve GER2 istatistiği; oyuncunun bu sezonki ligi GER2 → GER2 toplamı
    durum = json.loads(_eski_sezonlu_sayfa("DFL-SEA-1").split(">", 1)[1].rsplit("<", 1)[0])
    durum["a"]["b"]["seasons"]["DFL-SEA-1"] = {"competitions": {"DFL-COM-000002": {}}}
    taban1 = "/all/DFL-COM-000001/seasons/DFL-SEA-1/stats"
    durum = {"g1": {"b": {"matchesPlayed": {"value": 2}, "distanceCovered": {"value": 20.0}},
                    "u": f"https://wapp.bapi.bundesliga.com{taban1}/playerPage/DFL-OBJ-1/seasonStats.json"}, **durum}
    s = parse_player(f'<script id="ng-state" type="application/json">{json.dumps(durum)}</script>')
    assert s["league"] == "GER2" and (s["matches"], s["distance_km"]) == (33, 314.2)
