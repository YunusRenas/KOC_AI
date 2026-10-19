from sportmonks_cache_query_service import SportmonksCacheQueryService


def print_line():
    print("-" * 80)


def print_result_title(title):
    print_line()
    print(title)
    print_line()


def test_sportmonks_cache_query():
    print("🔍 Sportmonks cache query testi başlıyor...")

    service = SportmonksCacheQueryService()

    print_result_title("1) Cache özeti")
    summary_result = service.get_cache_summary()
    print(summary_result)

    print_result_title("2) Lig listesi")
    leagues_result = service.get_leagues(limit=10)
    print("OK:", leagues_result["ok"])
    print("Count:", leagues_result["count"])
    print("Message:", leagues_result["message"])

    for league in leagues_result["data"]:
        print(
            f"- {league['external_league_id']} | "
            f"{league['league_name']} | "
            f"{league['country_name']}"
        )

    print_result_title("3) Takım listesi")
    teams_result = service.get_teams(limit=10)
    print("OK:", teams_result["ok"])
    print("Count:", teams_result["count"])
    print("Message:", teams_result["message"])

    for team in teams_result["data"]:
        print(
            f"- {team['external_team_id']} | "
            f"{team['team_name']} | "
            f"{team['short_code']} | "
            f"{team['country_name']}"
        )

    print_result_title("4) Takım arama testi")
    search_result = service.search_teams("Celtic", limit=10)
    print("OK:", search_result["ok"])
    print("Count:", search_result["count"])
    print("Message:", search_result["message"])

    for team in search_result["data"]:
        print(
            f"- {team['external_team_id']} | "
            f"{team['team_name']} | "
            f"{team['short_code']} | "
            f"{team['country_name']}"
        )

    print_result_title("5) Sync logları")
    logs_result = service.get_sync_logs(limit=10)
    print("OK:", logs_result["ok"])
    print("Count:", logs_result["count"])
    print("Message:", logs_result["message"])

    for log in logs_result["data"]:
        print(
            f"- {log['sync_type']} | "
            f"{log['status']} | "
            f"found: {log['records_found']} | "
            f"saved: {log['records_inserted_or_updated']}"
        )

    print_line()
    print("✅ Sportmonks cache query testi tamamlandı.")


if __name__ == "__main__":
    test_sportmonks_cache_query()