import os
import time

import pytest

from taktik.kitap import kitap
from taktik.sablon import SablonHatasi, alanlar, doldur, guven
from taktik.sinyaller import Sinyal


S = {"rakip.korner_gol_payi": Sinyal(0.35, 9, "gol"), "rakip.ad": Sinyal("Beşiktaş", 1, "durum"),
     "rakip.mac_sayisi": Sinyal(12, 12, "mac"), "rakip.ilk_degisiklik_dk": Sinyal(57.6, 10, "mac"),
     "rakip.siniflanan_gol": Sinyal(4, 4, "gol"), "biz.en_iyi_hava_topu": Sinyal(92, 11, "oyuncu", "Vedat Muriqi"),
     "rakip.gol_ort": Sinyal(1.456, 12, "mac"), "rakip.xg_ort": Sinyal(None, 0, "mac")}


def test_sablon_bicimleri():
    assert doldur("{rakip.korner_gol_payi:yuzde|si}", S, "tr") == "%35'i"
    assert doldur("{rakip.korner_gol_payi:yuzde}", S, "en") == "35%"
    assert doldur("{rakip.ad|de} oynayacağız", S, "tr") == "Beşiktaş'ta oynayacağız"
    assert doldur("{rakip.ad|de}", S, "en") == "Beşiktaş"                      # İngilizcede ek yok
    assert doldur("{rakip.ilk_degisiklik_dk:dakika}", S, "tr") == "58."
    assert doldur("{rakip.ilk_degisiklik_dk:dakika}", S, "en") == "58'"
    assert doldur("{biz.en_iyi_hava_topu:ad} ({biz.en_iyi_hava_topu:sayi}. dilim)", S, "tr") == "Vedat Muriqi (92. dilim)"
    assert doldur("{rakip.gol_ort:ondalik}", S, "tr") == "1,5" and doldur("{rakip.gol_ort:ondalik}", S, "en") == "1.5"
    assert doldur("{rakip.xg_ort:ondalik}", S, "tr") == "—"                    # veri yok
    assert alanlar("{rakip.ad|de} ve {rakip.korner_gol_payi:yuzde|si}") == {"rakip.ad", "rakip.korner_gol_payi"}
    with pytest.raises(SablonHatasi):
        doldur("{rakip.yok}", S, "tr")
    with pytest.raises(SablonHatasi):
        alanlar("{rakip.ad:bilinmeyen}")


def test_guven_en_zayif_sinyal():
    g = guven({"rakip.mac_sayisi", "rakip.korner_gol_payi"}, S, "tr")      # 12 maç sağlam, 9 gol orta
    assert g["seviye"] == "orta" and "9 gole" in g["metin"]
    g = guven({"rakip.siniflanan_gol"}, S, "en")
    assert g["seviye"] == "az" and "4 goals" in g["metin"]
    assert guven({"rakip.ad"}, S, "tr")["seviye"] == "saglam"
    assert guven({"biz.en_iyi_hava_topu"}, S, "tr")["seviye"] == "saglam"   # oyuncu ≥ 10


def kural(id_="korner", kosul="rakip.korner_gol_payi >= 0.25 ve rakip.siniflanan_gol >= 6", **ek):
    satirlar = {"id": id_, "baslik": {"tr": "Kornerlerde dikkat", "en": "Corner threat"}, "taraf": "rakip",
                "durum": "taslak", "yazar": "claude", "oncelik": 2, "kosul": kosul,
                "oneri": {"tr": "Alan + adam savunma.", "en": "Mixed marking."},
                "neden": {"tr": "{rakip.ad} gollerinin {rakip.korner_gol_payi:yuzde|si} kornerden attı.",
                          "en": "{rakip.ad} scored {rakip.korner_gol_payi:yuzde} from corners."}} | ek
    return satirlar


def yaz(klasor, ad, kayitlar):
    import yaml

    (klasor / "kurallar").mkdir(exist_ok=True)
    yol = klasor / ("kurallar" if ad != "kartlar.yaml" else "") / ad
    yol.write_text(yaml.safe_dump(kayitlar, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return yol


def test_gecerli_kural_yuklenir(tmp_path):
    yaz(tmp_path, "duran_top.yaml", [kural()])
    k = kitap(tmp_path)
    assert k.hatalar == []
    (r,) = k.kurallar
    assert (r.id, r.kategori, r.oncelik, r.dosya) == ("korner", "duran_top", 2, "duran_top.yaml")
    assert r.kosul.sinyaller == {"rakip.korner_gol_payi", "rakip.siniflanan_gol"}


def test_hatali_kurallar_atlanir(tmp_path):
    yaz(tmp_path, "savunma.yaml", [
        kural(), kural(),                                                           # aynı id
        kural("bilinmeyen", "rakip.olmayan_sinyal > 1"),
        kural("dil", oneri={"tr": "Sadece Türkçe."}),
        kural("sablon", neden={"tr": "{rakip.olmayan}", "en": "{rakip.olmayan}"}),
        kural("oncelik", oncelik=5),
        kural("taraf", taraf="herkes"),
        kural("biz-rakip", "biz.en_iyi_hava_topu > 80"),                          # biz sinyali, taraf rakip
        kural("etki", dizilis_etkisi={"3-5-2": 0.1}),                              # yalnız dizilis.yaml'da
        kural("kosul", "rakip.korner_gol_payi >"),
        kural("gecerli-2"),
    ])
    k = kitap(tmp_path)
    assert [r.id for r in k.kurallar] == ["korner", "gecerli-2"]
    assert len(k.hatalar) == 9 and all(h["dosya"] == "savunma.yaml" and h["mesaj"] for h in k.hatalar)
    assert {h["id"] for h in k.hatalar} >= {"korner", "bilinmeyen", "dil", "sablon", "oncelik", "taraf", "biz-rakip",
                                            "etki", "kosul"}


def test_dizilis_etkisi_dizilis_dosyasinda_gecerli(tmp_path):
    yaz(tmp_path, "dizilis.yaml", [kural("uc-stoper", "biz.en_iyi_hava_topu < 30 ve rakip.korner_gol_payi > 0.3",
                                         taraf="iki_taraf", dizilis_etkisi={"3-5-2": 0.1, "5-3-2": 0.05})])
    k = kitap(tmp_path)
    assert k.hatalar == [] and k.kurallar[0].dizilis_etkisi == {"3-5-2": 0.1, "5-3-2": 0.05}


def test_bozuk_yaml_dosyasi_atlanir(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("hucum-1")])
    (tmp_path / "kurallar" / "savunma.yaml").write_text("- id: x\n\tbaslik: bozuk\n", encoding="utf-8")
    k = kitap(tmp_path)
    assert [r.id for r in k.kurallar] == ["hucum-1"]
    assert k.hatalar[0]["dosya"] == "savunma.yaml" and k.hatalar[0]["id"] is None


def test_kartlar_yuklenir(tmp_path):
    yaz(tmp_path, "kartlar.yaml", [
        {"id": "4231-stoper", "dizilis": ["4-2-3-1"], "konu": "stoper", "durum": "taslak", "yazar": "claude",
         "anahtar": {"tr": ["stoper", "stoper ikilisi"], "en": ["centre-back"]},
         "metin": {"tr": "Biri öne çıkar, biri süpürür.", "en": "One steps out, one covers."}},
        {"id": "eksik-dil", "dizilis": ["4-4-2"], "konu": "bek", "durum": "taslak", "yazar": "claude",
         "anahtar": {"tr": ["bek"]}, "metin": {"tr": "x"}},
    ])
    k = kitap(tmp_path)
    assert [c.id for c in k.kartlar] == ["4231-stoper"] and k.hatalar[0]["id"] == "eksik-dil"


def test_dosya_degisince_yeniden_yuklenir(tmp_path):
    yol = yaz(tmp_path, "baski.yaml", [kural("b1")])
    assert len(kitap(tmp_path).kurallar) == 1
    yaz(tmp_path, "baski.yaml", [kural("b1"), kural("b2")])
    ileri = time.time() + 5
    os.utime(yol, (ileri, ileri))
    assert [r.id for r in kitap(tmp_path).kurallar] == ["b1", "b2"]
