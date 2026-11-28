"""Ev tarafı haftalık görev: başlama saati, zincir denetimi, kilit, yarım zincirde gönderilmeme."""

from datetime import datetime

import pytest

from dagitim import haftalik_gorev, zamanlama


@pytest.mark.parametrize("saat,beklenen", [((2, 30), (8, 0)), ((14, 0), (14, 0)), ((8, 0), (8, 0)), ((23, 59), (23, 59))])
def test_baslama_zamani(saat, beklenen):
    simdi = datetime(2026, 11, 28, *saat)
    assert zamanlama.baslama_zamani(simdi) == datetime(2026, 11, 28, *beklenen)


def _log(yol, tamam):
    yol.write_text("başladı\n" + ("INFO Haftalık zincir tamamlandı (tm)\n" if tamam else ""), encoding="utf-8")
    return yol


def test_zincirler_tamam(tmp_path):
    tm, fm = _log(tmp_path / "tm.log", True), _log(tmp_path / "fm.log", True)
    assert zamanlama.zincirler_tamam({"tm": tm, "fm": fm}) is True
    fm_yarim = _log(tmp_path / "fm2.log", False)
    assert zamanlama.zincirler_tamam({"tm": tm, "fm": fm_yarim}) is False
    assert zamanlama.zincirler_tamam({"tm": tm}) is False
    assert zamanlama.zincirler_tamam({"tm": tm, "fm": tmp_path / "yok.log"}) is False
    assert zamanlama.zincirler_tamam({}) is False


def test_kilit_olu_pid_silinir(tmp_path):
    kilit = tmp_path / "k.kilit"
    kilit.write_text("999999", encoding="utf-8")
    assert haftalik_gorev.kilit_al(kilit, pid_canli=lambda p: False, pid=42) is True
    assert kilit.read_text(encoding="utf-8") == "42"
    # canlı PID'li kilit varsa ikinci kopya alamaz ve kilide dokunmaz
    assert haftalik_gorev.kilit_al(kilit, pid_canli=lambda p: True, pid=43) is False
    assert kilit.read_text(encoding="utf-8") == "42"


class SahteSurec:
    def wait(self):
        return 0


def _calistir(loglar, gonderilen):
    return haftalik_gorev.calistir(
        simdi=lambda: datetime(2026, 11, 28, 14, 0), uyu=lambda s: None, ag_var_mi=lambda: True,
        sarjda_mi=lambda: True, baslat=lambda k: SahteSurec(), yeni_log=lambda k, b: loglar.get(k),
        gonder_main=lambda argv: gonderilen.append(argv) or 0, zaman=lambda: 0.0)


def test_yarim_zincirde_gonderilmez(tmp_path):
    gonderilen = []
    loglar = {"tm": _log(tmp_path / "tm.log", True), "fm": _log(tmp_path / "fm.log", False)}
    assert _calistir(loglar, gonderilen) == 1
    assert gonderilen == []
    # FotMob logu hiç oluşmadıysa da gönderilmez
    assert _calistir({"tm": loglar["tm"]}, gonderilen) == 1
    assert gonderilen == []


def test_tam_zincirde_gonderilir(tmp_path):
    gonderilen = []
    loglar = {"tm": _log(tmp_path / "tm.log", True), "fm": _log(tmp_path / "fm.log", True)}
    assert _calistir(loglar, gonderilen) == 0
    assert gonderilen == [[]]


def test_yeni_log_eski_logu_saymaz(tmp_path):
    eski = tmp_path / "pipeline_haftalik_tm_20200101_0000.log"
    eski.write_text("x", encoding="utf-8")
    assert haftalik_gorev._yeni_log("tm", eski.stat().st_mtime + 100, tmp_path) is None
    assert haftalik_gorev._yeni_log("tm", eski.stat().st_mtime - 1, tmp_path) == eski
