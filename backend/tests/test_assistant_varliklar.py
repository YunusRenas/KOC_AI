import time
from datetime import date

import pytest

import assistant.cozumle as cozumle
from assistant.cozumle import normalize
from assistant.varliklar import Varliklar, cikar, ek_soy, kurallar, sozlukte


BUGUN = date(2026, 10, 21)


@pytest.fixture
def sahte_dizin(monkeypatch):
    """Veritabanı olmadan çözümleme: küçük, sabit bir oyuncu/kulüp dizini."""

    d = cozumle._Dizin()
    oyuncular = [
        (1, "İrfan Can Kahveci", 10, "Fenerbahçe", 2_500_000),
        (2, "İrfan Can Eğribayat", 20, "Gençlerbirliği", 1_200_000),
        (3, "Victor Osimhen", 30, "Galatasaray", 65_000_000),
        (4, "Kerem Aktürkoğlu", 10, "Fenerbahçe", 18_000_000),
        (5, "Marco Asensio", 10, "Fenerbahçe", 12_000_000),
        (6, "Lamine Yamal", 40, "FC Barcelona", 200_000_000),
        (7, "Hakan Atış", 50, "Kocaelispor", 300_000),
        (8, "Lis Behrami", 60, "Ballkani", 200_000),
        (9, "Hugo Picard", 80, "ESTAC Troyes", 1_000_000),
        (11, "Metehan Mert", 90, "Sivasspor", 400_000),
        (12, "İsmail Yüksek", 30, "Galatasaray", 15_000_000),
    ]
    d.oyuncular = [(i, ad, normalize(ad), k, ka, v) for i, ad, k, ka, v in oyuncular]
    d.kulupler = [(10, "Fenerbahçe", {"fenerbahce"}, 300_000_000), (40, "FC Barcelona", {"fc barcelona"}, 900_000_000),
                  (70, "Trabzonspor", {"trabzonspor"}, 180_000_000), (71, "Samsunspor", {"samsunspor"}, 60_000_000)]
    d.tm_kulup = {36: 10, 131: 40, 449: 70}
    d._zaman = time.monotonic()
    monkeypatch.setattr(cozumle, "DIZIN", d)
    return d


def _kural(metin):
    v = Varliklar()
    kurallar(normalize(metin.replace("2,5", "2d5").replace("1.85", "1d85")), v, BUGUN)
    return v


@pytest.mark.parametrize("metin, beklenen", [
    ("23 yaş altı", {"age_max": 22}), ("25 yaşından küçük", {"age_max": 24}), ("u21 oyuncular", {"age_max": 20}),
    ("30 yaş üstü", {"age_min": 31}), ("21 25 yaş arası", {"age_min": 21, "age_max": 25}),
    ("5 milyon", {"max_value": 5_000_000}), ("500 bin euro", {"max_value": 500_000}),
    ("2,5 milyon", {"max_value": 2_500_000}), ("beş milyon", {"max_value": 5_000_000}),
    ("1.85 üstü", {"min_height_cm": 185}), ("uzun boylu stoper", {"min_height_cm": 185, "position": "Defender"}),
    ("bonservisi olmayan", {"contract_until_max": date(2027, 6, 30)}),
    ("lige 2 de", {"competitions": ["FRA2"]}), ("balkanlardan", {"regions": ["balkans"]}),
    ("avrupanın 1.liglerinde", {"regions": ["top5"]}), ("sol ayaklı", {"foot": "left"}),
])
def test_kurallar(metin, beklenen):
    filtre = _kural(metin).filters
    assert {k: filtre.get(k) for k in beklenen} == beklenen


def test_donem_ve_konu():
    v = _kural("son 10 maçta 75. dakikadan sonra kaç gol attı, dizilişi ve hocası")
    assert v.last_n == 10 and v.minute_from == 75
    assert {"formation", "coach"} <= set(v.aspects)


def test_ek_soyma_ve_sozluk():
    assert "barselona" in ek_soy("barselonanin")
    assert sozlukte("takima") and sozlukte("oyuncuyu") and sozlukte("atmis")
    # "yamali" → "ya" (bağlaç) değil: ad olarak kalmalı
    assert not sozlukte("yamali")


def test_kulup_baglami_ile_oyuncu(sahte_dizin):
    v = cikar("fenerde oynayan irfancan kaç yaşında", BUGUN)
    assert [c["id"] for c in v.clubs] == [10] and [p["id"] for p in v.players] == [1]
    assert v.masked == "KULUPADI oynayan OYUNCUADI kac yasinda" and "age" in v.aspects


def test_iki_oyuncu_ekli_ve_bitisik(sahte_dizin):
    v = cikar("kerem aktürkoğlunun asensioya göre artıları ve eksileri neler", BUGUN)
    assert [p["id"] for p in v.players] == [4, 5]
    assert v.masked.startswith("OYUNCUADI OYUNCUADI gore")


def test_iki_kulup_ve_fiil_cekimi_oyuncu_sanilmaz(sahte_dizin):
    v = cikar("fener trabzon maçını kim kazanır", BUGUN)
    assert [c["id"] for c in v.clubs] == [10, 70]

    v = cikar("trabzon 75. dakikadan sonra kaç gol atmış", BUGUN)
    assert v.players == [] and v.minute_from == 75      # "atmış" → Hakan Atış değil


def test_belirsiz_ad_sorun_olarak_doner(sahte_dizin):
    v = cikar("irfancan kaç maç oynadı", BUGUN)
    assert v.players == [] and v.problems[0]["reason"] == "ambiguous"
    assert {c["id"] for c in v.problems[0]["candidates"]} == {1, 2}


def test_tek_kelimede_bas_harfi_tutmayan_benzerlik_ad_sayilmaz(sahte_dizin):
    # Dizinde Icardi yok; ek sanılıp soyulan "icard", Picard'a 0,91 benzese de baş harf farklı
    v = cikar("Icardi'nin sakatlıkları ne?", BUGUN)
    assert v.players == [] and v.problems == []
    # Baş harf tutan yazım hatası yine bulunur
    assert [p["id"] for p in cikar("osimenin sakatlıkları ne", BUGUN).players] == [3]


def test_adda_tek_ek_soyulur(sahte_dizin):
    # Dizinde Mertens yok; "mertensin" iki ek soyularak "mert"e (Metehan Mert) inmemeli
    assert cikar("mertensin golleri", BUGUN).players == []
    assert [p["id"] for p in cikar("aktürkoğlunun sakatlıkları", BUGUN).players] == [4]


def test_izleme_listesi_kelimeleri_ad_degil(sahte_dizin):
    v = cikar("yamalı izleme listeme ekle", BUGUN)
    assert [p["id"] for p in v.players] == [6] and v.problems == []


@pytest.mark.parametrize("metin, dizilis, konu, kadro", [
    ("4-2-3-1 dizlişinde stoper ikilisi nasıl olmalı.", "4-2-3-1", None, False),
    ("elimdeki kadro ile nasıl bir diziliş ile çıkmalıyım.", None, None, True),
    ("Beşiktaş takımını dizlişi bu bu dizlişe nasıl bir baskı şeması çizmeliyim.", None, "baski", False),
    ("rakip takıma nasıl bir duran top taktiği ile çıkmalıyız.", None, "duran_top", False),
    ("Which formation should I use with my squad against them?", None, None, True),
    ("3-5-2'de kanat bekler nasıl oynamalı", "3-5-2", None, False),
    ("son dakikalarda nasıl yükleniriz", None, "son_dakikalar", False),
    ("4 2 3 4 diye bir şey", None, None, False),                     # 4+2+3+4 ≠ 10: diziliş değil
])
def test_varlik_taktik_alanlari(metin, dizilis, konu, kadro):
    v = _kural(metin)
    assert (v.formation_text, v.tactic_topic, v.lineup_request) == (dizilis, konu, kadro)


def test_kadro_ifadesi_oyuncu_adi_sanilmaz(sahte_dizin):
    v = cikar("which formation should i use with my squad", BUGUN)
    assert v.players == [] and v.problems == [] and v.lineup_request


def test_karsimiza_ad_sayilmaz():
    # "sence bu takım nasıl bir taktikle karşımıza çıkacak": "karşımıza" Karim ile eşleşmemeli
    assert sozlukte("karsimiza") and sozlukte("karsisinda") and sozlukte("karsi")


# ---------------- yumuşak sözlük kelimeleri ("yüksek", "düşük") ----------------

def test_yuksek_tek_basina_oyuncu_adi_degil(sahte_dizin):
    # "en yüksek reytingli" İsmail Yüksek değil (kabul 2026-11-02)
    assert cikar("Galatasaray en yüksek reytingli oyuncusu kim", BUGUN).players == []
    assert cikar("en düşük değerli stoper", BUGUN).players == []


def test_yuksek_ad_parcasi_olarak_bulunur(sahte_dizin):
    assert [o["name"] for o in cikar("İsmail Yüksek kaç gol attı", BUGUN).players] == ["İsmail Yüksek"]
    assert [o["name"] for o in cikar("ismail yüksekin sakatlıkları", BUGUN).players] == ["İsmail Yüksek"]
