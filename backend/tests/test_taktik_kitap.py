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
    assert doldur("{biz.en_iyi_hava_topu:sira} dilim", S, "tr") == "92. dilim"
    assert [doldur("{x.a:sira}", {"x.a": Sinyal(n, 1, "mac")}, "en") for n in (1, 2, 3, 4, 11, 12, 13, 21, 92, 100)] ==         ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "92nd", "100th"]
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


# ---------------- gerçek kural kitabı (Görev 7) ----------------

KATEGORILER = {"savunma", "hucum", "oyun_yapisi", "duran_top", "baski", "son_dakikalar", "eksikler", "eslesmeler",
               "dizilis"}


def ornek_sinyaller():
    """Her bilinen sinyal için türüne uygun örnek değer (şablon doldurma denemesi)."""
    from taktik.sinyaller import BILINEN_SINYALLER

    def deger(ad):
        if ad.endswith(".ad"):
            return "Takım"
        if ad.endswith("en_cok_dizilis"):
            return "4-4-2"
        if ad.endswith("_pozisyonlar"):
            return ["Centre-Back"]
        if ad.endswith("kilit_eksik"):
            return True
        if ad.endswith("dizilise_gore_puan"):
            return {"4-4-2": 1.5}
        if "dilim" in ad and "payi" not in ad:
            return 70.0
        if ad.endswith("_dk"):
            return 61.0
        if "payi" in ad or ad.endswith(("bagimliligi", "olasiligi", "lideri", "yuku_sag", "yuku_sol")):
            return 0.3
        return 1.5

    return {ad: Sinyal(deger(ad), 12, "mac", "Oyuncu Adı") for ad in BILINEN_SINYALLER}


def test_gercek_kitap_sifir_hata():
    k = kitap()
    assert k.hatalar == []


def test_gercek_kitap_kapsami():
    k = kitap()
    assert 25 <= len(k.kurallar) <= 40           # 8.7c: +7 oyun yapısı kuralı
    sayim = {kat: sum(r.kategori == kat for r in k.kurallar) for kat in KATEGORILER}
    assert set(r.kategori for r in k.kurallar) == KATEGORILER and min(sayim.values()) >= 2, sayim
    assert len(k.kartlar) >= 10
    assert all(r.durum in ("taslak", "onayli") and r.yazar for r in k.kurallar + k.kartlar)      # kullanıcı onayladıkça onayli olur
    assert any(r.taraf == "iki_taraf" for r in k.kurallar if r.kategori == "eslesmeler")
    assert any(r.dizilis_etkisi for r in k.kurallar if r.kategori == "dizilis")


def test_her_sablon_doldurulabilir():
    s = ornek_sinyaller()
    for r in kitap().kurallar:
        for dil in ("tr", "en"):
            assert ":sayi}th" not in r.neden[dil] + r.oneri[dil], r.id          # sıra sayısı için :sira
            for metin in (r.oneri[dil], r.neden[dil], r.baslik[dil]):
                dolu = doldur(metin, s, dil)
                assert "{" not in dolu and "—" not in dolu, (r.id, dil, dolu)
        assert r.kosul.degerlendir({a: v.deger for a, v in s.items()}) is not None, r.id


# ---------------- son inceleme düzeltmeleri ----------------

def test_tur_uyusmazligi_sablon_hatasi_olur():
    with pytest.raises(SablonHatasi):
        doldur("{rakip.dizilis:sayi}", {"rakip.dizilis": Sinyal("4-4-2", 3, "mac")}, "tr")
    with pytest.raises(SablonHatasi):
        doldur("{rakip.liste:sayi}", {"rakip.liste": Sinyal(["a"], 1, "durum")}, "tr")
    assert doldur("{rakip.liste}", {"rakip.liste": Sinyal(["Centre-Back", "Left-Back"], 1, "durum")}, "tr") == "Centre-Back, Left-Back"
    assert doldur("{biz.en_iyi_hava_topu:ad|e}", S, "tr") == "Vedat Muriqi'ye"


@pytest.mark.parametrize("metin", ["{rakip.ad:yüzde}", "{rakip.ad|sı}", "{Rakip.ad}", "{rakip.ad:sira|e}", "{rakip.ad:dakika|de}"])
def test_taninmayan_alan_hata_verir(metin):
    with pytest.raises(SablonHatasi):
        alanlar(metin)


def test_yanlis_tipli_kayitlar_kitabi_dusurmez(tmp_path):
    yaz(tmp_path, "savunma.yaml", [
        kural("liste-metin", oneri={"tr": ["a", "b"], "en": ["a"]}),
        kural("liste-oncelik", oncelik=[1]),
        kural("sozluk-taraf", taraf={"x": 1}),
        kural("gecerli"),
    ])
    yaz(tmp_path, "kartlar.yaml", [
        {"id": "metin-anahtar", "dizilis": ["4-4-2"], "konu": "bek", "durum": "taslak", "yazar": "c",
         "anahtar": {"tr": "bek", "en": "full-back"}, "metin": {"tr": "x", "en": "y"}},
        {"id": "liste-metin", "dizilis": ["4-4-2"], "konu": "bek", "durum": "taslak", "yazar": "c",
         "anahtar": {"tr": ["bek"], "en": ["full-back"]}, "metin": {"tr": ["x"], "en": ["y"]}},
    ])
    k = kitap(tmp_path)
    assert [r.id for r in k.kurallar] == ["gecerli"] and k.kartlar == []
    assert {h["id"] for h in k.hatalar} == {"liste-metin", "liste-oncelik", "sozluk-taraf", "metin-anahtar"}


def test_bilinmeyen_baslik_dosyasi_reddedilir(tmp_path):
    yaz(tmp_path, "genel.yaml", [kural("g1")])
    k = kitap(tmp_path)
    assert k.kurallar == [] and k.hatalar[0]["dosya"] == "genel.yaml" and "başlık" in k.hatalar[0]["mesaj"]


# ---------------- bastirir (8.7c) ----------------

def test_bastirir_okunur(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", bastirir=["eski"]), kural("eski")])
    k = kitap(tmp_path)
    assert k.hatalar == [] and [r.bastirir for r in k.kurallar] == [("eski",), ()]


def test_bastirir_bilinmeyen_id_hata(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", bastirir=["yok-boyle"]), kural("eski")])
    k = kitap(tmp_path)
    assert [r.id for r in k.kurallar] == ["eski"]
    assert k.hatalar[0]["id"] == "yeni" and "bastirir" in k.hatalar[0]["mesaj"]


def test_bastirir_kendini_hata(tmp_path):
    yaz(tmp_path, "hucum.yaml", [kural("yeni", bastirir=["yeni"])])
    k = kitap(tmp_path)
    assert k.kurallar == [] and "bastirir" in k.hatalar[0]["mesaj"]


def test_oyun_yapisi_kurallari_yuklenir():
    k = kitap()
    oyun = {r.id: r for r in k.kurallar if r.kategori == "oyun_yapisi"}
    assert set(oyun) == {"rakip-sol-kanat-agirlikli", "rakip-sag-kanat-agirlikli", "rakip-sol-bek-ileride",
                         "rakip-sag-bek-ileride", "rakip-onde-oynuyor", "rakip-derin-blok", "oyun-kurucuyu-kapat"}
    assert all(r.durum == "taslak" and r.yazar == "claude" and r.taraf == "rakip" for r in oyun.values())
    assert all("rakip.mac_sayisi" in r.kosul.sinyaller for r in oyun.values())
    assert oyun["rakip-sol-bek-ileride"].bastirir == ("sol-bek-arkasi",)
    assert oyun["rakip-sag-bek-ileride"].bastirir == ("sag-bek-arkasi",)
    # Kullanıcının onayladığı sezonluk oyun kurucu kuralı öncelikli (aynı öneri iki kez görünmesin)
    assert {r.id: r for r in k.kurallar}["oyun-kurucuyu-baskila"].bastirir == ("oyun-kurucuyu-kapat",)


def test_gecersiz_yon_hata_verir(tmp_path):
    yaz(tmp_path, "duran_top.yaml", [kural("r1", "rakip.gol_ort > 0", yon="yan")])
    k = kitap(tmp_path)
    assert k.kurallar == [] and "yon" in k.hatalar[0]["mesaj"]
