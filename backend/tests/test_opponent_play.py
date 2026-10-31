"""Rakip oyun yapısı hesapları (8.7b): ortalama diziliş, bölgeler, kilit pasörler, zayıf halkalar."""

import pandas as pd
import pytest

from opponent_play import bolgeler, ortalama_dizilis


TAKIM = "fm:1"
RAKIP = "fm:2"


def _xi(oyuncular, formation="4-4-2"):
    """oyuncular: [(ref, x, y)] (0-1 kâğıt koordinatı)."""

    return {"formation": formation, "based_on_matches": 5, "players": [
        {"player_ref": ref, "player_id": i + 1, "name": f"Oyuncu {ref}", "position": "34", "x": x, "y": y,
         "confidence": 0.8}
        for i, (ref, x, y) in enumerate(oyuncular)
    ]}


def _dokunus(satirlar):
    """satirlar: [(match_id, team_ref, player_ref, xs, ys)]."""

    return pd.DataFrame(satirlar, columns=["match_id", "team_ref", "player_ref", "xs", "ys"])


def _ayni_nokta(ref, x, y, n=30, mac=1, takim=TAKIM):
    return (mac, takim, ref, [x] * n, [y] * n)


# ---------------- ortalama diziliş ----------------

def test_kagit_metreye_cevrilir():
    s = ortalama_dizilis(_xi([("fm:10", 0.3, 0.85)]), _dokunus([_ayni_nokta("fm:10", 31.5, 57.8)]), TAKIM)
    assert s["formation"] == "4-4-2"
    assert s["players"][0]["paper"] == {"x": 31.5, "y": 57.8}
    assert s["players"][0]["player_id"] == 1 and s["players"][0]["position"] == "34"


def test_gercek_yer_dokunus_ortalamasi():
    d = _dokunus([(1, TAKIM, "fm:10", [40, 50], [60, 62]), (2, TAKIM, "fm:10", [44], [58])])
    s = ortalama_dizilis(_xi([("fm:10", 0.4, 0.9)]), d, TAKIM)
    o = s["players"][0]
    assert o["touches"] == 3
    assert o["real"] is None  # 30'dan az


def test_gercek_yer_ortalamasi_30_ve_ustu():
    xs = [40, 50] * 15
    ys = [60, 62] * 15
    s = ortalama_dizilis(_xi([("fm:10", 0.4, 0.9)]), _dokunus([(1, TAKIM, "fm:10", xs, ys)]), TAKIM)
    assert s["players"][0]["real"] == {"x": 45.0, "y": 61.0}


def test_az_dokunus_real_null():
    s29 = ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), _dokunus([_ayni_nokta("fm:10", 50, 30, n=29)]), TAKIM)
    s30 = ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), _dokunus([_ayni_nokta("fm:10", 50, 30, n=30)]), TAKIM)
    assert s29["players"][0]["real"] is None and s29["players"][0]["touches"] == 29
    assert s30["players"][0]["real"] == {"x": 50.0, "y": 30.0}


def test_dokunussuz_oyuncu():
    xi = _xi([("fm:10", 0.5, 0.5), ("fm:11", 0.6, 0.2)])
    s = ortalama_dizilis(xi, _dokunus([_ayni_nokta("fm:10", 80, 34)]), TAKIM)
    yeni = next(o for o in s["players"] if o["player_id"] == 2)
    assert yeni["real"] is None and yeni["touches"] == 0
    assert all(n["player_id"] != 2 for n in s["notes"])


def test_sapma_notlari():
    # Kâğıt x=0.5 (52.5 m); gerçek yer x ekseninde 9.9, 10.5, 12, 20, 15 m önde
    farklar = [9.9, 10.5, 12, 20, 15]
    xi = _xi([(f"fm:{i}", 0.5, 0.5) for i in range(5)])
    d = _dokunus([_ayni_nokta(f"fm:{i}", 52.5 + f, 34) for i, f in enumerate(farklar)])
    notlar = ortalama_dizilis(xi, d, TAKIM)["notes"]
    assert [n["meters"] for n in notlar] == [20, 15, 12]
    assert [n["player_id"] for n in notlar] == [4, 5, 3]
    assert all(n["kind"] == "forward" for n in notlar)
    assert notlar[0]["name"] == "Oyuncu fm:3"


@pytest.mark.parametrize("dx, dy, tur, metre", [
    (14, 3, "forward", 14), (-2, -11, "left", 11), (-12, 0, "back", 12), (0, 11, "right", 11),
])
def test_sapma_yonu(dx, dy, tur, metre):
    xi = _xi([("fm:10", 0.5, 0.5)])
    s = ortalama_dizilis(xi, _dokunus([_ayni_nokta("fm:10", 52.5 + dx, 34 + dy)]), TAKIM)
    assert s["notes"] == [{"player_id": 1, "name": "Oyuncu fm:10", "kind": tur, "meters": metre}]


def test_karsi_takim_haric():
    xi = _xi([("fm:10", 0.5, 0.5)])
    d = _dokunus([_ayni_nokta("fm:10", 50, 30), _ayni_nokta("fm:10", 100, 60, takim=RAKIP),
                  _ayni_nokta("fm:99", 10, 10, takim=RAKIP)])
    s = ortalama_dizilis(xi, d, TAKIM)
    assert s["players"][0]["real"] == {"x": 50.0, "y": 30.0} and s["players"][0]["touches"] == 30
    b = bolgeler(d, TAKIM, frozenset())
    assert sum(b["grid"]) == pytest.approx(30)


def test_dokunus_yoksa_none():
    bos = _dokunus([])
    assert ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), bos, TAKIM) is None
    assert ortalama_dizilis(None, _dokunus([_ayni_nokta("fm:10", 50, 30)]), TAKIM) is None
    assert bolgeler(bos, TAKIM, frozenset()) is None
    assert bolgeler(_dokunus([_ayni_nokta("fm:10", 50, 30, takim=RAKIP)]), TAKIM, frozenset()) is None


# ---------------- bölgeler ----------------

def test_bolge_yuzdeleri():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50, 50], [10, 10, 30, 50])])
    assert bolgeler(d, TAKIM, frozenset())["lanes"] == {"left": 50, "center": 25, "right": 25}


def test_bolge_ucte_bir_sinirlari():
    d = _dokunus([(1, TAKIM, "fm:10", [34.9, 35, 70, 105], [30, 30, 30, 30])])
    assert bolgeler(d, TAKIM, frozenset())["thirds"] == {"own": 25, "middle": 25, "final": 50}


def test_bolge_kanat_sinirlari():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50, 50], [0, 22.6, 22.7, 68])])
    assert bolgeler(d, TAKIM, frozenset())["lanes"] == {"left": 50, "center": 25, "right": 25}


def test_bolge_toplam_100():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50], [10, 30, 50])])
    b = bolgeler(d, TAKIM, frozenset())
    assert sum(b["lanes"].values()) == 100 and sorted(b["lanes"].values()) == [33, 33, 34]
    assert sum(b["thirds"].values()) == 100


def test_kaleci_haric_yuzdelerde():
    d = _dokunus([_ayni_nokta("fm:1", 5, 34, n=10), _ayni_nokta("fm:10", 80, 10, n=10)])
    b = bolgeler(d, TAKIM, frozenset({"fm:1"}))
    assert b["lanes"] == {"left": 100, "center": 0, "right": 0}
    assert b["thirds"] == {"own": 0, "middle": 0, "final": 100}
    assert sum(b["grid"]) == pytest.approx(20)


def test_kaleci_bilgisi_yok_ama_xi_kaleci():
    xi = _xi([("fm:1", 0.1, 0.5), ("fm:10", 0.6, 0.2)])
    d = _dokunus([_ayni_nokta("fm:1", 5, 34, n=10), _ayni_nokta("fm:10", 80, 10, n=10)])
    b = bolgeler(d, TAKIM, frozenset(), xi=xi)
    assert b["lanes"] == {"left": 100, "center": 0, "right": 0}
    assert sum(b["grid"]) == pytest.approx(20)


def test_izgara_mac_sayisina_bolunur():
    d = _dokunus([(1, TAKIM, "fm:10", [52, 52, 52, 52], [30, 30, 30, 30]), (2, TAKIM, "fm:10", [90], [60])])
    b = bolgeler(d, TAKIM, frozenset())
    assert (b["cols"], b["rows"], len(b["grid"])) == (21, 14, 294)
    assert max(b["grid"]) == 2.0
    assert sum(b["grid"]) == pytest.approx(2.5)


def test_izgara_sinir_noktalari():
    d = _dokunus([(1, TAKIM, "fm:10", [105, 0], [68, 0])])
    b = bolgeler(d, TAKIM, frozenset())
    assert b["grid"][13 * 21 + 20] == 1.0 and b["grid"][0] == 1.0
