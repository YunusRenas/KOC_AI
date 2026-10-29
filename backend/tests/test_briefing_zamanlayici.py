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
    (t(25, 6, 5), t(26, 7), False, False),         # pazartesi: haftalık tarama günü
    (t(26, 6, 5), t(27, 5, 59), False, False),     # salı 06:00'dan önce
    (t(26, 6, 5), t(27, 7), False, True),          # salı, son başarılı dün
    (t(27, 6, 5), t(27, 7), False, False),         # bugün zaten yapıldı
    (t(26, 6, 5), t(27, 7), True, False),          # haftalık tarama sürüyor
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
