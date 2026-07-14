from unified_player_report_service import UnifiedPlayerReportService


def print_line():
    print("-" * 100)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_player_report():
    print("🔍 Unified Player Report servisi testi başlıyor...")

    service = UnifiedPlayerReportService()

    print_title("1) Rapor için oyuncu arama")
    search_result = service.search_players_for_report(
        keyword="",
        limit=10
    )

    print("OK:", search_result["ok"])
    print("Count:", search_result["count"])
    print("Message:", search_result["message"])

    players = search_result.get("data", [])

    for player in players[:10]:
        print(
            f"- {player['id']} | "
            f"{player['player_name']} | "
            f"Takım: {player['current_team_name']} | "
            f"Pozisyon: {player['primary_position']} / {player['detailed_position']} | "
            f"Scout: {player['scout_score']} | "
            f"G+A: {player['goal_contributions']} | "
            f"G+A/90: {player['goal_contributions_per_90']}"
        )

    if not players:
        print("Rapor üretmek için oyuncu bulunamadı.")
        return

    player_id = players[0]["id"]

    print_title(f"2) Oyuncu scout raporu / Player ID: {player_id}")
    report = service.get_player_report(player_id)

    print("OK:", report["ok"])
    print("Message:", report["message"])

    profile = report.get("profile") or {}
    performance = report.get("performance_summary") or {}
    decision = report.get("decision") or {}

    print_title("3) Profil")
    print("Oyuncu:", profile.get("player_name"))
    print("Takım:", profile.get("current_team_name"))
    print("Pozisyon:", profile.get("primary_position"), "/", profile.get("detailed_position"))
    print("Uyruk:", profile.get("nationality_country"))
    print("Yaş:", profile.get("age"))
    print("Değer:", profile.get("latest_market_value"), profile.get("latest_market_value_currency"))
    print("Scout skor:", profile.get("scout_score"))

    print_title("4) Performans özeti")
    print(performance)

    print_title("5) Güçlü yönler")
    for item in report.get("strengths", []):
        print("-", item)

    print_title("6) Riskler")
    for item in report.get("risks", []):
        print("-", item)

    print_title("7) Karar")
    print(decision)

    print_title("8) Sezon istatistikleri örnek")
    for item in report.get("season_stats", [])[:5]:
        print(
            f"- {item.get('season')} | "
            f"{item.get('team_name')} | "
            f"{item.get('competition_name')} | "
            f"Maç: {item.get('appearances')} | "
            f"Dakika: {item.get('minutes_played')} | "
            f"G/A: {item.get('goals')}/{item.get('assists')} | "
            f"G+A/90: {item.get('goal_contributions_per_90')}"
        )

    print_title("9) Kaynaklar")
    for item in report.get("sources", []):
        print(
            f"- {item.get('source_code')} | "
            f"{item.get('source_name')} | "
            f"External ID: {item.get('external_id')}"
        )

    print_line()
    print("✅ Unified Player Report servisi testi tamamlandı.")


if __name__ == "__main__":
    test_unified_player_report()