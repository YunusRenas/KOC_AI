from data_provider_config import DataProviderConfig
from providers.sportmonks_provider import SportmonksFootballProvider


def print_line():
    print("-" * 80)


def print_sample_items(title, items, limit=3):
    print_line()
    print(title)
    print_line()

    if not items:
        print("Kayıt yok.")
        return

    for index, item in enumerate(items[:limit], start=1):
        print(f"Örnek {index}:")
        print(item)
        print()


def test_sportmonks_provider():
    print("🔍 Sportmonks provider testi başlıyor...\n")

    config = DataProviderConfig.summary()
    sportmonks_info = config["providers"]["SPORTMONKS"]

    print("Provider: SPORTMONKS")
    print(f"Base URL: {sportmonks_info['base_url']}")
    print(f"Token: {sportmonks_info['token']}")
    print(f"Configured: {sportmonks_info['configured']}")
    print(f"Ana provider: {config['primary_provider']}")
    print(f"Fallback provider: {config['fallback_provider']}")

    print_line()

    provider = SportmonksFootballProvider()

    if not provider.is_configured():
        print("⚠️ Sportmonks token yok.")
        print("✅ Sportmonks provider dosyası import edildi.")
        print("✅ Provider sınıfı oluşturuldu.")
        print("✅ Token girilince canlı bağlantı testi çalışacak.")
        print("\nToken eklemek için backend/.env içinde şu satırı doldur:")
        print("SPORTMONKS_API_TOKEN=GERCEK_TOKEN_BURAYA")
        return

    print("1) Status / küçük lig bağlantı testi")
    status_result = provider.status()

    print("OK:", status_result.ok)
    print("Error:", status_result.error)
    print("Data count:", len(status_result.data))

    if not status_result.ok:
        print("\n❌ Sportmonks bağlantı testi başarısız.")
        print("Raw response:")
        print(status_result.raw_response)
        return

    print_sample_items("Status örnek data", status_result.data)

    print("2) Leagues testi")
    leagues_result = provider.get_leagues()

    print("OK:", leagues_result.ok)
    print("Error:", leagues_result.error)
    print("Data count:", len(leagues_result.data))
    print_sample_items("Leagues örnek data", leagues_result.data)

    print("3) Teams testi")
    teams_result = provider.get_teams()

    print("OK:", teams_result.ok)
    print("Error:", teams_result.error)
    print("Data count:", len(teams_result.data))
    print_sample_items("Teams örnek data", teams_result.data)

    print_line()
    print("✅ Sportmonks provider testi tamamlandı.")


if __name__ == "__main__":
    test_sportmonks_provider()