from external_api_config import ExternalApiConfig
from external_api_client import ApiFootballClient


def print_line():
    print("-" * 60)


def test_api_client():
    print("🔍 API-Football client testi başlıyor...\n")

    config = ExternalApiConfig.summary()

    print("Ayarlar:")
    print(f"Provider: {config['provider_name']}")
    print(f"Base URL: {config['base_url']}")
    print(f"API Key: {config['api_key']}")
    print(f"API Key var mı?: {config['has_api_key']}")
    print(f"Varsayılan sezon: {config['default_season']}")
    print(f"Varsayılan lig id: {config['default_league_id']}")
    print_line()

    if not ExternalApiConfig.has_api_key():
        print("⚠️ API key henüz girilmediği için canlı bağlantı testi atlandı.")
        print("✅ Client dosyası doğru şekilde import edildi.")
        print("✅ .env okuma sistemi çalışıyor.")
        print("\nAPI key alınca backend/.env içindeki şu satırı dolduracağız:")
        print("API_FOOTBALL_KEY=GERCEK_KEY_BURAYA")
        return

    client = ApiFootballClient()

    print("1) Status endpoint test ediliyor...")
    status_data = client.status()

    print("✅ Status cevabı geldi.")
    print(f"Errors: {status_data.get('errors')}")
    print(f"Results: {status_data.get('results')}")
    print_line()

    print("2) Lig endpoint test ediliyor...")
    leagues_data = client.leagues(
        country=ExternalApiConfig.DEFAULT_COUNTRY,
        season=ExternalApiConfig.DEFAULT_SEASON
    )

    leagues = leagues_data.get("response", [])

    print(f"✅ Lig cevabı geldi. Bulunan kayıt: {len(leagues)}")

    for item in leagues[:5]:
        league = item.get("league", {})
        country = item.get("country", {})
        seasons = item.get("seasons", [])

        league_name = league.get("name")
        league_id = league.get("id")
        country_name = country.get("name")
        season_year = seasons[0].get("year") if seasons else "?"

        print(f"- {league_name} | id: {league_id} | ülke: {country_name} | sezon: {season_year}")

    print_line()
    print("✅ API-Football client canlı test tamamlandı.")


if __name__ == "__main__":
    test_api_client()