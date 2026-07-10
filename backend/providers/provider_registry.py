from data_provider_config import DataProviderConfig


PROVIDER_DEFINITIONS = {
    "SPORTMONKS": {
        "provider_name": "SPORTMONKS",
        "provider_type": "LIVE_API",
        "priority": 1,
        "description": "Ana canlı futbol veri sağlayıcı adayı. Uzun dönemli veri ve haftalık sync için kullanılacak."
    },
    "API_FOOTBALL": {
        "provider_name": "API_FOOTBALL",
        "provider_type": "LIVE_API",
        "priority": 2,
        "description": "Yedek canlı futbol veri sağlayıcı. İlk denemede auth sorunu yaşandı, şimdilik fallback olarak tutulacak."
    },
    "FOOTBALL_DATA_ORG": {
        "provider_name": "FOOTBALL_DATA_ORG",
        "provider_type": "LIVE_API_LIMITED",
        "priority": 3,
        "description": "Fikstür, maç ve takım verileri için yardımcı sağlayıcı adayı."
    },
    "CSV_IMPORT": {
        "provider_name": "CSV_IMPORT",
        "provider_type": "LOCAL_FILE",
        "priority": 4,
        "description": "Canlı API çalışmadığında test ve fallback için CSV import sağlayıcısı."
    }
}


def list_provider_definitions():
    providers = []

    for provider_name, definition in PROVIDER_DEFINITIONS.items():
        providers.append({
            "provider_name": provider_name,
            "provider_type": definition["provider_type"],
            "priority": definition["priority"],
            "base_url": DataProviderConfig.provider_base_url(provider_name),
            "configured": DataProviderConfig.provider_has_secret(provider_name),
            "description": definition["description"]
        })

    return sorted(providers, key=lambda item: item["priority"])


def get_primary_provider_name():
    return DataProviderConfig.PRIMARY_PROVIDER.upper()


def get_fallback_provider_name():
    return DataProviderConfig.FALLBACK_PROVIDER.upper()


def get_provider_definition(provider_name):
    provider_name = str(provider_name or "").upper()
    return PROVIDER_DEFINITIONS.get(provider_name)


def provider_is_known(provider_name):
    provider_name = str(provider_name or "").upper()
    return provider_name in PROVIDER_DEFINITIONS


def provider_is_configured(provider_name):
    provider_name = str(provider_name or "").upper()
    return DataProviderConfig.provider_has_secret(provider_name)


def provider_architecture_summary():
    return {
        "mode": DataProviderConfig.DATA_PROVIDER_MODE,
        "primary_provider": get_primary_provider_name(),
        "fallback_provider": get_fallback_provider_name(),
        "csv_fallback_enabled": DataProviderConfig.CSV_FALLBACK_ENABLED,
        "historical_seasons": DataProviderConfig.historical_seasons(),
        "providers": list_provider_definitions()
    }