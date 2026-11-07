"""Genel ölçüm katmanı (8.8): takım ve oyuncu sayıları, sorudan dönem/saha/ölçüt seçimi."""

from datetime import date, timedelta

import pytest

from assistant.olcum import geriden_kazandi, lig_sirasi, olcum_ozeti, sec_donem


def mac(no, gf, ga, **kw):
    return {"source": "fotmob", "match_id": no, "team_ref": "fm:1", "opponent_ref": f"fm:{100 + no}",
            "date": date(2026, 10, 1) - timedelta(days=7 * no), "season": 2026, "competition_ref": "TUR1",
            "is_home": no % 2 == 0, "goals_for": gf, "goals_against": ga, "xg_for": None, "xg_against": None,
            "shots_for": None, "shots_against": None, "possession": None, **kw}


# ---------------- dönem seçimi ----------------

def test_gecen_sezon_ikinci_en_yeni_sezonun_ligi():
    maclar = [mac(1, 1, 0), mac(2, 1, 0, season=2025, competition_ref="ITA1"),
              mac(3, 1, 0, season=2025, competition_ref="ITA1"), mac(4, 1, 0, season=2025, competition_ref="tm:CL")]
    sezon, lig, secilen = sec_donem(maclar, "previous")
    assert (sezon, lig) == (2025, "ITA1") and [m["match_id"] for m in secilen] == [2, 3]


def test_bu_sezon_en_yeni_sezon():
    sezon, lig, secilen = sec_donem([mac(1, 1, 0), mac(2, 1, 0, season=2025)], "current")
    assert sezon == 2026 and lig == "TUR1" and [m["match_id"] for m in secilen] == [1]


def test_lig_mac_sayisi_azken_de_kupaya_dusmez():
    maclar = [mac(1, 1, 0, competition_ref="tm:CL"), mac(2, 1, 0, competition_ref="tm:CL"), mac(3, 1, 0)]
    assert sec_donem(maclar, "current")[1] == "TUR1"


def test_o_sezon_yalniz_kupa_varsa_lig_verisi_yok():
    maclar = [mac(1, 1, 0), mac(2, 1, 0, season=2025, competition_ref="tm:CL")]
    assert sec_donem(maclar, "previous") == (None, None, [])


def test_gecen_sezon_yoksa_bos():
    assert sec_donem([mac(1, 1, 0)], "previous") == (None, None, [])


# ---------------- geriden gelme ----------------

def test_geriye_dusup_kazandi():
    olaylar = [("fm:101", "goal", 10, 0), ("fm:1", "goal", 50, 0), ("fm:1", "goal", 70, 0)]
    assert geriden_kazandi(mac(1, 2, 1), olaylar) is True


def test_one_gecip_kazanan_geriden_gelmis_sayilmaz():
    olaylar = [("fm:1", "goal", 10, 0), ("fm:101", "goal", 50, 0), ("fm:1", "goal", 70, 0)]
    assert geriden_kazandi(mac(1, 2, 1), olaylar) is False


def test_geriye_dusup_kazanamadi():
    assert geriden_kazandi(mac(1, 1, 1), [("fm:101", "goal", 10, 0), ("fm:1", "goal", 50, 0)]) is False


def test_kendi_kalesine_gol_yazildigi_takimin_lehine():
    # FotMob: own_goal olayının team_ref'i golü kazanan takım (1670/1670 skor tutuyor)
    olaylar = [("fm:101", "own_goal", 10, 0), ("fm:1", "goal", 50, 0), ("fm:1", "own_goal", 70, 0)]
    assert geriden_kazandi(mac(1, 2, 1), olaylar) is True


def test_uzatma_dakikasi_sirayi_belirler():
    # 45+2 rakip golü, 46 bizim: önce geriye düştük
    olaylar = [("fm:1", "goal", 46, 0), ("fm:101", "goal", 45, 2), ("fm:1", "goal", 60, 0)]
    assert geriden_kazandi(mac(1, 2, 1), olaylar) is True


def test_olaylar_skorla_tutmuyorsa_bilinmiyor():
    assert geriden_kazandi(mac(1, 2, 1), [("fm:1", "goal", 10, 0)]) is None


def test_golsuz_maclar_bilinir():
    assert geriden_kazandi(mac(1, 0, 0), []) is False


# ---------------- özet ----------------

def test_galibiyet_beraberlik_maglubiyet_ve_gol():
    o = olcum_ozeti([mac(1, 2, 0), mac(2, 1, 1), mac(3, 0, 3)])
    assert (o["matches"], o["w"], o["d"], o["l"], o["goals_for"], o["goals_against"], o["points"]) == (3, 1, 1, 1, 3, 4, 4)


def test_sut_yalniz_verisi_olan_maclardan():
    o = olcum_ozeti([mac(1, 1, 0, shots_for=10, shots_against=4), mac(2, 1, 0, shots_for=20, shots_against=6), mac(3, 0, 0)])
    assert (o["shots_for_total"], o["shots_for_avg"], o["shots_against_avg"], o["shots_matches"]) == (30, 15.0, 5.0, 2)


def test_sut_verisi_yoksa_none():
    o = olcum_ozeti([mac(1, 1, 0)])
    assert o["shots_for_avg"] is None and o["shots_matches"] == 0 and o["xg_for_avg"] is None and o["possession_avg"] is None


def test_faul_ortalamasi_ve_payi():
    m = [mac(1, 1, 0), mac(2, 1, 0), mac(3, 0, 0)]
    faul = {("fotmob", 1, "fm:1"): 10, ("fotmob", 1, "fm:101"): 20, ("fotmob", 2, "fm:1"): 20, ("fotmob", 2, "fm:102"): 10}
    o = olcum_ozeti(m, faul=faul)
    assert (o["fouls_total"], o["fouls_avg"], o["fouls_against_avg"], o["foul_share"], o["foul_matches"]) == (30, 15.0, 15.0, 50, 2)


def test_kartlar_yalniz_takimin():
    kart = [("fotmob", 1, "fm:1", "yellow"), ("fotmob", 1, "fm:1", "red"), ("fotmob", 1, "fm:1", "second_yellow"),
            ("fotmob", 1, "fm:101", "yellow")]
    o = olcum_ozeti([mac(1, 1, 0)], kart=kart)
    assert (o["yellow_cards"], o["red_cards"]) == (1, 2)


def test_geriden_gelme_sayisi_ve_kapsami():
    gol = {("fotmob", 1): [("fm:101", "goal", 10, 0), ("fm:1", "goal", 50, 0), ("fm:1", "goal", 70, 0)],
           ("fotmob", 2): [("fm:1", "goal", 5, 0)], ("fotmob", 3): [("fm:1", "goal", 5, 0)]}
    o = olcum_ozeti([mac(1, 2, 1), mac(2, 1, 0), mac(3, 2, 0)], gol=gol)   # 3. maçta olaylar skorla tutmuyor
    assert (o["comeback_wins"], o["comeback_matches"]) == (1, 2)


# ---------------- lig sırası ----------------

def test_lig_sirasi_puan_averaj_gol():
    # 1: 3+0=3 puan; 2: 3 puan daha iyi averaj; 3: 1 puan
    satirlar = [("a", 1, 0), ("a", 0, 1), ("b", 3, 0), ("b", 0, 1), ("c", 1, 1), ("c", 0, 2)]
    s = lig_sirasi(satirlar, "a")
    assert (s["rank"], s["teams"], s["points"], s["played"]) == (2, 3, 3, 2)
    assert lig_sirasi(satirlar, "b")["rank"] == 1 and lig_sirasi(satirlar, "yok") is None


# ---------------- sorudan seçim ----------------

@pytest.mark.parametrize("soru, olcut", [
    ("kac galibiyet aldi", "record"), ("kac maglubiyeti var", "record"), ("kac mac kazandi", "record"),
    ("kacinci bitirdi", "rank"), ("puan durumu", "rank"), ("what position did they finish", "rank"),
    ("kac sut cekti", "shots"), ("how many shots", "shots"), ("faul yuzdeleri", "fouls"), ("fouls per game", "fouls"),
    ("kac kart gordu", "cards"), ("kac mac sonradan gelip kazandi", "comebacks"), ("geriden gelip kazandigi", "comebacks"),
    ("comeback wins", "comebacks"), ("topa sahip olma", "possession"),
])
def test_takim_olcutleri(soru, olcut):
    from assistant.konu import takim_olcutleri

    assert olcut in takim_olcutleri(soru)


@pytest.mark.parametrize("soru", ["nasil oynuyor", "kim kazanir", "takimin hocasi kim", "kanat oyunu nasil"])
def test_takim_olcutu_yok(soru):
    from assistant.konu import takim_olcutleri

    assert takim_olcutleri(soru) == []


@pytest.mark.parametrize("soru, donem", [
    ("gecen sezon", "previous"), ("gecen sene", "previous"), ("onceki sezon kacinci", "previous"), ("last season", "previous"),
    ("bu sene ligde", "current"), ("bu sezon", "current"), ("this season", "current"), ("son 5 macta", None),
])
def test_donem_secimi(soru, donem):
    from assistant.konu import donem_secimi

    assert donem_secimi(soru) == donem


@pytest.mark.parametrize("soru, saha", [
    ("kendi evinde son 5 mac", "home"), ("evde nasil", "home"), ("at home", "home"), ("kendi sahasinda", "home"),
    ("deplasmanda kac gol", "away"), ("away from home", "away"), ("evinde ve deplasmanda", "both"), ("home and away", "both"),
    ("nasil oynuyor", None), ("evet", None), ("evrensel", None),
])
def test_saha_secimi(soru, saha):
    from assistant.konu import saha_secimi

    assert saha_secimi(soru) == saha


@pytest.mark.parametrize("soru, konu", [
    ("kac kirmizi kart gordu", "kart"), ("sari kart sayisi", "kart"), ("how many red cards", "kart"),
    ("kac farkli pozisyonda oynadi", "mevki"), ("kac mevkide oynuyor", "mevki"), ("how many positions", "mevki"),
    ("kac milyon euroya transfer oldu", "transfer"), ("transfer bedeli ne", "transfer"), ("transfer gecmisi", "transfer"),
    ("transfer fee", "transfer"), ("kaca alindi", "transfer"),
])
def test_oyuncu_olcum_konusu(soru, konu):
    from assistant.konu import oyuncu_olcum_konusu

    assert oyuncu_olcum_konusu(soru) == konu


@pytest.mark.parametrize("soru", ["nasil oynuyor", "yerine kimi transfer edelim", "hangi mevkide oynuyor", "kac gol atti"])
def test_oyuncu_olcum_konusu_degil(soru):
    from assistant.konu import oyuncu_olcum_konusu

    assert oyuncu_olcum_konusu(soru) is None


@pytest.mark.parametrize("soru", ["kartal gibi oynuyor", "kartallar nasil"])
def test_kartal_kart_degil(soru):
    from assistant.konu import oyuncu_olcum_konusu, takim_olcutleri

    assert "cards" not in takim_olcutleri(soru) and oyuncu_olcum_konusu(soru) is None


@pytest.mark.parametrize("soru", ["sakatlanma riski yuzdesi kac", "sakatliklari nasil", "injury risk", "arka adale riski"])
def test_oyuncu_sakatlik_konusu(soru):
    from assistant.konu import oyuncu_olcum_konusu

    assert oyuncu_olcum_konusu(soru) == "sakatlik"


@pytest.mark.parametrize("soru", ["attigi gollerin kaci takimini skorda one geciren", "one geciren gol sayisi", "esitleyen gol",
                                  "kac galibiyet golu atti", "skor degistiren gol", "go ahead goals", "kilit gollerdi"])
def test_oyuncu_gol_baglami_konusu(soru):
    from assistant.konu import oyuncu_olcum_konusu

    assert oyuncu_olcum_konusu(soru) == "gol_baglam"


@pytest.mark.parametrize("soru", ["mevcut kadroda sol bek", "kadrodaki stoper", "kadromuzdaki kanat", "elimizdeki kadroda", "our squad"])
def test_kadro_ici_soru(soru):
    from assistant.konu import kadro_ici_soru

    assert kadro_ici_soru(soru)


@pytest.mark.parametrize("soru", ["kadroma sol bek bul", "kadromuza transfer", "takim kadrosu"])
def test_transfer_arayan_soru_kadro_ici_degil(soru):
    from assistant.konu import kadro_ici_soru

    assert not kadro_ici_soru(soru)


@pytest.mark.parametrize("soru", ["skoru kilitleyen veya galibiyeti getiren golu", "galibiyeti getiren gol", "maci kazandiran gol",
                                  "kazandiran gol sayisi"])
def test_gol_baglami_baska_ifadeler(soru):
    from assistant.konu import oyuncu_olcum_konusu

    assert oyuncu_olcum_konusu(soru) == "gol_baglam"
