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
