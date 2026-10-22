from taktik.dogrula import karsilastir
from taktik.sinyaller import hesapla
from tests.test_taktik_sinyaller import ornek_veri


def test_sinyaller_rakip_sayfasiyla_ayni():
    t = ornek_veri()
    satirlar = karsilastir(hesapla(t), t.analiz, t.eksikler)
    assert len(satirlar) >= 10
    assert all(s["esit"] for s in satirlar), [s for s in satirlar if not s["esit"]]


def test_fark_yakalanir():
    t = ornek_veri()
    s = hesapla(t)
    s["rakip.topa_sahip_olma"] = s["rakip.topa_sahip_olma"].__class__(99.0, 4, "mac")
    bozuk = [x for x in karsilastir(s, t.analiz, t.eksikler) if not x["esit"]]
    assert [x["sinyal"] for x in bozuk] == ["rakip.topa_sahip_olma"]
