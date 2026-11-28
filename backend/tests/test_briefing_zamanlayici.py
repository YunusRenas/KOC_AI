import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from briefing import zamanlayici
from briefing.zamanlayici import calistirilmali_mi


IST = ZoneInfo("Europe/Istanbul")


def t(gun, saat, dakika=0):
    return datetime(2026, 10, gun, saat, dakika, tzinfo=IST)


@pytest.mark.parametrize("son, simdi, haftalik, beklenen", [
    (t(25, 6, 35), t(26, 7), False, True),         # pazartesi de çalışır
    (t(26, 6, 35), t(27, 6, 29), False, False),    # 06:30'dan önce
    (t(26, 6, 35), t(27, 6, 30), False, True),     # son başarılı dün
    (t(27, 6, 35), t(27, 7), False, False),        # bugün zaten yapıldı
    (t(27, 6, 5), t(27, 7, 30), False, True),      # 06:30'dan önceki başarılı bugünü saymaz
    (t(26, 6, 35), t(27, 7), True, False),          # haftalık tarama sürüyor
    (None, t(27, 7), False, True),                 # hiç çalışmamış
])
def test_calistirilmali_mi(son, simdi, haftalik, beklenen):
    assert calistirilmali_mi(son, simdi, haftalik) is beklenen


def test_is_hatasi_yutulur(caplog):
    def patla():
        raise RuntimeError("veritabanı yok")

    with caplog.at_level(logging.ERROR, logger=zamanlayici.__name__):
        zamanlayici.guvenli(patla)()

    assert "veritabanı yok" in caplog.text


def test_ortam_degiskeniyle_kapali(monkeypatch):
    monkeypatch.setenv("KOC_BRIFING_ZAMANLAYICI", "0")
    assert zamanlayici.baslat() is None


def test_saatlik_yeniden_deneme_ogle_kadar(monkeypatch):
    monkeypatch.delenv("KOC_BRIFING_ZAMANLAYICI", raising=False)
    monkeypatch.setattr(zamanlayici, "gerekirse_guncelle", lambda: None)
    z = zamanlayici.baslat()
    try:
        tetik = z.get_job("brifing_sabah").trigger
        an = t(27, 0)
        saatler = []
        for _ in range(8):
            an = tetik.get_next_fire_time(None, an)
            saatler.append((an.day, an.hour, an.minute))
            an = an.replace(second=1)
    finally:
        zamanlayici.durdur(z)
    assert saatler == [(27, h, 30) for h in range(6, 13)] + [(28, 6, 30)]


def test_sunucuda_haftalik_suruyor_hep_false(monkeypatch):
    from app_config import AppConfig

    monkeypatch.setattr(AppConfig, "KOC_SUNUCU", True)

    class Imlec:
        def execute(self, *a, **k):
            raise AssertionError("sunucuda sorgu atılmamalı")

    assert zamanlayici._haftalik_suruyor(Imlec()) is False
