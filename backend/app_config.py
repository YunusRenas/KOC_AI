import os
from pathlib import Path


# ============================================================
# KOÇ AI - UYGULAMA AYARLARI
# ============================================================
# Tüm gizli bilgiler (veritabanı şifresi, API anahtarları) .env
# dosyasından okunur. Kodun içine şifre yazılmaz.


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def load_env_file():
    if not ENV_PATH.exists():
        return

    with open(ENV_PATH, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            value = value.strip().strip('"').strip("'")

            # Bilgisayarda tanımlı ortam değişkeni varsa o öncelikli olur.
            os.environ.setdefault(key.strip(), value)


load_env_file()


def _liste(deger):
    return [parca.strip() for parca in deger.split(",") if parca.strip()]


def _bayrak(ad, varsayilan):
    return os.getenv(ad, "1" if varsayilan else "0").strip().lower() in ("1", "true", "evet", "yes")


class AppConfig:
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "5434"))
    DB_NAME = os.getenv("DB_NAME", "koc_ai_db")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

    CORS_ORIGINS = _liste(
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )

    # Eski (v1 / sportmonks) uçlar: yerelde açık, sunucuda bayrakla kapatılır.
    ESKI_ARAYUZ = _bayrak("ESKI_ARAYUZ", True)
    # Sunucu (üretim) kipi: güvenli çerez, API belgeleri kapalı.
    KOC_SUNUCU = _bayrak("KOC_SUNUCU", False)
