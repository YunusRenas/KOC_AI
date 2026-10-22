import pandas as pd
import pytest

from opponent import analiz
from taktik.sinyaller import BILINEN_SINYALLER, CEZA_SAHASI, TakimVerisi, hesapla, mac_sinyalleri
from tests.test_opponent import kadro, maclar


KULUP = {"id": 1, "name": "Beşiktaş"}


def olay(mid, takim, tur, dk, durum=None, penalti=False, oyuncu=None, kaynak="fotmob"):
    return {"source": kaynak, "match_id": mid, "team_ref": takim, "type": tur, "minute": dk, "situation": durum,
            "penalty": penalti, "player_ref": oyuncu, "assist_ref": None}


def sut(mid, takim, x, y, xg, tur):
    return {"source": "fotmob", "match_id": mid, "team_ref": takim, "x": x, "y": y, "xg": xg, "shot_type": tur,
            "player_ref": "p10", "player_id": None, "minute": 50, "result": "Miss", "situation": "RegularPlay"}


def ornek_veri():
    """4 maç: 2G-1B-1M, 5 attı 5 yedi. Son maç ilk sırada (match_id 100)."""

    m = maclar(["4-4-2", "4-4-2", "4-4-2", "4-3-3"], [(2, 0), (1, 1), (0, 3), (2, 1)])
    refler = [f"p{i}" for i in range(1, 12)]
    o = pd.DataFrame([{**r, "minute_in": 0} for mid in m.match_id for r in kadro(mid, refler)]
                     + [{**kadro(100, ["p12"])[0], "starter": False, "x": None, "y": None, "minute_in": 60},
                        {**kadro(101, ["p13"])[0], "starter": False, "x": None, "y": None, "minute_in": 70}])
    olaylar = pd.DataFrame([
        olay(100, "fm:1", "goal", 10, "FromCorner", oyuncu="p10"), olay(100, "fm:1", "goal", 80, "RegularPlay", oyuncu="p10"),
        olay(101, "fm:1", "goal", 50, "FastBreak", oyuncu="p11"),
        olay(103, "fm:1", "goal", 88, "Penalty", penalti=True, oyuncu="p10"), olay(103, "fm:1", "goal", 30, "FromCorner", oyuncu="p11"),
        olay(101, "fm:901", "goal", 85, "RegularPlay"),
        olay(102, "fm:902", "goal", 5, "RegularPlay"), olay(102, "fm:902", "goal", 60, "FromCorner"), olay(102, "fm:902", "goal", 89, "FastBreak"),
        olay(103, "fm:903", "goal", 77, "RegularPlay"),
        olay(100, "fm:1", "yellow", 20), olay(101, "fm:1", "yellow", 40), olay(102, "fm:1", "yellow", 70),
        olay(102, "fm:1", "red", 75), olay(102, "fm:902", "yellow", 30),
    ])
    sutlar = pd.DataFrame([
        sut(100, "fm:1", 95, 34, 0.2, "Header"), sut(100, "fm:1", 80, 34, 0.05, "RightFoot"),
        sut(101, "fm:1", 100, 30, 0.4, "LeftFoot"), sut(101, "fm:1", 95, 10, 0.03, "Header"),
        sut(101, "fm:901", 95, 34, 0.1, "Header"), sut(101, "fm:901", 98, 30, 0.3, "RightFoot"),
    ])
    eksik = [{"player_id": 5, "name": "X", "sub_position": "Centre-Back", "position": "Defender", "type": "injury"}]
    return TakimVerisi(KULUP, analiz(m, o, olaylar, sutlar), m, o, olaylar, sutlar, eksik)


def test_genel_sinyaller():
    s = mac_sinyalleri(ornek_veri())
    assert s["ad"].deger == "Beşiktaş"
    assert (s["mac_sayisi"].deger, s["mac_sayisi"].ornek, s["mac_sayisi"].tur) == (4, 4, "mac")
    assert s["puan_ort"].deger == pytest.approx(7 / 4)
    assert s["gol_ort"].deger == pytest.approx(5 / 4) and s["yenen_ort"].deger == pytest.approx(5 / 4)
    assert s["gol_yemeden_payi"].deger == pytest.approx(0.25)
    assert s["xg_ort"].deger == pytest.approx(1.5) and s["topa_sahip_olma"].deger == pytest.approx(55.0)
    assert s["ic_saha_puan"].deger == pytest.approx(1.5) and s["deplasman_puan"].deger == pytest.approx(2.0)


def test_zamanlama_paylari():
    s = mac_sinyalleri(ornek_veri())
    assert s["son15_yenen_payi"].deger == pytest.approx(3 / 5)
    assert (s["son15_yenen_payi"].ornek, s["son15_yenen_payi"].tur) == (5, "gol")
    assert s["ilk15_yenen_payi"].deger == pytest.approx(1 / 5)
    assert s["son15_atilan_payi"].deger == pytest.approx(2 / 5)
    assert s["ilk_yari_atilan_payi"].deger == pytest.approx(2 / 5)
    assert sum(s[f"atilan_dilim_payi_{i}"].deger for i in range(6)) == pytest.approx(1.0)


def test_gol_turu_paylari():
    s = mac_sinyalleri(ornek_veri())
    assert s["korner_gol_payi"].deger == pytest.approx(2 / 5)
    assert s["kontra_gol_payi"].deger == pytest.approx(1 / 5)
    assert s["penalti_gol_payi"].deger == pytest.approx(1 / 5)
    assert s["duran_top_gol_payi"].deger == 0
    assert (s["siniflanan_gol"].deger, s["siniflanan_gol"].tur) == (5, "gol")
    assert s["korner_yenen_payi"].deger == pytest.approx(1 / 5) and s["kontra_yenen_payi"].deger == pytest.approx(1 / 5)


def test_sut_sinyalleri():
    s = mac_sinyalleri(ornek_veri())
    assert CEZA_SAHASI == (88.5, 13.84, 54.16)
    assert (s["kafa_sut_payi"].deger, s["kafa_sut_payi"].ornek, s["kafa_sut_payi"].tur) == (0.5, 4, "sut")
    assert s["uzak_sut_payi"].deger == pytest.approx(0.5)            # x 80 ve y 10 ceza sahası dışında
    assert s["sut_basi_xg"].deger == pytest.approx(0.17)
    assert s["yenen_kafa_sut_payi"].deger == pytest.approx(0.5) and s["yenen_sut_basi_xg"].deger == pytest.approx(0.2)


def test_dizilis_ve_oyuncu_sinyalleri():
    s = mac_sinyalleri(ornek_veri())
    assert (s["en_cok_dizilis"].deger, s["en_cok_dizilis"].ornek) == ("4-4-2", 3)
    assert s["dizilis_payi"].deger == pytest.approx(0.75) and s["dizilis_cesidi"].deger == 2
    assert s["dizilise_gore_puan"].deger == {"4-4-2": pytest.approx(4 / 3), "4-3-3": pytest.approx(3.0)}
    assert (s["gol_bagimliligi"].deger, s["gol_bagimliligi"].etiket) == (pytest.approx(3 / 5), "P10")
    assert (s["en_golcu"].deger, s["en_golcu"].etiket) == (3, "P10")
    assert s["eksik_pozisyonlar"].deger == ["Centre-Back"] and s["eksik_sayisi"].deger == 1
    assert s["kilit_eksik"].deger is False


def test_disiplin_ve_degisiklik():
    s = mac_sinyalleri(ornek_veri())
    assert s["sari_ort"].deger == pytest.approx(3 / 4)               # rakibin sarısı sayılmaz
    assert s["kirmizi_toplam"].deger == 1
    assert (s["ilk_degisiklik_dk"].deger, s["ilk_degisiklik_dk"].ornek) == (pytest.approx(65.0), 2)


def test_golsuz_takimda_paylar_bos():
    m = maclar(["4-4-2"] * 3, [(0, 0)] * 3)
    bos = pd.DataFrame(columns=["source", "match_id", "team_ref", "type", "minute", "situation", "penalty",
                                "player_ref", "assist_ref"])
    t = TakimVerisi(KULUP, analiz(m, pd.DataFrame(), bos, pd.DataFrame()), m, pd.DataFrame(), bos, pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["korner_gol_payi"].deger is None and s["son15_atilan_payi"].deger is None
    assert s["gol_bagimliligi"].deger is None and s["kafa_sut_payi"].deger is None
    assert s["gol_ort"].deger == 0 and s["gol_yemeden_payi"].deger == 1.0


def test_ayrintisiz_ligde_bos():
    m = maclar(["4-4-2"] * 2, [(1, 0), (0, 1)], kaynak="kaggle_tm")
    olaylar = pd.DataFrame([olay(100, "fm:1", "goal", 20, kaynak="kaggle_tm"), olay(101, "fm:901", "goal", 70, kaynak="kaggle_tm")])
    t = TakimVerisi(KULUP, analiz(m, pd.DataFrame(), olaylar, pd.DataFrame()), m, pd.DataFrame(), olaylar, pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["korner_gol_payi"].deger is None and s["siniflanan_gol"].deger is None
    assert s["kafa_sut_payi"].deger is None
    assert s["gol_ort"].deger == pytest.approx(0.5) and s["son15_yenen_payi"].deger == 0


def test_mac_verisi_yoksa_sadece_ad_ve_sayi():
    t = TakimVerisi(KULUP, None, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["ad"].deger == "Beşiktaş" and s["mac_sayisi"].deger == 0
    assert all(v.deger is None for k, v in s.items() if k not in ("ad", "mac_sayisi"))


def test_onekler_ve_bilinen_adlar():
    r = ornek_veri()
    tek = hesapla(r, None)
    assert tek and all(k.startswith("rakip.") for k in tek) and set(tek) <= BILINEN_SINYALLER
    iki = hesapla(r, ornek_veri())
    assert "biz.mac_sayisi" in iki and set(iki) <= BILINEN_SINYALLER
