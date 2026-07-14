from fastapi import APIRouter, Query

from unified_data_expansion_service import UnifiedDataExpansionService


router = APIRouter(
    prefix="/api/v1/unified/data-expansion",
    tags=["Unified Data Expansion"]
)


@router.get("/health")
def data_expansion_health():
    return {
        "ok": True,
        "module": "Unified Data Expansion API",
        "message": "Veri genişletme endpointleri aktif."
    }


@router.get("/summary")
def get_data_expansion_summary():
    service = UnifiedDataExpansionService()
    return service.get_summary()


@router.post("/run")
def run_data_expansion_profile(
    profile: str = Query(default="pilot")
):
    service = UnifiedDataExpansionService()

    return service.run_profile(
        profile_name=profile
    )


@router.post("/run-custom")
def run_custom_data_expansion(
    core_limit: int = Query(default=10000, ge=1, le=1000000),
    appearances_limit: int = Query(default=50000, ge=1, le=1000000)
):
    service = UnifiedDataExpansionService()

    return service.run_expansion(
        core_limit=core_limit,
        appearances_limit=appearances_limit
    )