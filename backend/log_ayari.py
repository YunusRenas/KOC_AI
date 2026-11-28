"""API log dosyası: LOG_DIR/api.log, 10 MB'ta döner, 5 yedek tutulur."""

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

ISLEYICI_ADI = "koc_api_log"
_VARSAYILAN = Path(__file__).resolve().parent / "data_lake" / "logs"


def log_dizini():
    """LOG_DIR ortamı; yoksa data_lake/logs (sunucuda /veri/data_lake/logs)."""

    return Path(os.getenv("LOG_DIR", "").strip() or _VARSAYILAN)


def log_kur(dizin=None):
    """Kök log'a dönen dosya işleyicisini bir kez ekler; tekrar çağrılırsa aynısını döndürür."""

    kok = logging.getLogger()
    for h in kok.handlers:
        if getattr(h, "name", None) == ISLEYICI_ADI:
            return h

    dizin = Path(dizin) if dizin else log_dizini()
    dizin.mkdir(parents=True, exist_ok=True)
    h = RotatingFileHandler(dizin / "api.log", maxBytes=10_000_000, backupCount=5, encoding="utf-8")
    h.set_name(ISLEYICI_ADI)
    h.setLevel(logging.INFO)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    kok.addHandler(h)
    if kok.level == logging.NOTSET or kok.level > logging.INFO:
        kok.setLevel(logging.INFO)
    # uvicorn erişim günlüğü köke yayılmaz; dosyaya ayrıca bağlanır
    erisim = logging.getLogger("uvicorn.access")
    if h not in erisim.handlers:
        erisim.addHandler(h)
    return h
