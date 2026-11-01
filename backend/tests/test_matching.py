from datetime import date

import pytest

from ingest.matching import (
    match_clubs,
    match_players,
    match_players_same_birthday,
    match_players_from_lineups,
    match_players_same_club,
    name_score,
    normalize_name,
)


@pytest.mark.parametrize(
    "ham, beklenen",
    [("Đorđe Jovanović", "djordje jovanovic"), ("Arda Güler", "arda guler"),
     ("İlkay Gündoğan", "ilkay gundogan"), ("Martin Ødegaard", "martin odegaard"),
     ("N'Golo Kanté", "n golo kante"), (None, "")],
)
def test_isim_sadelestirme(ham, beklenen):
    assert normalize_name(ham) == beklenen


def test_isim_skoru_sira_ve_aksan_farkini_tolere_eder():
    assert name_score("Đorđe Jovanović", "Djordje Jovanovic") == 100
    assert name_score("Santos Hevertton", "Hevertton Santos") == 100
    assert name_score("Hevertton", "Hevertton Santos") == 100  # token_set: tek ad
    assert name_score("Ivan Petrov", "Georgi Ivanov") < 70


def oyuncu(i, ad, dogum=None, kulup=None):
    return {"id": i, "name": ad, "date_of_birth": dogum, "club": kulup}


def test_dogum_tarihi_ve_isimle_eslestirme():
    fotmob = [
        oyuncu(1, "Hevertton Santos", date(2001, 2, 1)),
        oyuncu(2, "Ivan Petrov", date(1999, 5, 5)),
        oyuncu(3, "Bilinmeyen Kisi", date(2000, 1, 1)),
    ]
    tm = [
        oyuncu(10, "Hevertton", date(2001, 2, 1)),
        oyuncu(20, "Ivan Petrov", date(1999, 5, 5)),
        oyuncu(30, "Ivan Petrov", date(1990, 1, 1)),  # aynı isim, farklı doğum
    ]

    sonuc = match_players(fotmob, tm)

    assert sonuc[1][0] == 10
    assert sonuc[2][0] == 20
    assert 3 not in sonuc


def test_dogum_tarihi_tutup_isim_cok_farkliysa_eslesmez():
    sonuc = match_players(
        [oyuncu(1, "Georgi Ivanov", date(1999, 5, 5))],
        [oyuncu(10, "Pedro Silva", date(1999, 5, 5))],
    )

    assert sonuc == {}


def test_dogumsuz_eslestirme_ayni_kulup_ve_cok_yakin_isim_ister():
    kaynak = [oyuncu(1, "Marko Marković", None, "Levski Sofia"),
              oyuncu(2, "Marko Markovic", None, "CSKA Sofia")]
    hedef = [oyuncu(10, "Marko Markovic", date(1998, 1, 1), "Levski Sofia")]

    sonuc = match_players(kaynak, hedef)

    assert sonuc == {1: (10, 100)}


def test_dogumsuz_tek_ad_tam_isme_eslesmez():
    sonuc = match_players(
        [oyuncu(1, "Marko", None, "Levski Sofia")],
        [oyuncu(10, "Marko Markovic", date(1998, 1, 1), "Levski Sofia")],
    )

    assert sonuc == {}


def test_hedef_oyuncu_iki_kez_kullanilmaz():
    kaynak = [oyuncu(1, "Ali Yilmaz", date(2000, 1, 1)), oyuncu(2, "Ali Yılmaz", date(2000, 1, 1))]
    hedef = [oyuncu(10, "Ali Yilmaz", date(2000, 1, 1))]

    sonuc = match_players(kaynak, hedef)

    assert len(sonuc) == 1


def test_kulup_eslestirme_cogunluk_oyu():
    eslesme = {1: (10, 100), 2: (20, 100), 3: (30, 100), 4: (40, 100)}
    fm_kulup = {1: "A", 2: "A", 3: "A", 4: "A"}
    tm_kulup = {10: 156, 20: 156, 30: 156, 40: 999}  # biri transfer olmuş

    assert match_clubs(eslesme, fm_kulup, tm_kulup) == {"A": 156}
    assert match_clubs(eslesme, fm_kulup, tm_kulup, min_oy=4) == {}


def test_ikinci_tur_ayni_kulupte_dogum_tarihi_kaymasini_tolere_eder():
    kaynak = [
        oyuncu(1, "Veliyan Vidolov", date(2006, 5, 12), 156),    # 1 gün kayma
        oyuncu(2, "Roberto Raychev", date(2005, 5, 7), 156),     # gün/ay karışık
        oyuncu(3, "Petar Marinov", date(2006, 5, 20), 156),      # adaşı başka kulüpte
        oyuncu(4, "Georgi Lazarov", date(2001, 10, 5), 156),     # 4 yıl fark → farklı kişi
    ]
    hedef = [
        oyuncu(10, "Veliyan Vidolov", date(2006, 5, 11), 156),
        oyuncu(20, "Roberto Raychev", date(2005, 12, 7), 156),
        oyuncu(30, "Petar Marinov", date(2006, 5, 20), 999),
        oyuncu(40, "Georgi Lazarov", date(2005, 10, 5), 156),
    ]

    sonuc = match_players_same_club(kaynak, hedef)

    assert sonuc == {1: (10, 100), 2: (20, 100)}


def test_ucuncu_tur_ayni_kulup_ve_ayni_dogum_tarihinde_lakabi_eslestirir():
    kaynak = [
        oyuncu(1, "Michael Fuentes", date(1998, 5, 27), 156),    # çift soyadın diğer yarısı
        oyuncu(2, "Pote", date(1998, 6, 2), 156),                # lakap
        oyuncu(3, "Kauan Godoy", date(2007, 6, 6), 156),         # hedefte karşılığı yok
        oyuncu(4, "Ana Ikiz", date(2001, 3, 3), 156),            # ikizler: tek aday değil
        oyuncu(5, "Bora Ikiz", date(2001, 3, 3), 156),
        oyuncu(6, "Lucas Silva", date(2000, 1, 1), 999),         # doğum aynı, kulüp farklı
        oyuncu(7, "Doğumsuz", None, 156),
    ]
    hedef = [
        oyuncu(10, "Michael Vadulli", date(1998, 5, 27), 156),
        oyuncu(20, "Pedro Gonçalves", date(1998, 6, 2), 156),
        oyuncu(40, "Ana Ikiz", date(2001, 3, 3), 156),
        oyuncu(50, "Bora Ikiz", date(2001, 3, 3), 156),
        oyuncu(60, "Lucas Silva", date(2000, 1, 1), 156),
        oyuncu(70, "Doğumsuz Biri", None, 156),
    ]

    sonuc = match_players_same_birthday(kaynak, hedef)

    assert {k: h for k, (h, _) in sonuc.items()} == {1: 10, 2: 20}


# ---- Kadro sayfası olmayan takımlar: maç kadrolarından (doğum tarihi yok) ----

def test_maç_kadrolarindan_kulup_ve_oyuncu_eslestirme():
    # FotMob takımı "U" ↔ TM kulübü 501, "K" ↔ 502; isimler aksan/sıra farklı yazılmış
    kaynak = [
        oyuncu(1, "Cihan Topaloglu", kulup="U"), oyuncu(2, "Mustafa Eser", kulup="U"),
        oyuncu(3, "Tomislav Glumac", kulup="U"), oyuncu(4, "Ahmet Yilmaz", kulup="U"),
        oyuncu(5, "Lois Diony", kulup="K"), oyuncu(6, "Emre Demir", kulup="K"),
        oyuncu(7, "Burak Kaplan", kulup="K"), oyuncu(8, "Mehmet Kaya", kulup="K"),
    ]
    hedef = [
        oyuncu(10, "Cihan Topaloğlu", kulup=501), oyuncu(20, "Mustafa Eser", kulup=501),
        oyuncu(30, "Tomislav Glumac", kulup=501), oyuncu(40, "Ahmet Yılmaz", kulup=501),
        oyuncu(41, "Ahmet Yılmaz", kulup=502),     # adaşı: lig genelinde tek değil
        oyuncu(50, "Lois Diony", kulup=502), oyuncu(60, "Emre Demir", kulup=502),
        oyuncu(70, "Kaplan Burak", kulup=502), oyuncu(80, "Mehmet Kaya", kulup=999),  # transfer
    ]

    oyuncular, kulupler = match_players_from_lineups(kaynak, hedef)

    assert kulupler == {"U": 501, "K": 502}
    # Adaş Ahmet Yılmaz kulüp eşleşince doğru kişiye gider; başka kulübe geçen Mehmet Kaya eşleşmez
    assert {k: h for k, (h, _) in oyuncular.items()} == {1: 10, 2: 20, 3: 30, 4: 40, 5: 50, 6: 60, 7: 70}


def test_maç_kadrolarinda_bir_tm_kulubu_tek_fotmob_takimina_baglanir():
    # Küme düşen eski takım "X"in 3 oyuncusu 501'e geçmiş; 501'in asıl takımı "U" daha çok oy alır
    kaynak = ([oyuncu(i, f"Eski Oyuncu{i}", kulup="X") for i in (1, 2, 3)]
              + [oyuncu(i, f"Yeni Oyuncu{i}", kulup="U") for i in (4, 5, 6, 7)])
    hedef = ([oyuncu(i * 10, f"Eski Oyuncu{i}", kulup=501) for i in (1, 2, 3)]
             + [oyuncu(i * 10, f"Yeni Oyuncu{i}", kulup=501) for i in (4, 5, 6, 7)])

    oyuncular, kulupler = match_players_from_lineups(kaynak, hedef)

    assert kulupler == {"U": 501}
    assert set(oyuncular) == {4, 5, 6, 7}


def test_maç_kadrolarinda_eksik_ikinci_ad_ayni_kulupte_tek_adayla_eslesir():
    taban_k = [oyuncu(i, f"Taban Oyuncu{i}", kulup="U") for i in (1, 2, 3)]
    taban_h = [oyuncu(i * 10, f"Taban Oyuncu{i}", kulup=501) for i in (1, 2, 3)]
    kaynak = taban_k + [
        oyuncu(4, "Erdem Polat", kulup="U"),       # TM'de ikinci adla
        oyuncu(5, "Douglas", kulup="U"),           # tek ad, kulüpte tek aday
        oyuncu(6, "Mehmet", kulup="U"),            # kulüpte iki aday → belirsiz
    ]
    hedef = taban_h + [
        oyuncu(40, "Erdem Can Polat", kulup=501), oyuncu(50, "Douglas Tanque", kulup=501),
        oyuncu(60, "Mehmet Ali Kaya", kulup=501), oyuncu(61, "Mehmet Demir", kulup=501),
        oyuncu(70, "Erdem Polat", kulup=999),      # adaşı başka kulüpte: aynı kulüp önce
    ]

    oyuncular, _ = match_players_from_lineups(kaynak, hedef)

    assert {k: h for k, (h, _) in oyuncular.items()} == {1: 10, 2: 20, 3: 30, 4: 40, 5: 50}


def test_maç_kadrolarinda_az_oy_kulup_eslestirmez():
    kaynak = [oyuncu(1, "Cihan Topaloglu", kulup="U"), oyuncu(2, "Mustafa Eser", kulup="U")]
    hedef = [oyuncu(10, "Cihan Topaloğlu", kulup=501), oyuncu(20, "Mustafa Eser", kulup=501)]

    assert match_players_from_lineups(kaynak, hedef) == ({}, {})
