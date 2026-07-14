from fastapi import APIRouter, Query

from unified_scout_filter_service import UnifiedScoutFilterService


router = APIRouter(
    prefix="/api/v1/unified/scout",
    tags=["Unified Scout Filter"]
)


@router.get("/health")
def scout_filter_health():
    return {
        "ok": True,
        "module": "Unified Scout Filter API",
        "message": "Scout filtreleme endpointleri aktif."
    }


@router.get("/options")
def get_scout_filter_options():
    service = UnifiedScoutFilterService()
    return service.get_filter_options()


@router.get("/players/search")
def search_scout_players(
    keyword: str | None = Query(default=None),
    position: str | None = Query(default=None),
    nationality: str | None = Query(default=None),
    team: str | None = Query(default=None),
    preferred_foot: str | None = Query(default=None),
    min_age: int | None = Query(default=None, ge=0, le=60),
    max_age: int | None = Query(default=None, ge=0, le=60),
    min_market_value: float | None = Query(default=None, ge=0),
    max_market_value: float | None = Query(default=None, ge=0),
    min_quality: int = Query(default=1, ge=1, le=5),
    limit: int = Query(default=100, ge=1, le=500)
):
    service = UnifiedScoutFilterService()

    return service.search_scout_players(
        keyword=keyword,
        position=position,
        nationality=nationality,
        team=team,
        preferred_foot=preferred_foot,
        min_age=min_age,
        max_age=max_age,
        min_market_value=min_market_value,
        max_market_value=max_market_value,
        min_quality=min_quality,
        limit=limit
    )


@router.get("/young-talents")
def get_young_talent_candidates(
    max_age: int = Query(default=23, ge=16, le=35),
    max_market_value: float = Query(default=10000000, ge=0),
    min_quality: int = Query(default=2, ge=1, le=5),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedScoutFilterService()

    return service.get_young_talent_candidates(
        max_age=max_age,
        max_market_value=max_market_value,
        min_quality=min_quality,
        limit=limit
    )


@router.get("/value-opportunities")
def get_value_opportunity_players(
    min_age: int = Query(default=18, ge=16, le=40),
    max_age: int = Query(default=27, ge=16, le=45),
    max_market_value: float = Query(default=5000000, ge=0),
    min_quality: int = Query(default=2, ge=1, le=5),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedScoutFilterService()

    return service.get_value_opportunity_players(
        min_age=min_age,
        max_age=max_age,
        max_market_value=max_market_value,
        min_quality=min_quality,
        limit=limit
    )


@router.get("/position-shortlist")
def get_position_shortlist(
    position: str = Query(..., min_length=1),
    max_age: int = Query(default=26, ge=16, le=45),
    max_market_value: float | None = Query(default=None, ge=0),
    min_quality: int = Query(default=2, ge=1, le=5),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedScoutFilterService()

    return service.get_position_shortlist(
        position=position,
        max_age=max_age,
        max_market_value=max_market_value,
        min_quality=min_quality,
        limit=limit
    )