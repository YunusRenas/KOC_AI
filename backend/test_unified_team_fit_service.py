from unified_team_fit_service import UnifiedTeamFitService


def print_line():
    print("-" * 120)


def print_title(title):
    print_line()
    print(title)
    print_line()


def print_weight_profile(result):
    profile = result.get("weight_profile") or {}

    print("Weight Profile Mode:", result.get("weight_profile_mode"))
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

    for player in result.get("data", [])[:3]:
        print_line()
        print(
            f"{player.get('id')} | "
            f"{player.get('player_name')} | "
            f"Pozisyon: {player.get('primary_position')} / {player.get('detailed_position')}"
        )

        print(
            f"Team Fit: {player.get('team_fit_score')} | "
            f"Scout v2: {player.get('scout_score_v2')} | "
            f"Grade: {player.get('scout_grade_v2')}"
        )

        player_profile = player.get("weight_profile") or {}
        print("Player Weight Profile:", player_profile.get("profile_name"))

        for item in player.get("team_fit_breakdown", []):
            print(
                f"- {item.get('label')}: "
                f"raw {item.get('score')} / {item.get('max_score')} | "
                f"weight {item.get('weight')} | "
                f"weighted {item.get('weighted_score')}"
            )


def test_unified_team_fit_service():
    print("🔍 Unified Team Fit Service seçilebilir ağırlık profili testi başlıyor...")

    service = UnifiedTeamFitService()

    profiles = service.get_available_weight_profiles()

    print_title("0) Kullanılabilir ağırlık profilleri")
    print("OK:", profiles.get("ok"))

    for item in profiles.get("data", []):
        print(f"{item.get('mode')} | {item.get('label')} | {item.get('description')}")

    auto_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="auto",
        limit=10
    )

    print_fit_result(
        title="1) Otomatik profil - kanat",
        result=auto_result
    )

    attacking_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="attacking",
        limit=10
    )

    print_fit_result(
        title="2) Hücum odaklı profil",
        result=attacking_result
    )

    low_cost_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="low_cost",
        limit=10
    )

    print_fit_result(
        title="3) Düşük maliyet odaklı profil",
        result=low_cost_result
    )

    data_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="data_confidence",
        limit=10
    )

    print_fit_result(
        title="4) Veri güveni odaklı profil",
        result=data_result
    )

    youth_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="youth",
        limit=10
    )

    print_fit_result(
        title="5) Genç potansiyel profili",
        result=youth_result
    )

    safe_result = service.analyze_team_fit(
        team_name="Real Madrid",
        position_need="kanat",
        keyword="",
        max_market_value=50_000_000,
        preferred_age_max=26,
        weight_profile_mode="safe",
        limit=10
    )

    print_fit_result(
        title="6) Güvenli tercih profili",
        result=safe_result
    )

    print_line()
    print("✅ Unified Team Fit Service seçilebilir ağırlık profili testi tamamlandı.")


if __name__ == "__main__":
    test_unified_team_fit_service()