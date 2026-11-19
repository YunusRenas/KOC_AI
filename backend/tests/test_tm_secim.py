import os
from datetime import date

import pandas as pd

from ingest.leagues import BY_KEY
from ingest.parquet_store import write_snapshot
from ingest.transfermarkt.secim import (
    acik_sakatliklar,
    fotmob_sakat_fotmob_idleri,
    fotmob_to_tm,
    ilk_kontroller,
    kontrolleri_oku,
    secilecekler,
    tm_liste_isaretleri,
)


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


class SahteBaglanti:
    def __init__(self, satirlar):
        self.satirlar = satirlar
        self.sorgu = None
        self.kapandi = False

    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.sorgu = sql

    def fetchall(self):
        return self.satirlar

    def close(self):
        self.kapandi = True


def test_fotmob_isareti_pencere_ve_tur_filtreler(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    monkeypatch.setattr("ingest.transfermarkt.secim.LEAGUES", [BY_KEY["ENG1"]])
    write_snapshot([{"match_id": 1, "date": date(2026, 11, 10)}, {"match_id": 2, "date": date(2026, 10, 1)}],
                   "fotmob", "match_info", "ENG1", gun=date(2026, 11, 12))
    write_snapshot([{"match_id": 1, "player_fotmob_id": 10, "type": "injury"},
                    {"match_id": 1, "player_fotmob_id": 11, "type": "suspension"},
                    {"match_id": 2, "player_fotmob_id": 12, "type": "injury"}],
                   "fotmob", "match_unavailable", "ENG1", gun=date(2026, 11, 12))
    assert fotmob_sakat_fotmob_idleri(date(2026, 11, 19)) == {10}


def test_fotmob_isareti_dosya_yoksa_bos(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    assert fotmob_sakat_fotmob_idleri(date(2026, 11, 19)) == set()


def test_fotmob_to_tm_sorgular_ve_baglantiyi_kapatir():
    baglanti = SahteBaglanti(satirlar=[(500,), (501,)])
    assert fotmob_to_tm({10, 11}, connect=lambda: baglanti) == {500, 501}
    assert baglanti.kapandi and "fotmob_id = ANY" in baglanti.sorgu
    assert fotmob_to_tm(set(), connect=lambda: 1 / 0) == set()


def test_ilk_kontroller_onbellek_tarihinden(tmp_path):
    (tmp_path / "1.html").write_text("x")
    os.utime(tmp_path / "1.html", (1_763_000_000, 1_763_000_000))
    k = ilk_kontroller([1, 2], lambda i: tmp_path / f"{i}.html")
    assert k == {1: pd.Timestamp(1_763_000_000, unit="s", tz="UTC")}


def test_kontrol_kaydi_okunur(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    assert kontrolleri_oku("ENG1") is None
    write_snapshot([{"tm_id": 1, "checked_at": "2026-11-10T03:00:00+00:00"}],
                   "transfermarkt", "injury_checks", "ENG1")
    assert kontrolleri_oku("ENG1") == {1: pd.Timestamp("2026-11-10T03:00:00Z")}


def test_tm_listesi_ile_acik_kayitlar_karsilastirilir():
    onceki = pd.DataFrame({"player_tm_id": [1, 2, 3, 4],
                           "date_until": [None, date(2026, 12, 1), date(2026, 12, 5), date(2025, 1, 1)]})
    liste = {1: None, 2: date(2026, 12, 20), 5: None, 4: None}
    yeni, iyilesen = tm_liste_isaretleri(onceki, liste, date(2026, 11, 19))
    assert yeni == {2, 5, 4}       # 2 tarihi değişti, 5 ve 4 bizde açık kaydı yok (4'ünki kapanmış)
    assert iyilesen == {3}         # açık kaydı var ama listede yok
    assert tm_liste_isaretleri(None, {7: None}, date(2026, 11, 19)) == ({7}, set())


def test_oyuncu_sayfasinda_bitis_bos_listede_tarih_varsa_degisiklik_sayilmaz():
    # TM oyuncu sayfası süren sakatlığın bitişini boş yazar; liste ise tahmini dönüşü verir
    onceki = pd.DataFrame({"player_tm_id": [1], "date_until": [None]})
    yeni, iyilesen = tm_liste_isaretleri(onceki, {1: date(2026, 12, 21)}, date(2026, 11, 19))
    assert yeni == set() and iyilesen == set()


def test_ilk_kontroller_dosyadan_yeni_onbellegi_dosya_tarihine_ceker(tmp_path):
    # Lig dosyası yazıldıktan sonra önbelleğe inen sayfa dosyada yok → kontrol tarihi dosya tarihi olmalı
    for i, zaman in ((1, 1_763_000_000), (2, 1_763_500_000)):
        (tmp_path / f"{i}.html").write_text("x")
        os.utime(tmp_path / f"{i}.html", (zaman, zaman))
    sinir = pd.Timestamp(1_763_200_000, unit="s", tz="UTC")
    k = ilk_kontroller([1, 2], lambda i: tmp_path / f"{i}.html", ust_sinir=sinir)
    assert k == {1: pd.Timestamp(1_763_000_000, unit="s", tz="UTC"), 2: sinir}
