from external_api_config import ExternalApiConfig


def test_external_api_config():
    print("🔍 Harici API ayarları kontrol ediliyor...\n")

    config = ExternalApiConfig.summary()

    print(f"Provider: {config['provider_name']}")
    print(f"Base URL: {config['base_url']}")
    print(f"API Key: {config['api_key']}")
    print(f"API Key var mı?: {config['has_api_key']}")
    print(f"Timeout: {config['timeout_seconds']} saniye")
    print(f"Varsayılan sezon: {config['default_season']}")
    print(f"Varsayılan lig id: {config['default_league_id']}")
    print(f"Varsayılan ülke: {config['default_country']}")

    print("\n✅ API ayar sistemi çalışıyor.")

    if not config["has_api_key"]:
        print("⚠️ API key henüz girilmemiş. Bu normal.")
        print("⚠️ Bir sonraki adımda gerçek API key girince canlı bağlantı testi yapacağız.")


if __name__ == "__main__":
    test_external_api_config()