from unified_team_fit_service import UnifiedTeamFitService


def print_line():
    print("-" * 120)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_team_fit_service():
    print("🔍 Unified Team Fit Service testi başlıyor...")

    service = UnifiedTeamFitService()

    print_title("1) Takım arama testi")
    team_result = service.search_teams(
        keyword="real",
        limit=10
    )

    print("OK:", team_result["ok"])
    print("Count:", team_result["count"])
    print("Message:", team_result["message"])

    for team in team_result.get("data", [])[:5]:
        print(
            f"{team.get('id')} | "
            f"{team.get('team_name')} | "
            f"Ülke: {team.get('country_name')} | "
            f"Kaynak: {team.get('source_code')}"
        )

    print_title("2) Takım uyumu analizi testi")
    fit_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        limit=10
    )

    print("OK:", fit_result["ok"])
    print("Count:", fit_result["count"])
    print("Message:", fit_result["message"])
    print("Team:", fit_result.get("team_name"))
    print("Need:", fit_result.get("position_need"))

    for player in fit_result.get("data", []):
        print_line()
        print(
            f"{player.get('id')} | "
            f"{player.get('player_name')} | "
            f"Takım: {player.get('current_team_name')} | "
            f"Pozisyon: {player.get('primary_position')} / {player.get('detailed_position')}"
        )
        print(
            f"Team Fit: {player.get('team_fit_score')} | "
            f"Scout v2: {player.get('scout_score_v2')} | "
            f"Grade: {player.get('scout_grade_v2')} | "
            f"Confidence: {player.get('team_fit_confidence')}"
        )
        print("Karar:", player.get("team_fit_decision"))
        print("Özet:", player.get("team_fit_summary"))

        for item in player.get("team_fit_breakdown", []):
            print(
                f"- {item.get('label')}: "
                f"{item.get('score')} / {item.get('max_score')} | "
                f"{item.get('message')}"
            )

    print_line()
    print("✅ Unified Team Fit Service testi tamamlandı.")


if __name__ == "__main__":
    test_unified_team_fit_service()