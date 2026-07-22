from unified_team_fit_service import UnifiedTeamFitService


def print_line():
    print("-" * 120)


def print_title(title):
    print_line()
    print(title)
    print_line()


def print_weight_profile(result):
    profile = result.get("weight_profile") or {}

    print("Weight Profile:", profile.get("profile_name"))
    print("Need Group:", profile.get("need_group"))
    print("Description:", profile.get("description"))
    print("Weights:", profile.get("weights"))


def print_fit_result(title, result):
    print_title(title)
    print("OK:", result.get("ok"))
    print("Count:", result.get("count"))
    print("Message:", result.get("message"))
    print("Team:", result.get("team_name"))
    print("Need:", result.get("position_need"))
    print("Position terms:", result.get("position_terms"))
    print_weight_profile(result)

    for player in result.get("data", [])[:5]:
        print_line()
        print(
            f"{player.get('id')} | "
            f"{player.get('player_name')} | "
            f"Takım: {player.get('current_team_name')} | "
            f"Pozisyon: {player.get('primary_position')} / {player.get('detailed_position')}"
        )

        print(
            f"Position Match: {player.get('position_match')} | "
            f"{player.get('position_match_label')}"
        )

        print(
            f"Team Fit: {player.get('team_fit_score')} | "
            f"Scout v2: {player.get('scout_score_v2')} | "
            f"Grade: {player.get('scout_grade_v2')} | "
            f"Confidence: {player.get('team_fit_confidence')}"
        )

        player_profile = player.get("weight_profile") or {}
        print("Player Weight Profile:", player_profile.get("profile_name"))

        print("Karar:", player.get("team_fit_decision"))
        print("Özet:", player.get("team_fit_summary"))

        for item in player.get("team_fit_breakdown", []):
            print(
                f"- {item.get('label')}: "
                f"raw {item.get('score')} / {item.get('max_score')} | "
                f"weight {item.get('weight')} | "
                f"weighted {item.get('weighted_score')} | "
                f"{item.get('message')}"
            )


def test_unified_team_fit_service():
    print("🔍 Unified Team Fit Service pozisyon ağırlık testi başlıyor...")

    service = UnifiedTeamFitService()

    kanat_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        limit=10
    )

    print_fit_result(
        title="1) Kanat ihtiyacı - skor katkısı ağırlıklı",
        result=kanat_result
    )

    stoper_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="stoper",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=28,
        limit=10
    )

    print_fit_result(
        title="2) Stoper ihtiyacı - dakika ve güven ağırlıklı",
        result=stoper_result
    )

    kaleci_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kaleci",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=30,
        limit=10
    )

    print_fit_result(
        title="3) Kaleci ihtiyacı - dakika ve kaynak güveni ağırlıklı",
        result=kaleci_result
    )

    print_line()
    print("✅ Unified Team Fit Service pozisyon ağırlık testi tamamlandı.")


if __name__ == "__main__":
    test_unified_team_fit_service()