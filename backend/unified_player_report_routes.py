from fastapi import APIRouter, Query

from unified_player_report_service import UnifiedPlayerReportService


router = APIRouter(
    prefix="/api/v1/unified/player-report",
    tags=["Unified Player Scout Report"]
)


def _apply_player_report_filter(players, filter_mode):
    if filter_mode == "performance":
        return [
            player for player in players
            if player.get("has_performance_data")
        ]

    if filter_mode == "transfermarkt":
        return [
            player for player in players
            if player.get("has_transfermarkt_source")
        ]

    if filter_mode == "strong":
        return [
            player for player in players
            if player.get("has_performance_data")
            and player.get("has_transfermarkt_source")
        ]

    return players


@router.get("/health")
def player_report_health():
    return {
        "ok": True,
        "module": "Unified Player Scout Report API",
        "available_filter_modes": [
            "all",
            "performance",
            "transfermarkt",
            "strong"
        ],
        "message": "Oyuncu scout raporu endpointleri aktif."
    }


@router.get("/search")
def search_players_for_report(
    keyword: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    filter_mode: str = Query(default="all")
):
    service = UnifiedPlayerReportService()

    safe_filter_mode = (filter_mode or "all").strip().lower()

    if safe_filter_mode not in ["all", "performance", "transfermarkt", "strong"]:
        safe_filter_mode = "all"

    search_limit = limit

    if safe_filter_mode != "all":
        search_limit = max(limit, 500)

    result = service.search_players_for_report(
        keyword=keyword,
        limit=search_limit
    )

    if not result.get("ok"):
        result["filter_mode"] = safe_filter_mode
        return result

    players = result.get("data", [])
    filtered_players = _apply_player_report_filter(
        players=players,
        filter_mode=safe_filter_mode
    )

    filtered_players = filtered_players[:limit]

    return {
        "ok": True,
        "count": len(filtered_players),
        "filter_mode": safe_filter_mode,
        "data": filtered_players,
        "message": "Rapor için oyuncular getirildi. Backend filtreleri uygulandı."
    }


@router.get("/{player_id}")
def get_player_scout_report(player_id: int):
    service = UnifiedPlayerReportService()

    return service.get_player_report(
        player_id=player_id
    )