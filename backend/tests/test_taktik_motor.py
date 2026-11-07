import pandas as pd
import pytest

from taktik import motor
from taktik.kitap import kitap
from taktik.sinyaller import Sinyal, TakimVerisi
from tests.test_taktik_kitap import kural, yaz


def sinyaller(**ek):
    s = {"rakip.ad": Sinyal("Beşiktaş", 1, "durum"), "rakip.korner_gol_payi": Sinyal(0.35, 20, "gol"),
         "rakip.gol_ort": Sinyal(1.6, 12, "mac"), "rakip.puan_ort": Sinyal(1.8, 7, "mac"),
         "rakip.xg_ort": Sinyal(1.2, 3, "mac"), "rakip.yenen_ort": Sinyal(None, 0, "mac"),
         "rakip.siniflanan_gol": Sinyal(8, 8, "gol"),
         "biz.en_iyi_hava_topu": Sinyal(92, 11, "oyuncu", "Muriqi")}
    return s | ek


def test_siralama_ve_kisa_liste(tmp_path):
    # gol_ort sağlam (12 maç), puan_ort orta (7), xg_ort az (3)
    yaz(tmp_path, "hucum.yaml", [
        kural("r1", "rakip.gol_ort > 0", oncelik=1), kural("r2", "rakip.puan_ort > 0", oncelik=1),
        kural("r3", "rakip.xg_ort > 0", oncelik=2), kural("r4", "rakip.gol_ort > 0", oncelik=2),
        kural("r5", "rakip.gol_ort > 0", oncelik=3), kural("r6", "rakip.xg_ort > 0", oncelik=3),
        kural("r7", "rakip.xg_ort > 0", oncelik=1), kural("tetiklenmez", "rakip.gol_ort > 5"),
    ])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert [o["id"] for o in c["oneriler"]] == ["r1", "r2", "r7", "r4", "r3", "r5", "r6"]
    assert [o["id"] for o in c["kisa_liste"]] == ["r1", "r2", "r7", "r4", "r3"]
    assert c["oneriler"][0]["guven"]["seviye"] == "saglam" and c["oneriler"][2]["guven"]["seviye"] == "az"
    assert c["oneriler"][0]["neden"] == "Beşiktaş gollerinin %35'i kornerden attı."
    assert c["sinyaller"]["rakip.gol_ort"] == {"deger": 1.6, "ornek": 12, "etiket": None}


def test_veri_yok_calismayanlarda(tmp_path):
    yaz(tmp_path, "savunma.yaml", [kural("yenen", "rakip.yenen_ort > 1 ve rakip.gol_ort > 0")])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert c["oneriler"] == []
    assert c["calismayanlar"] == [{"id": "yenen", "kategori": "savunma", "baslik": "Kornerlerde dikkat",
                                   "eksik_sinyaller": ["rakip.yenen_ort"]}]


def test_iki_taraf_kurali_biz_yokken_atlanir(tmp_path):
    yaz(tmp_path, "eslesmeler.yaml", [kural("hava", "biz.en_iyi_hava_topu > 80", taraf="iki_taraf")])
    k = kitap(tmp_path)
    bos = motor.calistir(sinyaller(), k, "tr", biz_var=False)
    assert bos["oneriler"] == [] and bos["calismayanlar"] == []
    assert [o["id"] for o in motor.calistir(sinyaller(), k, "tr", biz_var=True)["oneriler"]] == ["hava"]


def test_kategori_filtresi_ve_dizilis_etkileri(tmp_path):
    yaz(tmp_path, "duran_top.yaml", [kural("korner")])
    yaz(tmp_path, "hucum.yaml", [kural("hucum", "rakip.gol_ort > 0")])
    yaz(tmp_path, "dizilis.yaml", [kural("uc-stoper", "rakip.korner_gol_payi > 0.3", dizilis_etkisi={"3-5-2": 0.1}),
                                   kural("bes", "rakip.gol_ort > 0", dizilis_etkisi={"3-5-2": 0.05, "5-3-2": 0.1})])
    k = kitap(tmp_path)
    assert [o["id"] for o in motor.calistir(sinyaller(), k, "tr", False, kategori="duran_top")["oneriler"]] == ["korner"]
    etki = motor.calistir(sinyaller(), k, "tr", False)["dizilis_etkileri"]
    assert etki == {"3-5-2": pytest.approx(0.15), "5-3-2": pytest.approx(0.1)}


def test_taslak_etiketi_ve_iki_dil(tmp_path):
    yaz(tmp_path, "duran_top.yaml", [kural()])
    o = motor.calistir(sinyaller() | {"rakip.siniflanan_gol": Sinyal(8, 8, "gol")},
                       kitap(tmp_path), "en", biz_var=False)["oneriler"][0]
    assert (o["durum"], o["yazar"], o["baslik"], o["oneri"]) == ("taslak", "claude", "Corner threat", "Mixed marking.")
    assert o["neden"] == "Beşiktaş scored 35% from corners."


def test_mac_verisi_olmayan_rakip(monkeypatch):
    bos = pd.DataFrame()
    monkeypatch.setattr(motor, "yukle", lambda kid, son=10: TakimVerisi({"id": kid, "name": "Yeni"}, None, bos, bos,
                                                                         bos, bos, []))
    c = motor.oneriler(7)
    assert c["neden"] == "mac_verisi_yok" and c["oneriler"] == [] and c["kisa_liste"] == []
    assert c["rakip"]["id"] == 7


def test_ayni_takim_hatasi():
    with pytest.raises(ValueError, match="ayni_takim"):
        motor.oneriler(5, kendi_id=5)


@pytest.mark.db
def test_ayni_takim_400_ve_kurallar(client):
    kulupler = client.get("/api/v2/clubs/search", params={"q": "trabzon"}).json()["clubs"]
    if not kulupler:
        pytest.skip("Kulüp verisi yok")
    kid = kulupler[0]["id"]
    assert client.get(f"/api/v2/tactics/{kid}", params={"vs": kid}).status_code == 400
    c = client.get(f"/api/v2/tactics/{kid}", params={"last": 5}).json()
    assert {"oneriler", "kisa_liste", "calismayanlar", "hatalar", "sinyaller"} <= set(c)
    k = client.get("/api/v2/tactics/rules").json()
    assert {"kurallar", "kartlar", "hatalar", "sayilar"} <= set(k)
    assert k["kartlar"] and all(c["anahtar"]["en"] for c in k["kartlar"])          # İngilizce kart konusu için


def test_calisma_aninda_bozulan_kural_atlanir(tmp_path):
    from taktik.kitap import Kitap
    from taktik.kosul import derle as derle_

    k = kitap(tmp_path) if False else None
    yaz(tmp_path, "hucum.yaml", [kural("iyi", "rakip.gol_ort > 0")])
    k = kitap(tmp_path)
    bozuk = k.kurallar[0].__class__(**{**k.kurallar[0].__dict__, "id": "bozuk",
                                       "neden": {"tr": "{rakip.ad:sayi}", "en": "{rakip.ad:sayi}"}})
    patlak = k.kurallar[0].__class__(**{**k.kurallar[0].__dict__, "id": "patlak", "kosul": derle_("rakip.gol_ort > 0")})
    patlak.kosul.degerlendir = lambda s: (_ for _ in ()).throw(RecursionError("derin"))
    c = motor.calistir(sinyaller(), Kitap([k.kurallar[0], bozuk, patlak], [], []), "tr", biz_var=False)
    assert [o["id"] for o in c["oneriler"]] == ["iyi"]
    assert {h["id"] for h in c["hatalar"]} == {"bozuk", "patlak"}


def test_sinyal_hesabi_hatasi_o_grubu_bos_birakir(monkeypatch):
    from taktik import sinyaller as sm
    from tests.test_taktik_sinyaller import ornek_veri

    def patla(t):
        raise ZeroDivisionError("beklenmedik")
    monkeypatch.setattr(sm, "_MAC_HESAPLARI", (sm._genel, patla))
    s = sm.mac_sinyalleri(ornek_veri())
    assert s["mac_sayisi"].deger == 4 and s["korner_gol_payi"].deger is None


def test_ayni_takim_ozel_hata():
    with pytest.raises(motor.AyniTakim):
        motor.oneriler(5, kendi_id=5)


# ---------------- bastirir (8.7c) ----------------

def test_bastirilan_kural_gizlenir(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", "rakip.gol_ort > 0", bastirir=["eski"]), kural("eski", "rakip.puan_ort > 0")])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert [o["id"] for o in c["oneriler"]] == ["yeni"] and [o["id"] for o in c["kisa_liste"]] == ["yeni"]


def test_bastiran_tetiklenmezse_bastirilan_gorunur(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", "rakip.yenen_ort > 0", bastirir=["eski"]), kural("eski", "rakip.puan_ort > 0")])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert [o["id"] for o in c["oneriler"]] == ["eski"]
    assert [x["id"] for x in c["calismayanlar"]] == ["yeni"]


def test_bastirilan_calismayanlara_girmez(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", "rakip.gol_ort > 0", bastirir=["eski"]), kural("eski", "rakip.puan_ort > 0")])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert c["calismayanlar"] == []


def test_bastirilan_veri_yoksa_calismayanlarda_gorunmez(tmp_path):
    # spec §4.3: bastıran tetiklendiyse bastırılan, verisi olmadığı için "çalışmayan" olarak da listelenmez (inceleme M1)
    yaz(tmp_path, "hucum.yaml", [kural("yeni", "rakip.gol_ort > 0", bastirir=["eski"]),
                                 kural("eski", "rakip.yenen_ort > 0")])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert [o["id"] for o in c["oneriler"]] == ["yeni"] and c["calismayanlar"] == []


def test_bastirilan_dizilis_etkisi_eklenmez(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", "rakip.gol_ort > 0", bastirir=["eski"]),
                                 kural("eski", "rakip.puan_ort > 0", dizilis_etkisi={"4-4-2": 3})])
    c = motor.calistir(sinyaller(), kitap(tmp_path), "tr", biz_var=False)
    assert c["dizilis_etkileri"].get("4-4-2", 0) == 0


def test_yon_filtresi_diger_yondeki_kurali_gizler(tmp_path):
    yaz(tmp_path, "duran_top.yaml", [kural("savun", "rakip.gol_ort > 0", yon="savunma"),
                                     kural("saldir", "rakip.gol_ort > 0", yon="hucum")])
    k = kitap(tmp_path)
    assert [o["id"] for o in motor.calistir(sinyaller(), k, "tr", False, yon="savunma")["oneriler"]] == ["savun"]
    assert {o["id"] for o in motor.calistir(sinyaller(), k, "tr", False)["oneriler"]} == {"savun", "saldir"}


def test_duran_top_kurallarinda_yon_belli():
    kurallar = [r for r in kitap().kurallar if r.kategori == "duran_top"]
    assert {r.id: r.yon for r in kurallar} == {"korner-tehdidi": "savunma", "korner-zaafi": "hucum",
                                               "serbest-vurus-zaafi": "hucum", "penalti-veren-savunma": "hucum"}
