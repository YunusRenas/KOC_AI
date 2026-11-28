"""Gönderim ayarları (.env): sunucu adresi, dizini, ssh anahtarı, pg_dump yolu."""

import os
import sys
from pathlib import Path

import app_config  # noqa: F401  (.env değerlerini yükler)


WINDOWS_PG_DUMP = r"C:\Program Files\PostgreSQL\17\bin\pg_dump.exe"


def pg_dump_yolu():
    varsayilan = WINDOWS_PG_DUMP if sys.platform == "win32" else "pg_dump"
    return os.getenv("PG_DUMP", "").strip() or varsayilan


def oku():
    """Sunucu ayarlarını döndürür; SUNUCU_SSH yoksa ValueError."""

    ssh = os.getenv("SUNUCU_SSH", "").strip()
    if not ssh:
        raise ValueError("SUNUCU_SSH tanımlı değil")

    anahtar = os.getenv("SUNUCU_SSH_ANAHTAR", "").strip() or "~/.ssh/kocai_ed25519"
    return {
        "ssh": ssh,
        "dizin": (os.getenv("SUNUCU_DIZIN", "").strip() or "/srv/kocai").rstrip("/"),
        "anahtar": str(Path(anahtar).expanduser()),
    }
