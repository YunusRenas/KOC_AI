import gzip
import json
from pathlib import Path

import pytest

from ingest.fotmob.oyuncu_mac import oyuncu_istatistikleri, parse_heatmap
from ingest.fotmob.parsers import ParseError, parse_match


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


def test_parse_heatmap_opta_eslesmesi():
    metin = _fixture("fm_heatmap_5904767.json")
    stats = parse_match(_fixture("fm_match_TUR1_5904767.html"))["player_stats"]
    esleme = {r["opta_id"]: r["player_fotmob_id"] for r in stats if r["opta_id"]}
    satirlar, eslesmeyen = parse_heatmap(metin, esleme, 5904767)
    assert len(satirlar) >= 25 and eslesmeyen == 0
    assert all(len(r["xs"]) == len(r["ys"]) > 0 for r in satirlar)
    assert all(0 <= x <= 105 and 0 <= y <= 68 for r in satirlar for x, y in zip(r["xs"], r["ys"]))


def test_parse_heatmap_eslesmeyen_sayilir():
    metin = json.dumps({"players": {"p1": '<circle cx="1" cy="2" r="7.5"/>', "p2": '<circle cx="3" cy="4" r="7.5"/>'}})
    satirlar, eslesmeyen = parse_heatmap(metin, {"1": 10}, 7)
    assert satirlar == [{"match_id": 7, "player_fotmob_id": 10, "xs": [1.0], "ys": [2.0]}] and eslesmeyen == 1


def test_parse_heatmap_gecersiz_json():
    with pytest.raises(ParseError):
        parse_heatmap("<html>", {}, 1)


def _kaleci(id_, **stat):
    return {"id": id_, "teamId": 9, "optaId": str(id_), "name": f"K{id_}", "isGoalkeeper": True,
            "stats": [{"key": "g", "stats": {k: {"key": k, "stat": {"value": v}} for k, v in stat.items()}}]}


def test_kaleciler_arasi_sifir_kurali():
    saha = {"id": 3, "teamId": 9, "optaId": "3", "name": "S", "isGoalkeeper": False,
            "stats": [{"key": "g", "stats": {"t": {"key": "touches", "stat": {"value": 30}}}}]}
    content = {"playerStats": {"1": _kaleci(1, punches=2, saves=3), "2": _kaleci(2, saves=1), "3": saha}}
    k1, k2, s = oyuncu_istatistikleri(content, 5)
    assert k1["punches"] == 2 and k2["punches"] == 0 and s["punches"] is None
    assert k2["throws"] is None and s["saves"] is None


def test_puan_ve_dakika_sifir_kuralinin_disinda():
    a = {"id": 1, "teamId": 9, "optaId": "1", "name": "A", "isGoalkeeper": False,
         "stats": [{"key": "g", "stats": {"r": {"key": "rating_title", "stat": {"value": 7.1}},
                                          "m": {"key": "minutes_played", "stat": {"value": 90}}}}]}
    b = {"id": 2, "teamId": 9, "optaId": "2", "name": "B", "isGoalkeeper": False,
         "stats": [{"key": "g", "stats": {"t": {"key": "touches", "stat": {"value": 5}}}}]}
    ra, rb = oyuncu_istatistikleri({"playerStats": {"1": a, "2": b}}, 5)
    assert ra["rating"] == 7.1 and rb["rating"] is None and rb["minutes"] is None


# ---------------- fiziksel (koşu) alanları ----------------

def _fiz_oyuncu(id_, fiz=None, dakika=90):
    """fiz: {fotmob kısa adı: stat sözlüğü}; None → fiziksel grup hiç yok (oynamayan yedek gibi)."""
    gruplar = [{"key": "top_stats", "stats": {"Minutes": {"key": "minutes_played", "stat": {"value": dakika}}}}]
    if fiz is not None:
        gruplar.append({"key": "physical_metrics", "stats": {
            k: {"key": f"physical_metrics_{k}", "stat": v} for k, v in fiz.items()}})
    return {"id": id_, "teamId": 9, "optaId": str(id_), "name": f"O{id_}", "isGoalkeeper": False, "stats": gruplar}


TAM_FIZ = {"distance_covered": {"value": 11032, "type": "distance"},
           "running": {"value": 2769, "total": 11032, "type": "distanceWithPercentage"},
           "sprinting": {"value": 35, "total": 11032, "type": "distanceWithPercentage"},
           "number_of_sprints": {"value": 3, "type": "integer"},
           "topspeed": {"value": 26.8, "type": "speed"}}


def test_fiziksel_degerler_okunur():
    (r,) = oyuncu_istatistikleri({"playerStats": {"1": _fiz_oyuncu(1, TAM_FIZ)}}, 5)
    assert (r["distance"], r["running_distance"], r["sprint_distance"], r["sprints"], r["top_speed"]) == \
        (11032, 2769, 35, 3, 26.8)


def test_mesafe_var_sprint_yok_sifir():
    fiz = {k: v for k, v in TAM_FIZ.items() if k not in ("number_of_sprints", "sprinting")}
    (r,) = oyuncu_istatistikleri({"playerStats": {"1": _fiz_oyuncu(1, fiz)}}, 5)
    assert r["sprints"] == 0 and r["sprint_distance"] == 0 and r["distance"] == 11032


def test_mesafe_var_hiz_yok_null():
    fiz = {k: v for k, v in TAM_FIZ.items() if k != "topspeed"}
    (r,) = oyuncu_istatistikleri({"playerStats": {"1": _fiz_oyuncu(1, fiz)}}, 5)
    assert r["top_speed"] is None and r["distance"] == 11032


def test_oynamayan_yedek_fiziksel_null():
    a, b = oyuncu_istatistikleri({"playerStats": {"1": _fiz_oyuncu(1, TAM_FIZ), "2": _fiz_oyuncu(2, None, 0)}}, 5)
    assert all(b[k] is None for k in ("distance", "running_distance", "sprint_distance", "sprints", "top_speed"))


def test_fiziksel_sutunlar_listede():
    from ingest.fotmob.oyuncu_mac import ISTATISTIK_SUTUNLARI
    assert {"distance", "running_distance", "sprint_distance", "sprints", "top_speed"} <= set(ISTATISTIK_SUTUNLARI)
