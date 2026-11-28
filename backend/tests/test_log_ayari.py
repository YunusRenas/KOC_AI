import logging
from logging.handlers import RotatingFileHandler

import log_ayari


def _temizle():
    for gunluk in (logging.getLogger(), *map(logging.getLogger, log_ayari.UVICORN_GUNLUKLERI)):
        for h in list(gunluk.handlers):
            if getattr(h, "name", "") == log_ayari.ISLEYICI_ADI:
                gunluk.removeHandler(h)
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


def test_uvicorn_hata_izi_dosyaya_yazilir_ve_sayilir(tmp_path, monkeypatch):
    """uvicorn LOGGING_CONFIG'teki gibi "uvicorn" köke yayılmıyorken ASGI hata izi api.log'a düşer."""

    import sistem

    monkeypatch.setattr(logging.getLogger("uvicorn"), "propagate", False)
    monkeypatch.setattr(logging.getLogger("uvicorn.access"), "propagate", False)
    _temizle()
    try:
        h = log_ayari.log_kur(tmp_path)
        try:
            raise RuntimeError("patladi")
        except RuntimeError as hata:
            logging.getLogger("uvicorn.error").error("Exception in ASGI application", exc_info=hata)
        logging.getLogger("uvicorn.access").info("GET /api 200")
        h.flush()
        metin = (tmp_path / "api.log").read_text(encoding="utf-8")
        assert metin.count("Exception in ASGI application") == 1
        assert "RuntimeError: patladi" in metin and "GET /api 200" in metin
        sayi, son = sistem.hatalar(tmp_path)
        assert sayi == 1 and "Exception in ASGI application" in son[0]
    finally:
        _temizle()


def test_uvicorn_koke_yayiliyorsa_satir_bir_kez_yazilir(tmp_path, monkeypatch):
    monkeypatch.setattr(logging.getLogger("uvicorn"), "propagate", True)
    monkeypatch.setattr(logging.getLogger("uvicorn.access"), "propagate", True)
    _temizle()
    try:
        h = log_ayari.log_kur(tmp_path)
        logging.getLogger("uvicorn.error").error("tek satir")
        h.flush()
        assert (tmp_path / "api.log").read_text(encoding="utf-8").count("tek satir") == 1
    finally:
        _temizle()
