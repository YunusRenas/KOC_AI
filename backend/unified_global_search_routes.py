from fastapi import APIRouter, Query

from unified_global_search_service import UnifiedGlobalSearchService


router = APIRouter(
    prefix="/api/v1/unified/global",
    tags=["Unified Global Search"]
)


@router.get("/health")
def global_search_health():
    return {
        "ok": True,
        "module": "Unified Global Search API",
        "message": "Unified global oyuncu arama endpointleri aktif."
    }


@router.get("/summary")
def get_global_summary():
    service = UnifiedGlobalSearchService()
    return service.get_global_summary()


@router.get("/players/search")
def search_global_players(
    keyword: str = Query(..., min_length=1),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedGlobalSearchService()

    return service.search_players(
        keyword=keyword,
        limit=limit
    )


@router.get("/players/top-market-values")
def get_top_market_value_players(
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedGlobalSearchService()

    return service.get_top_market_value_players(
        limit=limit
    )


@router.get("/players/{player_id}")
def get_global_player_profile(player_id: int):
    service = UnifiedGlobalSearchService()

    return service.get_player_profile(
        player_id=player_id
    )


@router.get("/sources/coverage")
def get_global_source_coverage():
    service = UnifiedGlobalSearchService()
    return service.get_source_coverage()