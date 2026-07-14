from fastapi import APIRouter, Query

from unified_player_report_service import UnifiedPlayerReportService


router = APIRouter(
    prefix="/api/v1/unified/player-report",
    tags=["Unified Player Scout Report"]
)


@router.get("/health")
def player_report_health():
    return {
        "ok": True,
        "module": "Unified Player Scout Report API",
        "message": "Oyuncu scout raporu endpointleri aktif."
    }


@router.get("/search")
def search_players_for_report(
    keyword: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedPlayerReportService()

    return service.search_players_for_report(
        keyword=keyword,
        limit=limit
    )


@router.get("/{player_id}")
def get_player_scout_report(player_id: int):
    service = UnifiedPlayerReportService()

    return service.get_player_report(
        player_id=player_id
    )