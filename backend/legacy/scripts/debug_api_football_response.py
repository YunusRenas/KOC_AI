from external_api_client import ApiFootballClient
from external_api_config import ExternalApiConfig


def print_line():
    print("-" * 80)


def print_response_summary(title, data):
    print_line()
    print(title)
    print_line()

    print("GET:", data.get("get"))
    print("PARAMETERS:", data.get("parameters"))
    print("ERRORS:", data.get("errors"))
    print("RESULTS:", data.get("results"))
    print("PAGING:", data.get("paging"))

    response = data.get("response", [])

    if isinstance(response, list):
        print("RESPONSE COUNT:", len(response))

        for index, item in enumerate(response[:5], start=1):
            print(f"\nÖrnek kayıt {index}:")
            print(item)
    else:
        print("RESPONSE:", response)


def main():
    print("🔍 API-Football debug testi başlıyor...\n")

    config = ExternalApiConfig.summary()

    print("Provider:", config["provider_name"])
    print("Base URL:", config["base_url"])
    print("API Key:", config["api_key"])
    print("API Key var mı?:", config["has_api_key"])
    print("Default country:", config["default_country"])
    print("Default league id:", config["default_league_id"])
    print("Default season:", config["default_season"])

    if not ExternalApiConfig.has_api_key():
        print("\n❌ API key yok. Önce backend/.env içine gerçek key girilmeli.")
        return

    client = ApiFootballClient()

    print_line()
    print("1) STATUS TEST")
    status_data = client.status()
    print_response_summary("STATUS RESPONSE", status_data)

    print_line()
    print("2) ENGLAND LEAGUES TEST - season default")
    leagues_default = client.leagues(
        country=ExternalApiConfig.DEFAULT_COUNTRY,
        season=ExternalApiConfig.DEFAULT_SEASON
    )
    print_response_summary("LEAGUES DEFAULT RESPONSE", leagues_default)

    print_line()
    print("3) ENGLAND LEAGUES TEST - season 2023")
    leagues_2023 = client.leagues(
        country="England",
        season="2023"
    )
    print_response_summary("LEAGUES 2023 RESPONSE", leagues_2023)

    print_line()
    print("4) ENGLAND LEAGUES TEST - season 2024")
    leagues_2024 = client.leagues(
        country="England",
        season="2024"
    )
    print_response_summary("LEAGUES 2024 RESPONSE", leagues_2024)

    print_line()
    print("5) ENGLAND LEAGUES TEST - season 2025")
    leagues_2025 = client.leagues(
        country="England",
        season="2025"
    )
    print_response_summary("LEAGUES 2025 RESPONSE", leagues_2025)

    print_line()
    print("6) PREMIER LEAGUE TEAMS TEST - league 39 season 2023")
    teams_2023 = client.teams(
        league_id="39",
        season="2023"
    )
    print_response_summary("TEAMS 2023 RESPONSE", teams_2023)

    print_line()
    print("7) PREMIER LEAGUE TEAMS TEST - league 39 season 2024")
    teams_2024 = client.teams(
        league_id="39",
        season="2024"
    )
    print_response_summary("TEAMS 2024 RESPONSE", teams_2024)

    print_line()
    print("8) PREMIER LEAGUE TEAMS TEST - league 39 season 2025")
    teams_2025 = client.teams(
        league_id="39",
        season="2025"
    )
    print_response_summary("TEAMS 2025 RESPONSE", teams_2025)

    print_line()
    print("✅ Debug test tamamlandı.")


if __name__ == "__main__":
    main()