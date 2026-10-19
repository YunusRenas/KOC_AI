from unified_global_search_service import UnifiedGlobalSearchService


def print_line():
    print("-" * 80)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_global_search():
    print("🔍 Unified Global Search servisi testi başlıyor...")

    service = UnifiedGlobalSearchService()

    print_title("1) Global summary")
    summary = service.get_global_summary()
    print(summary)

    print_title("2) Oyuncu arama: Arda")
    arda_search = service.search_players("Arda", limit=10)
    print("OK:", arda_search["ok"])
    print("Count:", arda_search["count"])
    print("Message:", arda_search["message"])

    first_player_id = None

    for player in arda_search["data"]:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"team: {player['current_team_name']} | "
            f"value: {player['latest_market_value']} {player['latest_market_value_currency']} | "
            f"sources: {player['source_codes']} | "
            f"quality: {player['data_quality_level']}"
        )

        if first_player_id is None:
            first_player_id = player["id"]

    print_title("3) Oyuncu arama: Messi")
    messi_search = service.search_players("Messi", limit=10)
    print("OK:", messi_search["ok"])
    print("Count:", messi_search["count"])
    print("Message:", messi_search["message"])

    for player in messi_search["data"]:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"team: {player['current_team_name']} | "
            f"value: {player['latest_market_value']} {player['latest_market_value_currency']} | "
            f"sources: {player['source_codes']}"
        )

        if first_player_id is None:
            first_player_id = player["id"]

    if first_player_id:
        print_title(f"4) Oyuncu profili / ID: {first_player_id}")
        profile = service.get_player_profile(first_player_id)
        print("OK:", profile["ok"])
        print("Message:", profile["message"])
        print("Player:", profile["player"])
        print("Current team:", profile["current_team"])
        print("Market values sample:", profile["market_values"][:5])
        print("Transfers sample:", profile["transfers"][:5])
        print("Sources:", profile["sources"])

    print_title("5) En yüksek piyasa değerli oyuncular")
    top_values = service.get_top_market_value_players(limit=15)
    print("OK:", top_values["ok"])
    print("Count:", top_values["count"])
    print("Message:", top_values["message"])

    for player in top_values["data"]:
        print(
            f"- {player['player_name']} | "
            f"{player['current_team_name']} | "
            f"{player['market_value']} {player['currency']} | "
            f"date: {player['market_value_date']} | "
            f"source: {player['source_code']}"
        )

    print_title("6) Source coverage")
    coverage = service.get_source_coverage()
    print("OK:", coverage["ok"])
    print("Message:", coverage["message"])
    print("Sources:", coverage["sources"])
    print("Mapping counts:", coverage["mapping_counts"])
    print("Import logs sample:", coverage["import_logs"][:5])

    print_line()
    print("✅ Unified Global Search servisi testi tamamlandı.")


if __name__ == "__main__":
    test_unified_global_search()