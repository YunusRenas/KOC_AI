from unified_player_compare_service import UnifiedPlayerCompareService


def print_line():
    print("-" * 80)


def print_title(title):
    print_line()
    print(title)
    print_line()


def print_player(player, label):
    if not player:
        print(label, "bulunamadı.")
        return

    print(
        f"{label}: {player['id']} | "
        f"{player['player_name']} | "
        f"Yaş: {player['age']} | "
        f"Takım: {player['current_team_name']} | "
        f"Pozisyon: {player['primary_position']} / {player['detailed_position']} | "
        f"Uyruk: {player['nationality_country']} | "
        f"Değer: {player['latest_market_value']} {player['latest_market_value_currency']} | "
        f"Maç: {player['total_appearances']} | "
        f"Dakika: {player['total_minutes']} | "
        f"G/A: {player['total_goals']}/{player['total_assists']} | "
        f"G+A/90: {player['goal_contributions_per_90']} | "
        f"Scout skor: {player['scout_score']} | "
        f"Kaynak: {player['source_codes']}"
    )


def test_unified_player_compare():
    print("🔍 Unified Player Compare servisi testi başlıyor...")

    service = UnifiedPlayerCompareService()

    print_title("1) Karşılaştırma adayları / genel")
    candidates = service.search_players_for_compare(limit=15)

    print("OK:", candidates["ok"])
    print("Count:", candidates["count"])
    print("Message:", candidates["message"])

    for player in candidates["data"]:
        print_player(player, "Aday")

    print_title("2) Karşılaştırma adayları / Turkey")
    turkey_candidates = service.search_players_for_compare(keyword="a", limit=15)

    print("OK:", turkey_candidates["ok"])
    print("Count:", turkey_candidates["count"])
    print("Message:", turkey_candidates["message"])

    for player in turkey_candidates["data"][:10]:
        print_player(player, "Arama adayı")

    candidate_pool = candidates["data"]

    if len(candidate_pool) < 2:
        candidate_pool = turkey_candidates["data"]

    if len(candidate_pool) < 2:
        print_title("3) Oyuncu karşılaştırması")
        print("Karşılaştırma için en az 2 oyuncu bulunamadı.")
        return

    player_1_id = candidate_pool[0]["id"]
    player_2_id = candidate_pool[1]["id"]

    print_title(f"3) Oyuncu karşılaştırması / {player_1_id} vs {player_2_id}")
    comparison = service.compare_players(player_1_id, player_2_id)

    print("OK:", comparison["ok"])
    print("Message:", comparison["message"])

    print_player(comparison["player_1"], "Oyuncu 1")
    print_player(comparison["player_2"], "Oyuncu 2")

    print_title("4) Farklar")
    print(comparison["comparison"])

    print_title("5) Notlar")
    for note in comparison["notes"]:
        print("-", note)

    print_line()
    print("✅ Unified Player Compare servisi testi tamamlandı.")


if __name__ == "__main__":
    test_unified_player_compare()