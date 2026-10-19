from unified_player_report_routes import (
    team_fit_health,
    search_teams_for_team_fit,
    analyze_team_fit,
)


def print_line():
    print("-" * 120)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_team_fit_routes_direct():
    print("🔍 Unified Team Fit Routes direkt test başlıyor...")

    print_title("1) Health endpoint fonksiyon testi")
    health_json = team_fit_health()

    print("OK:", health_json.get("ok"))
    print("Module:", health_json.get("module"))
    print("Message:", health_json.get("message"))

    print_title("2) Takım arama endpoint fonksiyon testi")
    teams_json = search_teams_for_team_fit(
        keyword="real",
        limit=10
    )

    print("OK:", teams_json.get("ok"))
    print("Count:", teams_json.get("count"))
    print("Message:", teams_json.get("message"))

    for team in teams_json.get("data", [])[:5]:
        print(
            f"{team.get('id')} | "
            f"{team.get('team_name')} | "
            f"Ülke: {team.get('country_name')} | "
            f"Kaynak: {team.get('source_code')}"
        )

    print_title("3) Takım uyumu analiz endpoint fonksiyon testi")
    analyze_json = analyze_team_fit(
        team_name="Real Madrid",
        position_need="winger",
        keyword=None,
        max_market_value=50000000,
        preferred_age_max=26,
        limit=10
    )

    print("OK:", analyze_json.get("ok"))
    print("Count:", analyze_json.get("count"))
    print("Message:", analyze_json.get("message"))
    print("Team:", analyze_json.get("team_name"))
    print("Need:", analyze_json.get("position_need"))

    for player in analyze_json.get("data", [])[:10]:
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

    print_line()
    print("✅ Unified Team Fit Routes direkt test tamamlandı.")


if __name__ == "__main__":
    test_team_fit_routes_direct()