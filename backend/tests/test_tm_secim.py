from datetime import date

import pandas as pd

from ingest.transfermarkt.secim import acik_sakatliklar, secilecekler


def t(gun):
    return pd.Timestamp("2026-11-19", tz="UTC") - pd.Timedelta(days=gun)


def test_isaretler_oncelik_sirasiyla_neden_verir():
    kadro = [1, 2, 3, 4]
    kontrol = {i: t(1) for i in kadro}
    s = secilecekler(kadro, {"fotmob": {1, 2}, "tm_listesi": {2, 3}, "acik": set()}, kontrol, kota_bolen=100)
    assert s == {1: "fotmob", 2: "fotmob", 3: "tm_listesi", 4: "sirali"}   # kota ceil(4/100) = 1


def test_kadroda_olmayan_isaret_yok_sayilir():
    s = secilecekler([1], {"fotmob": {99}}, {1: t(1)}, kota_bolen=100)
    assert 99 not in s


def test_hic_kontrol_edilmeyen_yeni_sayilir():
    s = secilecekler([1, 2], {}, {1: t(1)}, kota_bolen=100)
    assert s[2] == "yeni"


def test_kota_en_eskiden_baslar_ve_esitlikte_kimlige_bakar():
    kadro = list(range(1, 25))                                   # 24 oyuncu → kota 2
    kontrol = {i: t(1) for i in kadro} | {7: t(140), 5: t(90), 3: t(90)}
    s = secilecekler(kadro, {}, kontrol)
    assert s == {7: "sirali", 3: "sirali"}                       # atlanan hafta: 140 gün önce olan ilk


def test_isaretle_secilen_kotadan_yemez():
    kadro = list(range(1, 25))
    kontrol = {i: t(i) for i in kadro}
    s = secilecekler(kadro, {"acik": {24}}, kontrol)
    assert s == {24: "acik", 23: "sirali", 22: "sirali"}


def test_ilk_kez_taranan_ligde_herkes_yeni():
    assert set(secilecekler([1, 2, 3], {}, {}).values()) == {"yeni"}


def test_bos_kadro_bos_secim():
    assert secilecekler([], {"fotmob": {1}}, {}) == {}


def test_acik_sakatlik_bos_veya_ileri_bitis():
    df = pd.DataFrame({"player_tm_id": [1, 2, 3, 4],
                       "date_until": [None, date(2026, 12, 1), date(2026, 11, 1), float("nan")]})
    assert acik_sakatliklar(df, date(2026, 11, 19)) == {1, 2, 4}
    assert acik_sakatliklar(None, date(2026, 11, 19)) == set()
    assert acik_sakatliklar(pd.DataFrame(), date(2026, 11, 19)) == set()
