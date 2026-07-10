from fastapi import APIRouter, Query

from sportmonks_cache_schema_setup import setup_sportmonks_cache_schema
from sportmonks_cache_sync_service import SportmonksCacheSyncService
from sportmonks_cache_query_service import SportmonksCacheQueryService

from sportmonks_player_cache_schema_setup import setup_sportmonks_player_cache_schema
from sportmonks_player_cache_sync_service import SportmonksPlayerCacheSyncService
from sportmonks_player_cache_query_service import SportmonksPlayerCacheQueryService


router = APIRouter(
    prefix="/sportmonks/cache",
    tags=["Sportmonks Cache"]
)


@router.get("/health")
def sportmonks_cache_health():
    return {
        "ok": True,
        "module": "Sportmonks Cache API",
        "message": "Sportmonks cache endpointleri aktif."
    }


@router.get("/summary")
def get_sportmonks_cache_summary():
    service = SportmonksCacheQueryService()
    return service.get_cache_summary()


@router.get("/leagues")
def get_sportmonks_cached_leagues(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = SportmonksCacheQueryService()
    return service.get_leagues(limit=limit)


@router.get("/teams")
def get_sportmonks_cached_teams(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = SportmonksCacheQueryService()
    return service.get_teams(limit=limit)


@router.get("/teams/search")
def search_sportmonks_cached_teams(
    keyword: str = Query(..., min_length=1),
    limit: int = Query(default=20, ge=1, le=100)
):
    service = SportmonksCacheQueryService()
    return service.search_teams(keyword=keyword, limit=limit)


@router.get("/sync-logs")
def get_sportmonks_cache_sync_logs(
    limit: int = Query(default=20, ge=1, le=100)
):
    service = SportmonksCacheQueryService()
    return service.get_sync_logs(limit=limit)


@router.post("/sync")
def sync_sportmonks_cache():
    setup_sportmonks_cache_schema()

    service = SportmonksCacheSyncService()
    result = service.sync_all()

    return {
        "ok": result["ok"],
        "message": "Sportmonks lig/takım cache sync çalıştırıldı.",
        "result": result
    }


@router.get("/players/summary")
def get_sportmonks_player_cache_summary():
    service = SportmonksPlayerCacheQueryService()
    return service.get_player_cache_summary()


@router.get("/players")
def get_sportmonks_cached_players(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = SportmonksPlayerCacheQueryService()
    return service.get_players(limit=limit)


@router.get("/players/search")
def search_sportmonks_cached_players(
    keyword: str = Query(..., min_length=1),
    limit: int = Query(default=30, ge=1, le=200)
):
    service = SportmonksPlayerCacheQueryService()
    return service.search_players(keyword=keyword, limit=limit)


@router.get("/players/{external_player_id}")
def get_sportmonks_cached_player_detail(external_player_id: str):
    service = SportmonksPlayerCacheQueryService()
    return service.get_player_detail(external_player_id=external_player_id)


@router.get("/squads")
def get_sportmonks_cached_squads(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = SportmonksPlayerCacheQueryService()
    return service.get_squads(limit=limit)


@router.get("/squads/team/{external_team_id}")
def get_sportmonks_cached_team_squad(
    external_team_id: str,
    limit: int = Query(default=100, ge=1, le=300)
):
    service = SportmonksPlayerCacheQueryService()
    return service.get_team_squad_by_team_id(
        external_team_id=external_team_id,
        limit=limit
    )


@router.post("/players/sync")
def sync_sportmonks_players_and_squads(
    team_limit: int = Query(default=3, ge=1, le=50)
):
    setup_sportmonks_cache_schema()
    setup_sportmonks_player_cache_schema()

    service = SportmonksPlayerCacheSyncService()
    result = service.sync_cached_teams_squads(team_limit=team_limit)

    return {
        "ok": result["ok"],
        "message": "Sportmonks oyuncu/kadro cache sync çalıştırıldı.",
        "result": result
    }