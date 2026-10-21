import time

import pytest

from assistant.cozumle import _Dizin, kulup_bul, normalize, oyuncu_bul


@pytest.fixture
def dizin():
    d = _Dizin()
    oyuncular = [
        (1, "İrfan Can Kahveci", 10, "Fenerbahçe", 2_500_000),
        (2, "İrfan Can Eğribayat", 20, "Göztepe", 1_200_000),
        (3, "Victor Osimhen", 30, "Galatasaray", 65_000_000),
        (4, "Kerem Aktürkoğlu", 10, "Fenerbahçe", 18_000_000),
        (5, "Kerem Arık", 40, "Kayserispor", 300_000),
        (6, "Mohamed Salah", 50, "Trabzonspor", 17_000_000),
        (7, "Anass Salah-Eddine", 60, "PSV", 10_000_000),
        (8, "Hugo Picard", 70, "Lille", 1_000_000),
        (9, "Đorđe Petrović", 80, "Chelsea", 25_000_000),
    ]
    d.oyuncular = [(i, ad, normalize(ad), k, ka, v) for i, ad, k, ka, v in oyuncular]
    d.kulupler = [
        (10, "Fenerbahçe", {"fenerbahce"}, 300_000_000),
        (30, "Galatasaray", {"galatasaray"}, 350_000_000),
        (90, "Partizan Beograd", {"partizan beograd", "fk partizan belgrade"}, 40_000_000),
        (91, "FK Partizani", {"fk partizani"}, 5_000_000),
        (92, "Samsunspor", {"samsunspor"}, 60_000_000),
    ]
    d.tm_kulup = {36: 10, 141: 30}
    d._zaman = time.monotonic()        # yeniden yükleme yapılmasın
    return d


@pytest.mark.parametrize("metin, beklenen", [
    ("İrfan Can", "irfan can"), ("Đorđe", "djordje"), ("Aktürkoğlu", "akturkoglu"), ("  Salah-Eddine ", "salah eddine"),
])
def test_normalize(metin, beklenen):
    assert normalize(metin) == beklenen


def test_yazim_hatasi_ve_bitisik_yazim(dizin):
    assert oyuncu_bul("osimen", dizin=dizin).match.name == "Victor Osimhen"
    assert oyuncu_bul("djordje petrovic", dizin=dizin).match.id == 9


def test_iki_irfan_can_kulup_baglami_olmadan_belirsiz(dizin):
    s = oyuncu_bul("irfancan", dizin=dizin)
    assert s.status == "ambiguous" and {a.id for a in s.candidates} == {1, 2}

    s = oyuncu_bul("irfancan", kulup_id=10, dizin=dizin)
    assert s.status == "ok" and s.match.id == 1


def test_tanınmış_oyuncu_varsayilir_ama_isaretlenir(dizin):
    s = oyuncu_bul("kerem", dizin=dizin)
    assert s.match.id == 4 and s.assumed

    s = oyuncu_bul("kerem akturk", dizin=dizin)
    assert s.match.id == 4 and not s.assumed


def test_soyad_onceligi(dizin):
    assert oyuncu_bul("salah", dizin=dizin).match.name == "Mohamed Salah"


def test_olmayan_oyuncu_yakin_bir_ada_baglanmaz(dizin):
    # Icardi veritabanında yok; "Picard"a bağlanmamalı
    assert oyuncu_bul("icardi", dizin=dizin).status == "not_found"
    assert oyuncu_bul("zz", dizin=dizin).status == "not_found"


def test_kulup_takma_ad_ve_kelime_basi(dizin):
    assert kulup_bul("fener", dizin=dizin).match.id == 10
    assert kulup_bul("GS", dizin=dizin).match.id == 30
    assert kulup_bul("samsun", dizin=dizin).match.id == 92
    # Tam kelime eşleşmesi, kelime başı eşleşmesinden önce gelir
    assert kulup_bul("partizan", dizin=dizin).match.id == 90
    assert kulup_bul("xyz", dizin=dizin).status == "not_found"
