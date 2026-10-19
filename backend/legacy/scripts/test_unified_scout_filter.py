from unified_scout_filter_service import UnifiedScoutFilterService


def print_line():
    print("-" * 80)


def print_title(title):
    print_line()
    print(title)
    print_line()


def print_players(players):
    if not players:
        print("Oyuncu bulunamadı.")
        return

    for player in players:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"Yaş: {player['age']} | "
            f"Pozisyon: {player['primary_position']} / {player['detailed_position']} | "
            f"Takım: {player['current_team_name']} | "
            f"Uyruk: {player['nationality_country']} | "
            f"Değer: {player['latest_market_value']} {player['latest_market_value_currency']} | "
            f"Skor: {player['scout_score']} | "
            f"Kaynak: {player['source_codes']}"
        )


def test_unified_scout_filter():
    print("🔍 Unified Scout Filter servisi testi başlıyor...")

    service = UnifiedScoutFilterService()

    print_title("1) Filtre seçenekleri")
    options = service.get_filter_options()
    print("OK:", options["ok"])
    print("Message:", options["message"])
    print("Pozisyon örnekleri:", options["positions"][:10])
    print("Uyruk örnekleri:", options["nationalities"][:10])
    print("Takım örnekleri:", options["teams"][:10])
    print("Ayak örnekleri:", options["feet"])
    print("Kalite seviyeleri:", options["quality_levels"])

    print_title("2) Genel scout araması / max yaş 23 / max değer 10M")
    young = service.search_scout_players(
        max_age=23,
        max_market_value=10000000,
        min_quality=2,
        limit=15
    )
    print("OK:", young["ok"])
    print("Count:", young["count"])
    print("Message:", young["message"])
    print_players(young["data"])

    print_title("3) Pozisyon filtresi / Midfield")
    midfield = service.search_scout_players(
        position="Midfield",
        max_age=26,
        min_quality=2,
        limit=15
    )
    print("OK:", midfield["ok"])
    print("Count:", midfield["count"])
    print("Message:", midfield["message"])
    print_players(midfield["data"])

    print_title("4) Uyruk filtresi / Turkey")
    turkey = service.search_scout_players(
        nationality="Turkey",
        max_age=28,
        min_quality=2,
        limit=15
    )
    print("OK:", turkey["ok"])
    print("Count:", turkey["count"])
    print("Message:", turkey["message"])
    print_players(turkey["data"])

    print_title("5) Genç yetenek adayları")
    talents = service.get_young_talent_candidates(
        max_age=23,
        max_market_value=10000000,
        min_quality=2,
        limit=15
    )
    print("OK:", talents["ok"])
    print("Count:", talents["count"])
    print("Message:", talents["message"])
    print_players(talents["data"])

    print_title("6) Fırsat oyuncuları")
    opportunities = service.get_value_opportunity_players(
        min_age=18,
        max_age=27,
        max_market_value=5000000,
        min_quality=2,
        limit=15
    )
    print("OK:", opportunities["ok"])
    print("Count:", opportunities["count"])
    print("Message:", opportunities["message"])
    print_players(opportunities["data"])

    print_line()
    print("✅ Unified Scout Filter servisi testi tamamlandı.")


if __name__ == "__main__":
    test_unified_scout_filter()