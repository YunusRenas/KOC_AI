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


@pytest.fixture
def genis_dizin(sahte_dizin):
    """Sıradan kelimelere benzeyen gerçek oyuncu adları (kör sınav, 2026-11-05) ve bir teknik direktör."""

    ekler = [
        (20, "Amine Adli", 1), (21, "Kealey Adamson", 2), (22, "Waniss Taïbi", 3), (23, "Oskar Øhlenschlæger", 4),
        (24, "Jude Bellingham", 5), (25, "Arda Okan Kurtulan", 6), (26, "Umut Bozok", 7), (27, "Eivind Helland", 8),
        (28, "Görkem Sağlam", 9), (29, "Mustafa Sol", 10), (30, "Alan Soñora", 11), (31, "Emre Can", 12),
    ]
    sahte_dizin.oyuncular += [(i, ad, normalize(ad), None, None, v) for i, ad, v in ekler]
    sahte_dizin.hocalar = [("Okan Buruk", "okan buruk")]
    return sahte_dizin


@pytest.mark.parametrize("metin", [
    "Samsunspor adlı takım son maçlarda nasıl", "bu oyuncunun bek takibi nasıl", "ligin geri kalanında ne olur",
    "kaleyi gole kapattığı maç sayısı", "belli bir plan var mı", "bundan sonra ne yapmalı",
    "evinde kaç gol attı", "sağladığı katkı ne", "sol taraftan mı geliyor", "umut vaat eden oyuncular",
])
def test_siradan_kelimeler_oyuncu_sanilmaz(genis_dizin, metin):
    v = cikar(metin, BUGUN)
    assert v.players == [] and v.problems == []


@pytest.mark.parametrize("metin, kimlik", [
    ("Amine Adli'nin golleri", 20), ("Bellingham kaç yaşında", 24), ("Jude Bellinghamın golleri", 24),
    ("Umut Bozok nasıl oynuyor", 26), ("Emre Can kaç maç oynadı", 31), ("osimenin golleri", 3),
    ("Görkem Sağlam kim", 28), ("akturk nasıl", 4),
])
def test_gercek_adlar_bulunmaya_devam_eder(genis_dizin, metin, kimlik):
    assert [p["id"] for p in cikar(metin, BUGUN).players] == [kimlik]


def test_teknik_direktor_oyuncu_sanilmaz(genis_dizin):
    v = cikar("Okan Buruk isimli teknik direktörün oyun sistemi ne", BUGUN)
    assert v.coaches == ["Okan Buruk"] and v.players == []


@pytest.mark.parametrize("metin, ligler", [
    ("ispanaya liginde oyuncular", ["ESP1"]), ("ispanyada oyuncular", ["ESP1"]), ("italyada", ["ITA1"]),
    ("fransız oyuncular", None), ("ispanyol oyuncular", None),
])
def test_lig_adinda_yazim_hatasi(metin, ligler):
    assert _kural(metin).filters.get("competitions") == ligler


@pytest.mark.parametrize("metin", ["umut vaat eden oyuncular", "wonderkidler", "gelecek vaat eden stoper", "genç yetenekler"])
def test_genc_yetenek_yas_filtresi(metin):
    assert _kural(metin).filters["age_max"] == 21


def test_genc_yetenek_acik_yasi_ezmez():
    assert _kural("23 yaş altı wonderkidler").filters["age_max"] == 22


@pytest.mark.parametrize("metin, ad", [("Can Uzun kaç yaşında", "Can Uzun"), ("Ben White nasıl oynuyor", "Ben White"),
                                       ("Lucas Da Cunha golleri", "Lucas Da Cunha")])
def test_sozluk_kelimesi_iceren_tam_ad_bulunur(sahte_dizin, metin, ad):
    sahte_dizin.oyuncular += [(40, "Can Uzun", normalize("Can Uzun"), None, None, 30_000_000),
                              (41, "Ben White", normalize("Ben White"), None, None, 40_000_000),
                              (42, "Lucas Da Cunha", normalize("Lucas Da Cunha"), None, None, 8_000_000)]
    assert [p["name"] for p in cikar(metin, BUGUN).players] == [ad]


def test_sozluk_kelimeleri_tam_ad_degilse_ad_sayilmaz(sahte_dizin):
    sahte_dizin.oyuncular += [(40, "Can Uzun", normalize("Can Uzun"), None, None, 30_000_000)]
    assert cikar("uzun boylu oyuncu kim", BUGUN).players == []


@pytest.mark.parametrize("metin, konu", [
    ("gollerin yüzde kaçı akan oyundan", "goal_types"), ("xg ortalaması", "xg"), ("gol beklentisi ne", "xg"),
    ("ceza sahasında topla buluşma sayısı", "box_touches"), ("rakipler ceza sahası içinde kaç dokunuş yapıyor", "box_touches"),
])
def test_takim_sayi_konulari(metin, konu):
    assert konu in _kural(metin).aspects


def test_ceza_sahasi_dokunus_sorusu_degilse_kutu_konusu_yok():
    assert "box_touches" not in _kural("ceza sahası dışından şut atıyor mu").aspects


@pytest.mark.parametrize("metin", ["gol beklentisi ne", "rakip geride bekliyor"])
def test_bek_mevkii_benzer_kelimelerde_filtre_olmaz(metin):
    assert "position" not in _kural(metin).filters


def test_bek_mevkii_cekimli_bulunur():
    assert _kural("beklerin performansı").filters["position"] == "Defender"


# ---------------- kör sınav 2 düzeltmeleri (2026-11-07) ----------------

@pytest.fixture
def sinav2_dizin(genis_dizin):
    genis_dizin.oyuncular += [(32, "Anton Kade", normalize("Anton Kade"), None, None, 15_000_000)]
    genis_dizin.kulupler += [(72, "West Ham United", {"west ham united"}, 400_000_000),
                             (73, "Paris Saint-Germain", {"paris saint germain"}, 900_000_000)]
    genis_dizin.tm_kulup[583] = 73
    return genis_dizin


def test_ek_soyulunca_uc_harfe_inen_kok_kulup_olmaz(sinav2_dizin):
    v = cikar("ilk hangi iki mevkiye hamle yapmalıyım", BUGUN)
    assert v.clubs == [] and v.players == []


@pytest.mark.parametrize("metin, kimlik", [("west ham nasıl oynuyor", 72), ("west hamle oynarken", 72), ("psgye karşı", 73)])
def test_kulup_adi_ve_kisaltma_eklerle_bulunur(sinav2_dizin, metin, kimlik):
    assert [c["id"] for c in cikar(metin, BUGUN).clubs] == [kimlik]


def test_fiil_eki_soyularak_oyuncu_adi_bulunmaz(sinav2_dizin):
    v = cikar("sol bekin kademe hataları", BUGUN)
    assert v.players == [] and v.problems == []


@pytest.mark.parametrize("metin", ["Anton Kade nasıl oynuyor", "kadenin golleri", "Kade'nin golleri", "kadeye bak"])
def test_isim_ekiyle_oyuncu_bulunur(sinav2_dizin, metin):
    assert [p["id"] for p in cikar(metin, BUGUN).players] == [32]


@pytest.mark.parametrize("metin", ["santrafor profilleri", "santraforlar", "santrafora ihtiyaç var"])
def test_santrafor_yazimi(metin):
    f = _kural(metin).filters
    assert f["position"] == "Attack" and f["sub_positions"] == ["Centre-Forward"]


@pytest.mark.parametrize("metin", ["kanat oyuncuları", "kanatlar", "winger"])
def test_kanat_santrforu_kapsamaz(metin):
    f = _kural(metin).filters
    assert f["position"] == "Attack" and sorted(f["sub_positions"]) == ["Left Winger", "Right Winger"]


def test_sol_kanat_tek_taraf_kalir():
    assert _kural("sol kanat").filters["sub_positions"] == ["Left Winger"]


@pytest.mark.parametrize("metin", ["bek oyuncuları", "kanat bekler", "full back"])
def test_bek_stoperi_kapsamaz(metin):
    f = _kural(metin).filters
    assert f["position"] == "Defender" and sorted(f["sub_positions"]) == ["Left-Back", "Right-Back"]


@pytest.mark.parametrize("metin", [
    "sözleşmesi sezon sonu bitecek", "sözleşmesi bu sezon sonunda bitiyor", "sözleşmesi bitmek üzere",
    "sözleşmesi yazın dolacak", "contract expires", "sözleşmesi biten",
])
def test_sozlesmesi_bitecek_filtresi(metin):
    assert _kural(metin).filters["contract_until_max"] == date(2027, 6, 30)


@pytest.mark.parametrize("metin", ["sözleşmesi 2029'da bitecek", "sözleşmesi ne zaman", "sezon sonu kim bitirecek"])
def test_sozlesme_filtresi_baska_sorularda_olmaz(metin):
    assert "contract_until_max" not in _kural(metin).filters


@pytest.mark.parametrize("metin", [
    "Rakibin kornerlerde ön direkte yaptığı kafa vuruşlarını engellemek için ne yapmalıyız",
    "korner savunması nasıl olmalı", "duran top savunmamızı nasıl kuralım", "rakibin kornerleri için plan",
    "how do we defend corners",
])
def test_duran_top_savunma_sorusu(metin):
    v = _kural(metin)
    assert v.tactic_topic == "duran_top" and v.duran_top_savunma


@pytest.mark.parametrize("metin", ["rakibe karşı korner kazanmak için ne yapalım", "kornerlerde nasıl gol atarız",
                                   "savunma nasıl kurulmalı"])
def test_duran_top_savunma_sorusu_degil(metin):
    assert not _kural(metin).duran_top_savunma


def test_sozlesme_ne_zaman_sorusu_filtre_degil():
    assert "contract_until_max" not in _kural("sözleşmesi ne zaman bitiyor").filters


def test_kalan_ad_ve_filtre_kelimelerini_icermez(sahte_dizin):
    v = cikar("Fenerde oynayan balkan kanat oyuncuları kademe", BUGUN)
    assert "balkan" not in v.kalan and "kanat" not in v.kalan and "fenerde" not in v.kalan
    assert "kademe" in v.kalan


@pytest.mark.parametrize("metin", ["evinde ve deplasmanda xG farkı", "deplasmanda kaç gol attı", "evde nasıl",
                                   "home and away xg"])
def test_ev_deplasman_konusu(metin):
    assert "home_away" in _kural(metin).aspects


@pytest.mark.parametrize("metin", ["evrensel bir soru", "evet nasıl oynuyor"])
def test_ev_deplasman_konusu_degil(metin):
    assert "home_away" not in _kural(metin).aspects


# ---------------- ad çakışması: kulüp adının tamamı soyada yenilmez (kör sınav 3) ----------------

@pytest.fixture
def cakisma_dizin(genis_dizin):
    genis_dizin.oyuncular += [(50, "Gonzalo Nápoli", normalize("Gonzalo Nápoli"), None, None, 300_000),
                              (51, "Bruno Guimarães", normalize("Bruno Guimarães"), None, None, 70_000_000)]
    genis_dizin.oyuncular += [(52, "Antonio Valencia", normalize("Antonio Valencia"), None, None, 100_000)]
    # Napoli takma ad yolundan 1,0 alır; Valencia CF'de "cf" son kelime olduğundan soyad eki yok: ikisi de 1,0
    genis_dizin.kulupler += [(74, "Napoli", {"napoli"}, 500_000_000), (75, "Valencia CF", {"valencia cf"}, 300_000_000)]
    genis_dizin.tm_kulup[6195] = 74
    return genis_dizin


@pytest.mark.parametrize("metin, kimlik", [("Napoli adlı takım son 10 maç faul yüzdeleri", 74), ("Valencia nasıl oynuyor", 75)])
def test_kulup_adinin_tamami_soyada_yenilmez(cakisma_dizin, metin, kimlik):
    v = cikar(metin, BUGUN)
    assert [c["id"] for c in v.clubs] == [kimlik] and v.players == [] and v.problems == []


def test_tam_oyuncu_adi_kulubu_gecer(cakisma_dizin):
    v = cikar("Gonzalo Napoli kaç gol attı", BUGUN)
    assert [p["id"] for p in v.players] == [50] and v.clubs == []


def test_kulup_olmayan_soyad_oyuncu_kalir(cakisma_dizin):
    assert [p["id"] for p in cikar("Guimaraes kaç gol attı", BUGUN).players] == [51]


# ---------------- kör sınav 4 düzeltmeleri ----------------

@pytest.mark.parametrize("metin, lig", [
    ("Hollanda Eredivisie'de kanat oyuncuları", "Eredivisie"), ("Alt liglerde (TFF 2. Lig / 3. Lig) genç stoper", "TFF 2. Lig"),
    ("tff 3. ligde oyuncular", "TFF 3. Lig"), ("Portekiz liginde stoper", "Portekiz ligi"), ("MLS'te oynayan", "MLS"),
    ("suudi liginde forvet", "Suudi Arabistan ligi"),
])
def test_takip_edilmeyen_lig_tanınır(metin, lig):
    assert _kural(metin).takipsiz_lig == lig


@pytest.mark.parametrize("metin", ["Hollandalı stoper", "Portekizli kanat", "TFF 1. Lig'de oyuncular", "Süper Lig stoper",
                                   "Abdullah kaç gol attı"])
def test_takip_edilen_ya_da_uyruk_takipsiz_lig_degil(metin):
    assert _kural(metin).takipsiz_lig is None


@pytest.mark.parametrize("metin", ["genç stoper adayları", "gençler", "young strikers"])
def test_genc_kelimesi_yas_filtresi(metin):
    assert _kural(metin).filters["age_max"] == 23


@pytest.mark.parametrize("metin", ["Gençlerbirliği nasıl oynuyor"])
def test_genclerbirligi_yas_filtresi_degil(metin):
    assert "age_max" not in _kural(metin).filters


def test_acik_yas_genc_kelimesinden_once_gelir():
    assert _kural("21 yaş altı genç stoper").filters["age_max"] == 20


def test_ek_soyulunca_kismi_ad_kabul_edilmez(genis_dizin):
    genis_dizin.oyuncular += [(60, "Abdulsamet Kayman", normalize("Abdulsamet Kayman"), None, None, 100_000)]
    assert cikar("nasıl bir savunma kayması yapmalıyız", BUGUN).players == []
    assert [p["id"] for p in cikar("Kaymanın golleri", BUGUN).players] == [60]
    assert [p["id"] for p in cikar("osimenin golleri", BUGUN).players] == [3]     # yazım hatası + ek yine bulunur


# ---------------- kör sınav 5 düzeltmeleri ----------------

@pytest.mark.parametrize("metin", ["bonservisi elinde olan sol kanat", "bonservisi kendi elinde oyuncular", "kendi bonservisine sahip stoper"])
def test_bonservisi_elinde_sozlesme_filtresi(metin):
    assert _kural(metin).filters["contract_until_max"] == date(2027, 6, 30)


@pytest.mark.parametrize("metin", ["central defenders", "central defender", "centre defenders"])
def test_ingilizce_stoper(metin):
    f = _kural(metin).filters
    assert f["position"] == "Defender" and f["sub_positions"] == ["Centre-Back"]


@pytest.mark.parametrize("metin", ["top 5 liglerinde oyuncular", "top 5 leagues", "top 5 te oynayan", "avrupa top 5"])
def test_top_5_lig_bolgesi(metin):
    assert _kural(metin).filters["regions"] == ["top5"]


@pytest.mark.parametrize("metin", ["rank the top 5 U23 central defenders in Serie A", "bana top 5 stoper listele"])
def test_siralama_ifadesi_top_5_bolge_degil(metin):
    assert "regions" not in _kural(metin).filters
