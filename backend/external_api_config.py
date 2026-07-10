import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def load_env_file():
    """
    Basit .env okuyucu.

    Önemli:
    .env içindeki değerler os.environ üzerine yazılır.
    Böylece bilgisayarda eski/yanlış ortam değişkeni varsa .env değeri esas alınır.
    """

    if not ENV_PATH.exists():
        return

    with open(ENV_PATH, "r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            if line.startswith("#"):
                continue

            if "=" not in line:
                continue

            key, value = line.split("=", 1)

            key = key.strip()
            value = value.strip()

            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]

            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1]

            # setdefault değil, direkt atama yapıyoruz.
            # Çünkü .env içindeki değer bizim projemizde ana kaynak olacak.
            os.environ[key] = value


load_env_file()


class ExternalApiConfig:
    PROVIDER_NAME = os.getenv("API_FOOTBALL_PROVIDER_NAME", "API_FOOTBALL")
    BASE_URL = os.getenv("API_FOOTBALL_BASE_URL", "https://v3.football.api-sports.io")
    API_KEY = os.getenv("API_FOOTBALL_KEY", "")

    TIMEOUT_SECONDS = int(os.getenv("API_FOOTBALL_TIMEOUT_SECONDS", "20"))

    DEFAULT_SEASON = os.getenv("API_FOOTBALL_DEFAULT_SEASON", "2025")
    DEFAULT_LEAGUE_ID = os.getenv("API_FOOTBALL_DEFAULT_LEAGUE_ID", "39")
    DEFAULT_COUNTRY = os.getenv("API_FOOTBALL_DEFAULT_COUNTRY", "England")

    @classmethod
    def has_api_key(cls):
        if not cls.API_KEY:
            return False

        if cls.API_KEY == "BURAYA_API_KEY_GELECEK":
            return False

        if "..." in cls.API_KEY:
            return False

        return True

    @classmethod
    def masked_api_key(cls):
        if not cls.API_KEY:
            return "YOK"

        if cls.API_KEY == "BURAYA_API_KEY_GELECEK":
            return "HENÜZ_GİRİLMEDİ"

        if "..." in cls.API_KEY:
            return "MASKELENMIS_KEY_YANLIS"

        if len(cls.API_KEY) <= 8:
            return "***"

        return cls.API_KEY[:4] + "..." + cls.API_KEY[-4:]

    @classmethod
    def headers(cls):
        return {
            "x-apisports-key": cls.API_KEY
        }

    @classmethod
    def summary(cls):
        return {
            "provider_name": cls.PROVIDER_NAME,
            "base_url": cls.BASE_URL,
            "api_key": cls.masked_api_key(),
            "api_key_length": len(cls.API_KEY),
            "has_api_key": cls.has_api_key(),
            "timeout_seconds": cls.TIMEOUT_SECONDS,
            "default_season": cls.DEFAULT_SEASON,
            "default_league_id": cls.DEFAULT_LEAGUE_ID,
            "default_country": cls.DEFAULT_COUNTRY
        }