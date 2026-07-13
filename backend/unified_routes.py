from fastapi import APIRouter, Query

from unified_schema_setup import setup_unified_football_schema
from unified_query_service import UnifiedQueryService
from unified_sportmonks_bridge_service import UnifiedSportmonksBridgeService


router = APIRouter(
    prefix="/api/v1/unified",
    tags=["Unified Football Data"]
)


@router.get("/health")
def unified_health():
    return {
        "ok": True,
        "module": "Unified Football Data API",
        "message": "Unified Football Data endpointleri aktif."
    }


@router.get("/summary")
def get_unified_summary():
    service = UnifiedQueryService()
    return service.get_unified_summary()


@router.get("/data-sources")
def get_unified_data_sources(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedQueryService()
    return service.get_data_sources(limit=limit)


@router.get("/competitions")
def get_unified_competitions(
    limit: int = Query(default=100, ge=1, le=1000)
):
    service = UnifiedQueryService()
    return service.get_competitions(limit=limit)


@router.get("/teams")
def get_unified_teams(
    limit: int = Query(default=100, ge=1, le=1000)
):
    service = UnifiedQueryService()
    return service.get_teams(limit=limit)


@router.get("/teams/search")
def search_unified_teams(
    keyword: str = Query(..., min_length=1),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedQueryService()
    return service.search_teams(keyword=keyword, limit=limit)


@router.get("/teams/{team_id}/players")
def get_unified_team_players(
    team_id: int,
    only_current: bool = Query(default=True),
    limit: int = Query(default=200, ge=1, le=1000)
):
    service = UnifiedQueryService()
    return service.get_team_players(
        team_id=team_id,
        only_current=only_current,
        limit=limit
    )


@router.get("/players")
def get_unified_players(
    limit: int = Query(default=100, ge=1, le=1000)
):
    service = UnifiedQueryService()
    return service.get_players(limit=limit)


@router.get("/players/search")
def search_unified_players(
    keyword: str = Query(..., min_length=1),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedQueryService()
    return service.search_players(keyword=keyword, limit=limit)


@router.get("/players/{player_id}")
def get_unified_player_detail(player_id: int):
    service = UnifiedQueryService()
    return service.get_player_detail(player_id=player_id)


@router.get("/import-logs")
def get_unified_import_logs(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedQueryService()
    return service.get_import_logs(limit=limit)


@router.post("/import/sportmonks-cache")
def import_sportmonks_cache_to_unified():
    setup_unified_football_schema()

    service = UnifiedSportmonksBridgeService()
    result = service.import_sportmonks_cache_to_unified()

    return {
        "ok": result["ok"],
        "message": "Sportmonks cache → Unified Football Data import çalıştırıldı.",
        "result": result
    }