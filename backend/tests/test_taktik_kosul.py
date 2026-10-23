import pytest

from taktik.kosul import KosulHatasi, derle


S = {"rakip.korner_gol_payi": 0.3, "rakip.siniflanan_gol": 8, "rakip.en_cok_dizilis": "4-1-4-1", "rakip.xg_ort": None}


def test_karsilastirma_ve_baglaclar():
    assert derle("rakip.korner_gol_payi >= 0.25 ve rakip.siniflanan_gol >= 6").degerlendir(S) is True
    assert derle("rakip.korner_gol_payi > 0.5 veya değil (rakip.siniflanan_gol < 6)").degerlendir(S) is True
    assert derle('rakip.en_cok_dizilis içinde ["4-4-2", "4-1-4-1"]').degerlendir(S) is True
    assert derle("rakip.korner_gol_payi > 0.5").degerlendir(S) is False


def test_uc_degerli_mantik():
    assert derle("rakip.xg_ort > 1").degerlendir(S) is None
    assert derle("rakip.xg_ort > 1 ve rakip.siniflanan_gol > 100").degerlendir(S) is False    # yanlış ve ? = yanlış
    assert derle("rakip.xg_ort > 1 veya rakip.siniflanan_gol > 1").degerlendir(S) is True     # doğru veya ? = doğru
    assert derle("değil rakip.xg_ort > 1").degerlendir(S) is None
    assert derle("rakip.olmayan_sinyal > 1").degerlendir(S) is None


def test_sinyal_adlari():
    assert derle("rakip.a > 1 ve biz.b < 2").sinyaller == {"rakip.a", "biz.b"}


def test_bicim_toleransi():
    assert derle("rakip.korner_gol_payi ≥ 0.25 VE rakip.siniflanan_gol ≠ 0").degerlendir(S) is True
    assert derle('rakip.en_cok_dizilis icinde ["4-1-4-1"]').degerlendir(S) is True
    # Tırnak içindeki "ve" metin olarak kalır
    assert derle('rakip.en_cok_dizilis == "ve"').degerlendir({"rakip.en_cok_dizilis": "ve"}) is True


@pytest.mark.parametrize("kotu", ["__import__('os')", "rakip.a()", "rakip.a[0] > 1", "lambda: 1", "rakip.a > 1 +",
                                  "x > 1", "", "rakip.a.b > 1", "sistem.a > 1", "rakip.__class__ > 1",
                                  "rakip > 1", "rakip.a > biz"])
def test_yasak_ve_bozuk_kosullar_reddedilir(kotu):
    with pytest.raises(KosulHatasi):
        derle(kotu)


def test_tekli_eksi_ve_derin_ic_ice_motoru_dusurmez():
    assert derle("-rakip.ad > 1").degerlendir({"rakip.ad": "Beşiktaş"}) is None
    assert derle("-rakip.a < 0").degerlendir({"rakip.a": 2}) is True
    with pytest.raises(KosulHatasi):
        derle("değil " * 3000 + "rakip.a > 1")
