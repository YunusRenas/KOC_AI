from unified_player_report_service import UnifiedPlayerReportService
from unified_scout_score_service import UnifiedScoutScoreService


def print_line():
    print("-" * 120)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_scout_score_service():
    print("🔍 Unified Scout Score v2 gelişmiş karar testi başlıyor...")

    report_service = UnifiedPlayerReportService()
    score_service = UnifiedScoutScoreService()

    print_title("1) Scout skoru hesaplanacak oyuncuları getir")
    search_result = report_service.search_players_for_report(
        keyword="",
        limit=20
    )

    print("OK:", search_result["ok"])
    print("Count:", search_result["count"])
    print("Message:", search_result["message"])

    players = search_result.get("data", [])

    if not players:
        print("Oyuncu bulunamadı.")
        return

    print_title("2) Oyuncuları Scout Score v2 ile skorla")
    scored_players = score_service.score_players(players)

    for player in scored_players[:10]:
        print(
            f"{player.get('id')} | "
            f"{player.get('player_name')} | "
            f"Takım: {player.get('current_team_name')} | "
            f"Pozisyon: {player.get('primary_position')} / {player.get('detailed_position')} | "
            f"Kaynak: {player.get('source_codes')} | "
            f"Dakika: {player.get('total_minutes')} | "
            f"G+A: {player.get('goal_contributions')} | "
            f"Eski skor: {player.get('scout_score')} | "
            f"Yeni skor: {player.get('scout_score_v2')} | "
            f"Grade: {player.get('scout_grade_v2')} | "
            f"Level: {player.get('score_level_v2')} | "
            f"Confidence: {player.get('confidence_level_v2')} | "
            f"Grup: {player.get('position_group_v2')}"
        )

    first_player = scored_players[0]

    print_title("3) En yüksek skorlu oyuncu detay")
    print("Oyuncu:", first_player.get("player_name"))
    print("Yeni skor:", first_player.get("scout_score_v2"))
    print("Grade:", first_player.get("scout_grade_v2"))
    print("Level:", first_player.get("score_level_v2"))
    print("Confidence:", first_player.get("confidence_level_v2"))
    print("Karar:", first_player.get("score_decision_v2"))
    print("Özet:", first_player.get("score_summary_v2"))

    print_title("4) Green flags")
    for item in first_player.get("score_green_flags_v2", []):
        print("✅", item)

    print_title("5) Red flags")
    for item in first_player.get("score_red_flags_v2", []):
        print("⚠️", item)

    print_title("6) Skor kırılımı")
    for item in first_player.get("score_breakdown_v2", []):
        print(
            f"- {item.get('label')}: "
            f"{item.get('score')} / {item.get('max_score')} | "
            f"{item.get('message')}"
        )

    print_line()
    print("✅ Unified Scout Score v2 gelişmiş karar testi tamamlandı.")


if __name__ == "__main__":
    test_unified_scout_score_service()