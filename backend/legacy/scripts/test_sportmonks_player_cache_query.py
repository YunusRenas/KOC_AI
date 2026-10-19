from sportmonks_player_cache_query_service import SportmonksPlayerCacheQueryService


def print_line():
    print("-" * 80)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_sportmonks_player_cache_query():
    print("🔍 Sportmonks oyuncu/kadro query testi başlıyor...")

    service = SportmonksPlayerCacheQueryService()

    print_title("1) Oyuncu/kadro cache özeti")
    summary_result = service.get_player_cache_summary()
    print(summary_result)

    print_title("2) Oyuncu listesi")
    players_result = service.get_players(limit=10)
    print("OK:", players_result["ok"])
    print("Count:", players_result["count"])
    print("Message:", players_result["message"])

    first_player_id = None

    for player in players_result["data"]:
        print(
            f"- {player['external_player_id']} | "
            f"name: {player['player_name']} | "
            f"display: {player['display_name']} | "
            f"position: {player['position_id']}"
        )

        if first_player_id is None:
            first_player_id = player["external_player_id"]

    print_title("3) Oyuncu arama")
    search_result = service.search_players("a", limit=10)
    print("OK:", search_result["ok"])
    print("Count:", search_result["count"])
    print("Message:", search_result["message"])

    for player in search_result["data"]:
        print(
            f"- {player['external_player_id']} | "
            f"name: {player['player_name']} | "
            f"display: {player['display_name']} | "
            f"position: {player['position_id']}"
        )

    print_title("4) Kadro listesi")
    squads_result = service.get_squads(limit=10)
    print("OK:", squads_result["ok"])
    print("Count:", squads_result["count"])
    print("Message:", squads_result["message"])

    first_team_id = None

    for squad in squads_result["data"]:
        print(
            f"- team: {squad['team_name']} ({squad['external_team_id']}) | "
            f"player: {squad['player_name']} ({squad['external_player_id']}) | "
            f"no: {squad['jersey_number']} | "
            f"captain: {squad['captain']}"
        )

        if first_team_id is None:
            first_team_id = squad["external_team_id"]

    if first_team_id:
        print_title(f"5) Takım kadrosu / Team ID: {first_team_id}")
        team_squad_result = service.get_team_squad_by_team_id(first_team_id, limit=20)
        print("OK:", team_squad_result["ok"])
        print("Count:", team_squad_result["count"])
        print("Message:", team_squad_result["message"])

        for squad in team_squad_result["data"]:
            print(
                f"- {squad['player_name']} | "
                f"no: {squad['jersey_number']} | "
                f"captain: {squad['captain']} | "
                f"position: {squad['position_id']}"
            )

    if first_player_id:
        print_title(f"6) Oyuncu detayı / Player ID: {first_player_id}")
        detail_result = service.get_player_detail(first_player_id)
        print("OK:", detail_result["ok"])
        print("Message:", detail_result["message"])
        print("Player:", detail_result["player"])
        print("Squads:", detail_result["squads"])

    print_line()
    print("✅ Sportmonks oyuncu/kadro query testi tamamlandı.")


if __name__ == "__main__":
    test_sportmonks_player_cache_query()