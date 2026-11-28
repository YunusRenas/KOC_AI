import logging
from logging.handlers import RotatingFileHandler

import log_ayari


def _temizle():
    kok = logging.getLogger()
    for h in list(kok.handlers):
        if getattr(h, "name", "") == log_ayari.ISLEYICI_ADI:
            kok.removeHandler(h)
            h.close()


def test_donen_dosya_isleyicisi(tmp_path):
    _temizle()
    try:
        h = log_ayari.log_kur(tmp_path)
        assert isinstance(h, RotatingFileHandler)
        assert h.maxBytes == 10_000_000 and h.backupCount == 5
        assert h.baseFilename == str(tmp_path / "api.log")
        logging.getLogger("koc.deneme").error("deneme hatasi")
        h.flush()
        assert "ERROR" in (tmp_path / "api.log").read_text(encoding="utf-8")
    finally:
        _temizle()


def test_iki_kez_cagrilinca_tek_isleyici(tmp_path):
    _temizle()
    try:
        a = log_ayari.log_kur(tmp_path)
        b = log_ayari.log_kur(tmp_path)
        assert a is b
        adli = [h for h in logging.getLogger().handlers if h.name == log_ayari.ISLEYICI_ADI]
        assert len(adli) == 1
    finally:
        _temizle()


def test_log_dizini_ortamdan(tmp_path, monkeypatch):
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "alt"))
    assert log_ayari.log_dizini() == tmp_path / "alt"
