"""Asistan konu seçimi (8.7c): team_analysis / player_stats niyetinde sorunun hangi konuyu sorduğu."""

import pytest

from assistant.cozumle import normalize
from assistant.konu import oyuncu_konusu, takim_konusu


# (soru, beklenen niyet, beklenen konu). Task 7 bunları eğitilmiş modelle de ölçer; şablonlara birebir yazılmaz.
YENI_SORULAR = [
    ("Bursaspor hangi kanattan oynuyor", "team_analysis", "kanat"),
    ("Arsenal önde mi oynuyor", "team_analysis", "blok"),
    ("Trabzonspor'un oyununu kim kuruyor", "team_analysis", "oyun_kurucu"),
    ("Trabzonspor'un zayıf halkası kim", "team_analysis", "zayif_halka"),
    ("which wing does Arsenal attack from", "team_analysis", "kanat"),
    ("who is Bursaspor's playmaker", "team_analysis", "oyun_kurucu"),
    ("Osimhen son 5 maçta nasıl", "player_stats", "form"),   # Icardi veritabanında yok
    ("Elitim 90 dakikada kaç pas atıyor liginde kaçıncı", "player_stats", "yuzdelik"),
    ("Saka sahanın neresinde oynuyor", "player_stats", "saha"),
    ("Saka'nın ısı haritası", "player_stats", "saha"),
    ("Salah's recent form", "player_stats", "form"),
    ("where on the pitch does Saka play", "player_stats", "saha"),
]


@pytest.mark.parametrize("soru, konu", [
    ("rakip hangi kanattan atak yapiyor", "kanat"), ("daha cok sol taraftan mi oynuyorlar", "kanat"),
    ("which flank do they use", "kanat"),
    ("onde mi basiyorlar", "blok"), ("derin blokta mi bekliyorlar", "blok"), ("do they play a high line", "blok"),
    ("oyunu kim kuruyor", "oyun_kurucu"), ("paslari kim dagitiyor", "oyun_kurucu"), ("who is their playmaker", "oyun_kurucu"),
    ("zayif halkasi kim", "zayif_halka"), ("kime yuklenelim", "zayif_halka"), ("what is their weak spot", "zayif_halka"),
    ("son 10 maci nasil", None), ("hocasi kim", None),
])
def test_takim_konusu(soru, konu):
    assert takim_konusu(normalize(soru)) == konu


@pytest.mark.parametrize("soru, konu", [
    ("son 5 macta nasil oynadi", "form"), ("son maclarda formu nasil", "form"), ("how has he played lately", "form"),
    ("90 dakikada kac top kazaniyor", "yuzdelik"), ("liginde kacinci", "yuzdelik"), ("what is his percentile", "yuzdelik"),
    ("sahanin neresinde oynuyor", "saha"), ("isi haritasini goster", "saha"), ("show his heatmap", "saha"),
    ("bu sezon kac gol atti", None), ("kac yasinda", None),
])
def test_oyuncu_konusu(soru, konu):
    assert oyuncu_konusu(normalize(soru)) == konu


def test_yeni_sorularin_konusu():
    for soru, niyet, konu in YENI_SORULAR:
        bul = takim_konusu if niyet == "team_analysis" else oyuncu_konusu
        assert bul(normalize(soru)) == konu, soru


def test_nerede_oynuyor_saha_konusu_degil():
    # "nerede oynuyor" kulübü sorar (player_profile); saha konusu yalnız "sahanın neresinde / bölge / ısı haritası"
    assert oyuncu_konusu(normalize("Saka nerede oynuyor")) is None
    assert oyuncu_konusu(normalize("where does Saka play")) is None


@pytest.mark.db
@pytest.mark.parametrize("soru, niyet, konu", YENI_SORULAR)
def test_yeni_sorular_modelle(soru, niyet, konu):
    """Eğitilmiş niyet modeli + gerçek ad çözümü: doğru niyet ve doğru konu (8.7c kabul ölçütü)."""

    from ml.common import MODEL_DIR

    if not (MODEL_DIR / "intent_model.json").exists():
        pytest.skip("Niyet modeli yok")
    from assistant.asistan import sor

    c = sor(soru)
    assert c.intent == niyet, (soru, c.intent, c.alternatives)
    assert c.params.get("topic") == konu, (soru, c.tool, c.params)


# ---------------- 8.7c inceleme (c): dar kalıplar ----------------

@pytest.mark.parametrize("soru", [
    "en yuksek reytingli oyuncusu kim", "taraftar sayisi kac", "who are their wingers", "hangi formasyonla oynuyor",
])
def test_takim_konusu_yanlis_tetiklenmez(soru):
    assert takim_konusu(normalize(soru)) is None


@pytest.mark.parametrize("soru, konu", [
    ("yuksek baski yapiyor mu", "blok"), ("savunma hatti yuksekte mi", "blok"), ("hangi taraftan atak yapiyor", "kanat"),
    ("which wing do they attack", "kanat"), ("which side do they attack down", "kanat"),
])
def test_takim_konusu_dogru(soru, konu):
    assert takim_konusu(normalize(soru)) == konu


@pytest.mark.parametrize("soru", ["formasi kac para", "formasyonu ne", "his former club", "what formation"])
def test_oyuncu_konusu_forma_degil(soru):
    assert oyuncu_konusu(normalize(soru)) is None


@pytest.mark.parametrize("soru", ["formda mi", "son maclarda formu nasil", "his form lately", "is he in form"])
def test_oyuncu_konusu_form(soru):
    assert oyuncu_konusu(normalize(soru)) == "form"


@pytest.mark.parametrize("soru, konu", [
    ("gecen sezon kaleyi gole kapattigi mac sayisi", "gol_yememe"), ("kac macta gol yemedi", "gol_yememe"),
    ("how many clean sheets", "gol_yememe"), ("son 5 macta kac macta gol yemedi", "gol_yememe"),
    ("zayif noktalari", "yuzdelik"), ("bek takibi nasil", "yuzdelik"), ("savunma katkisi", "yuzdelik"),
])
def test_oyuncu_yeni_konular(soru, konu):
    assert oyuncu_konusu(soru) == konu


@pytest.mark.parametrize("soru", ["son 20 dakikada yedekten girdigi maclarda", "yedekten girince katkisi",
                                  "oyuna sonradan girdigi maclarda", "goals off the bench", "as a substitute"])
def test_yedek_konusu(soru):
    assert oyuncu_konusu(soru) == "yedek"


def test_yedek_kaleci_yedek_konusu_degil():
    assert oyuncu_konusu("yedek kaleci kim") is None


# Koşu verisi (Premier Lig, 2026-11-08): eskiden kapsam dışı öğretilmişti; artık doğru niyete ve araca gitmeli
KOSU_SORULARI = [
    ("Saka son maçta kaç km koştu", "player_stats", "player_match_profile"),
    ("Bukayo Saka'nın en yüksek hızı ne", "player_stats", "player_match_profile"),
    ("Premier Lig'de en çok koşan orta sahalar", "find_players", "find_players"),
    ("en hızlı 10 bek", "find_players", "find_players"),
    ("Arsenal maç başı kaç km koşuyor", "team_analysis", "team_metrics"),
    ("Premier Lig'de en çok koşan takım hangisi", None, "team_running"),
    ("Arsenal'in en çok koşan oyuncusu kim", "team_analysis", "team_leaders"),
    ("Saka ile Ödegaard'ın koşu mesafesini karşılaştır", "compare_players", "compare_players"),
]


@pytest.mark.db
@pytest.mark.parametrize("soru, niyet, arac", KOSU_SORULARI)
def test_kosu_sorulari_modelle(soru, niyet, arac):
    from ml.common import MODEL_DIR

    if not (MODEL_DIR / "intent_model.json").exists():
        pytest.skip("Niyet modeli yok")
    from assistant.asistan import sor

    c = sor(soru)
    assert c.tool == arac, (soru, c.intent, c.tool, c.alternatives)
    if niyet:
        assert c.intent == niyet, (soru, c.intent, c.alternatives)
