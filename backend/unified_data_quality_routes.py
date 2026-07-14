from fastapi import APIRouter, Query

from unified_data_quality_service import UnifiedDataQualityService


router = APIRouter(
    prefix="/api/v1/unified/data-quality",
    tags=["Unified Data Quality"]
)


@router.get("/health")
def data_quality_health():
    return {
        "ok": True,
        "module": "Unified Data Quality API",
        "message": "Veri kalite kontrol endpointleri aktif."
    }


@router.get("/birth-date-report")
def get_birth_date_quality_report():
    service = UnifiedDataQualityService()
    return service.get_player_birth_date_quality_report()


@router.get("/age-coverage")
def get_age_coverage_report():
    service = UnifiedDataQualityService()
    return service.get_age_coverage_report()


@router.post("/repair-birth-dates")
def repair_birth_dates(
    source_code: str = Query(default="TRANSFERMARKT_KAGGLE"),
    limit: int | None = Query(default=None, ge=1, le=1000000)
):
    service = UnifiedDataQualityService()

    return service.repair_player_birth_dates_from_mappings(
        source_code=source_code,
        limit=limit
    )


@router.get("/full-report")
def get_full_data_quality_report():
    service = UnifiedDataQualityService()

    birth_date_report = service.get_player_birth_date_quality_report()
    age_coverage_report = service.get_age_coverage_report()

    return {
        "ok": birth_date_report.get("ok") and age_coverage_report.get("ok"),
        "birth_date_report": birth_date_report,
        "age_coverage_report": age_coverage_report,
        "message": "Tam veri kalite raporu getirildi."
    }