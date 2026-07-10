from fastapi import APIRouter, Query

from sportmonks_cache_schema_setup import setup_sportmonks_cache_schema
from sportmonks_cache_sync_service import SportmonksCacheSyncService
from sportmonks_cache_query_service import SportmonksCacheQueryService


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
        "message": "Sportmonks cache sync çalıştırıldı.",
        "result": result
    }