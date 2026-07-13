from unified_query_service import UnifiedQueryService


def print_line():
    print("-" * 80)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_query_service():
    print("🔍 Unified Football Data query servisi testi başlıyor...")

    service = UnifiedQueryService()

    print_title("1) Unified özet")
    summary = service.get_unified_summary()
    print(summary)

    print_title("2) Veri kaynakları")
    data_sources = service.get_data_sources(limit=10)
    print("OK:", data_sources["ok"])
    print("Count:", data_sources["count"])
    print("Message:", data_sources["message"])

    for source in data_sources["data"]:
        print(
            f"- {source['source_code']} | "
            f"{source['source_name']} | "
            f"{source['source_type']} | "
            f"active: {source['is_active']}"
        )

    print_title("3) Lig / organizasyon listesi")
    competitions = service.get_competitions(limit=10)
    print("OK:", competitions["ok"])
    print("Count:", competitions["count"])
    print("Message:", competitions["message"])

    for competition in competitions["data"]:
        print(
            f"- {competition['id']} | "
            f"{competition['competition_name']} | "
            f"country: {competition['country_name']} | "
            f"type: {competition['competition_type']}"
        )

    print_title("4) Takım listesi")
    teams = service.get_teams(limit=10)
    print("OK:", teams["ok"])
    print("Count:", teams["count"])
    print("Message:", teams["message"])

    first_team_id = None

    for team in teams["data"]:
        print(
            f"- {team['id']} | "
            f"{team['team_name']} | "
            f"country: {team['country_name']} | "
            f"founded: {team['founded_year']}"
        )

        if first_team_id is None:
            first_team_id = team["id"]

    print_title("5) Takım arama")
    team_search = service.search_teams("Celtic", limit=10)
    print("OK:", team_search["ok"])
    print("Count:", team_search["count"])
    print("Message:", team_search["message"])

    for team in team_search["data"]:
        print(
            f"- {team['id']} | "
            f"{team['team_name']} | "
            f"country: {team['country_name']}"
        )

    print_title("6) Oyuncu listesi")
    players = service.get_players(limit=10)
    print("OK:", players["ok"])
    print("Count:", players["count"])
    print("Message:", players["message"])

    first_player_id = None

    for player in players["data"]:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"birth: {player['date_of_birth']} | "
            f"pos: {player['primary_position']} / {player['detailed_position']} | "
            f"quality: {player['data_quality_level']}"
        )

        if first_player_id is None:
            first_player_id = player["id"]

    print_title("7) Oyuncu arama")
    player_search = service.search_players("a", limit=10)
    print("OK:", player_search["ok"])
    print("Count:", player_search["count"])
    print("Message:", player_search["message"])

    for player in player_search["data"]:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"birth: {player['date_of_birth']} | "
            f"quality: {player['data_quality_level']}"
        )

    if first_player_id:
        print_title(f"8) Oyuncu detayı / ID: {first_player_id}")
        player_detail = service.get_player_detail(first_player_id)

        print("OK:", player_detail["ok"])
        print("Message:", player_detail["message"])
        print("Player:", player_detail["player"])
        print("Team history:", player_detail["team_history"])
        print("External mappings:", player_detail["external_mappings"])

    if first_team_id:
        print_title(f"9) Takım oyuncuları / Team ID: {first_team_id}")
        team_players = service.get_team_players(first_team_id, only_current=True, limit=30)

        print("OK:", team_players["ok"])
        print("Count:", team_players["count"])
        print("Message:", team_players["message"])

        for item in team_players["data"]:
            print(
                f"- {item['player_name']} | "
                f"no: {item['jersey_number']} | "
                f"current: {item['is_current']} | "
                f"pos: {item['primary_position']}"
            )

    print_title("10) Import logları")
    logs = service.get_import_logs(limit=10)
    print("OK:", logs["ok"])
    print("Count:", logs["count"])
    print("Message:", logs["message"])

    for log in logs["data"]:
        print(
            f"- {log['source_code']} | "
            f"{log['import_type']} | "
            f"{log['status']} | "
            f"found: {log['records_found']} | "
            f"inserted: {log['records_inserted']} | "
            f"updated: {log['records_updated']}"
        )

    print_line()
    print("✅ Unified Football Data query servisi testi tamamlandı.")


if __name__ == "__main__":
    test_unified_query_service()