import gzip
from pathlib import Path

from ingest.fotmob.oyuncu_mac import oyuncu_istatistikleri
from ingest.fotmob.parsers import parse_match


FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


def test_tur1_oyuncu_istatistikleri():
    v = parse_match(_fixture("fm_match_TUR1_5904767.html"))
    s = v["player_stats"]
    assert len(s) >= 29 and all(r["match_id"] == 5904767 for r in s)
    r = next(r for r in s if not r["is_goalkeeper"] and r["passes_total"])
    assert r["passes_ok"] <= r["passes_total"] and r["minutes"] > 0 and r["opta_id"]
    # Sıfır kuralı: ortası olmayan oyuncu 0/0, xG'si olmayan 0
    orta_yok = [r for r in s if not r["is_goalkeeper"] and r["crosses_total"] == 0]
    assert orta_yok and all(r["crosses_ok"] == 0 for r in orta_yok)
    assert all(r["xg"] is not None for r in s if not r["is_goalkeeper"])
    # Kalecilik sütunları sıfır kuralının dışında: saha oyuncusunda null
    assert all(r["saves"] is None for r in s if not r["is_goalkeeper"])
    assert v["match"]["heatmap_path"].startswith("/api/data/heatmap/match/5904767/")


def test_srb1_xg_yok_null():
    s = parse_match(_fixture("fm_match_SRB1_1000015153.html"))["player_stats"]
    assert s and all(r["xg"] is None and r["xa"] is None for r in s)
    assert parse_match(_fixture("fm_match_SRB1_1000015153.html"))["match"]["heatmap_path"] is None


def test_kalecide_kalecilik_saha_oyuncusunda_null():
    s = parse_match(_fixture("fm_match_TUR1_5904767.html"))["player_stats"]
    kaleci = [r for r in s if r["is_goalkeeper"]]
    assert len(kaleci) == 2 and all(r["saves"] is not None for r in kaleci)


def test_mkd1_istatistik_yok():
    assert parse_match(_fixture("fm_match_MKD1_5804949.html"))["player_stats"] == []


def test_bilinmeyen_anahtar_atlanir():
    content = {"playerStats": {"1": {"id": 1, "teamId": 9, "optaId": "77", "name": "X", "isGoalkeeper": False,
               "stats": [{"key": "attack", "stats": {"Yeni": {"key": "brand_new", "stat": {"value": 3}},
                                                     "Touches": {"key": "touches", "stat": {"value": 40}}}}]}}}
    (r,) = oyuncu_istatistikleri(content, 5)
    assert r["touches"] == 40 and "brand_new" not in r and r["passes_ok"] is None
