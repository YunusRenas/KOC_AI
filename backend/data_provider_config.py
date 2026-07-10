import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def load_env_file():
    """
    Basit .env okuyucu.

    .env içindeki değerler proje içinde ana kaynak kabul edilir.
    Bu yüzden os.environ üzerine yazılır.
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

            os.environ[key] = value


load_env_file()


def str_to_bool(value):
    return str(value).lower() in ["1", "true", "yes", "evet", "on"]


class DataProviderConfig:
    """
    Provider bağımsız futbol veri ayarları.

    Bu dosya API-Football'a, Sportmonks'a veya CSV'ye özel değildir.
    Tüm veri sağlayıcıların ortak ayar merkezidir.
    """

    DATA_PROVIDER_MODE = os.getenv("DATA_PROVIDER_MODE", "LIVE_API_WITH_CACHE")

    PRIMARY_PROVIDER = os.getenv("PRIMARY_FOOTBALL_PROVIDER", "SPORTMONKS")
    FALLBACK_PROVIDER = os.getenv("FALLBACK_FOOTBALL_PROVIDER", "API_FOOTBALL")
    CSV_FALLBACK_ENABLED = str_to_bool(os.getenv("CSV_FALLBACK_ENABLED", "true"))

    DEFAULT_SEASON_START = int(os.getenv("DEFAULT_DATA_SEASON_START", "2015"))
    DEFAULT_SEASON_END = int(os.getenv("DEFAULT_DATA_SEASON_END", "2025"))
    DEFAULT_CURRENT_SEASON = os.getenv("DEFAULT_CURRENT_SEASON", "2025")

    DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY", "England")
    DEFAULT_LEAGUE_ID = os.getenv("DEFAULT_LEAGUE_ID", "39")

    SPORTMONKS_BASE_URL = os.getenv(
        "SPORTMONKS_BASE_URL",
        "https://api.sportmonks.com/v3/football"
    )
    SPORTMONKS_API_TOKEN = os.getenv("SPORTMONKS_API_TOKEN", "")

    API_FOOTBALL_BASE_URL = os.getenv(
        "API_FOOTBALL_BASE_URL",
        "https://v3.football.api-sports.io"
    )
    API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "")

    FOOTBALL_DATA_ORG_BASE_URL = os.getenv(
        "FOOTBALL_DATA_ORG_BASE_URL",
        "https://api.football-data.org/v4"
    )
    FOOTBALL_DATA_ORG_TOKEN = os.getenv("FOOTBALL_DATA_ORG_TOKEN", "")

    @classmethod
    def mask_secret(cls, value):
        if not value:
            return "YOK"

        if "..." in value:
            return "MASKELENMIS_DEGER_YANLIS"

        if len(value) <= 8:
            return "***"

        return value[:4] + "..." + value[-4:]

    @classmethod
    def provider_has_secret(cls, provider_name):
        provider_name = str(provider_name or "").upper()

        if provider_name == "SPORTMONKS":
            return bool(cls.SPORTMONKS_API_TOKEN and "..." not in cls.SPORTMONKS_API_TOKEN)

        if provider_name == "API_FOOTBALL":
            return bool(cls.API_FOOTBALL_KEY and "..." not in cls.API_FOOTBALL_KEY)

        if provider_name == "FOOTBALL_DATA_ORG":
            return bool(cls.FOOTBALL_DATA_ORG_TOKEN and "..." not in cls.FOOTBALL_DATA_ORG_TOKEN)

        if provider_name == "CSV_IMPORT":
            return True

        return False

    @classmethod
    def provider_base_url(cls, provider_name):
        provider_name = str(provider_name or "").upper()

        if provider_name == "SPORTMONKS":
            return cls.SPORTMONKS_BASE_URL

        if provider_name == "API_FOOTBALL":
            return cls.API_FOOTBALL_BASE_URL

        if provider_name == "FOOTBALL_DATA_ORG":
            return cls.FOOTBALL_DATA_ORG_BASE_URL

        if provider_name == "CSV_IMPORT":
            return "LOCAL_CSV_FILES"

        return None

    @classmethod
    def historical_seasons(cls):
        """
        Örnek çıktı:
        2015, 2016, ..., 2025
        """

        seasons = []

        for year in range(cls.DEFAULT_SEASON_START, cls.DEFAULT_SEASON_END + 1):
            seasons.append(str(year))

        return seasons

    @classmethod
    def summary(cls):
        return {
            "data_provider_mode": cls.DATA_PROVIDER_MODE,
            "primary_provider": cls.PRIMARY_PROVIDER,
            "fallback_provider": cls.FALLBACK_PROVIDER,
            "csv_fallback_enabled": cls.CSV_FALLBACK_ENABLED,
            "default_country": cls.DEFAULT_COUNTRY,
            "default_league_id": cls.DEFAULT_LEAGUE_ID,
            "default_current_season": cls.DEFAULT_CURRENT_SEASON,
            "historical_seasons": cls.historical_seasons(),
            "providers": {
                "SPORTMONKS": {
                    "base_url": cls.SPORTMONKS_BASE_URL,
                    "token": cls.mask_secret(cls.SPORTMONKS_API_TOKEN),
                    "configured": cls.provider_has_secret("SPORTMONKS")
                },
                "API_FOOTBALL": {
                    "base_url": cls.API_FOOTBALL_BASE_URL,
                    "token": cls.mask_secret(cls.API_FOOTBALL_KEY),
                    "configured": cls.provider_has_secret("API_FOOTBALL")
                },
                "FOOTBALL_DATA_ORG": {
                    "base_url": cls.FOOTBALL_DATA_ORG_BASE_URL,
                    "token": cls.mask_secret(cls.FOOTBALL_DATA_ORG_TOKEN),
                    "configured": cls.provider_has_secret("FOOTBALL_DATA_ORG")
                },
                "CSV_IMPORT": {
                    "base_url": "LOCAL_CSV_FILES",
                    "token": "GEREKMEZ",
                    "configured": True
                }
            }
        }