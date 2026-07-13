import csv
import os

from fastapi import APIRouter, Query

from unified_schema_setup import setup_unified_football_schema
from unified_query_service import UnifiedQueryService
from unified_sportmonks_bridge_service import UnifiedSportmonksBridgeService
from unified_csv_import_service import UnifiedCsvImportService
from unified_csv_to_unified_service import UnifiedCsvToUnifiedService


router = APIRouter(
    prefix="/api/v1/unified",
    tags=["Unified Football Data"]
)


def ensure_sample_global_players_csv():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sample_dir = os.path.join(base_dir, "data_sources", "sample")

    os.makedirs(sample_dir, exist_ok=True)

    file_path = os.path.join(sample_dir, "sample_global_players.csv")

    rows = [
        {
            "player_name": "Arda Guler",
            "team_name": "Real Madrid",
            "competition_name": "La Liga",
            "country_name": "Spain",
            "nationality": "Turkey",
            "position": "AM",
            "date_of_birth": "2005-02-25",
            "height": "176",
            "market_value_eur": "45000000"
        },
        {
            "player_name": "Kenan Yildiz",
            "team_name": "Juventus",
            "competition_name": "Serie A",
            "country_name": "Italy",
            "nationality": "Turkey",
            "position": "LW",
            "date_of_birth": "2005-05-04",
            "height": "185",
            "market_value_eur": "30000000"
        },
        {
            "player_name": "Santiago Castro",
            "team_name": "Bologna",
            "competition_name": "Serie A",
            "country_name": "Italy",
            "nationality": "Argentina",
            "position": "ST",
            "date_of_birth": "2004-09-18",
            "height": "179",
            "market_value_eur": "25000000"
        },
        {
            "player_name": "Lucas Bergvall",
            "team_name": "Tottenham",
            "competition_name": "Premier League",
            "country_name": "England",
            "nationality": "Sweden",
            "position": "CM",
            "date_of_birth": "2006-02-02",
            "height": "186",
            "market_value_eur": "18000000"
        },
        {
            "player_name": "Semih Kilicsoy",
            "team_name": "Besiktas",
            "competition_name": "Super Lig",
            "country_name": "Turkey",
            "nationality": "Turkey",
            "position": "ST",
            "date_of_birth": "2005-08-15",
            "height": "178",
            "market_value_eur": "12000000"
        }
    ]

    with open(file_path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "player_name",
                "team_name",
                "competition_name",
                "country_name",
                "nationality",
                "position",
                "date_of_birth",
                "height",
                "market_value_eur"
            ]
        )

        writer.writeheader()
        writer.writerows(rows)

    return file_path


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


@router.get("/csv/raw-summary")
def get_csv_raw_import_summary():
    service = UnifiedCsvImportService()
    return service.get_raw_import_summary()


@router.post("/csv/import-sample")
def import_sample_csv_to_raw():
    sample_file_path = ensure_sample_global_players_csv()

    service = UnifiedCsvImportService()

    result = service.import_csv_to_raw(
        file_path=sample_file_path,
        source_code="SAMPLE_GLOBAL_PLAYERS_CSV",
        source_name="Sample Global Players CSV",
        source_type="LOCAL_SAMPLE_CSV",
        description="FastAPI üzerinden CSV import altyapısını test etmek için örnek global oyuncu dosyası."
    )

    return {
        "ok": result["ok"],
        "message": "Sample CSV raw import işlemi çalıştırıldı.",
        "file_path": sample_file_path,
        "result": result
    }


@router.post("/csv/transform-sample")
def transform_sample_csv_to_unified(
    max_rows: int | None = Query(default=None, ge=1, le=100000)
):
    service = UnifiedCsvToUnifiedService()

    result = service.transform_raw_csv_to_unified(
        source_code="SAMPLE_GLOBAL_PLAYERS_CSV",
        max_rows=max_rows
    )

    return {
        "ok": result["ok"],
        "message": "Sample raw CSV → unified dönüşümü çalıştırıldı.",
        "result": result
    }


@router.post("/csv/import-local")
def import_local_csv_to_raw(
    file_path: str = Query(..., min_length=1),
    source_code: str = Query(..., min_length=1),
    source_name: str = Query(..., min_length=1),
    source_type: str = Query(default="CSV_DATASET"),
    description: str = Query(default="Yerel CSV futbol veri seti."),
    encoding: str = Query(default="utf-8-sig"),
    delimiter: str | None = Query(default=None),
    max_rows: int | None = Query(default=None, ge=1, le=1000000)
):
    service = UnifiedCsvImportService()

    result = service.import_csv_to_raw(
        file_path=file_path,
        source_code=source_code,
        source_name=source_name,
        source_type=source_type,
        description=description,
        encoding=encoding,
        delimiter=delimiter,
        max_rows=max_rows
    )

    return {
        "ok": result["ok"],
        "message": "Yerel CSV raw import işlemi çalıştırıldı.",
        "result": result
    }


@router.post("/csv/transform")
def transform_csv_source_to_unified(
    source_code: str = Query(..., min_length=1),
    max_rows: int | None = Query(default=None, ge=1, le=1000000)
):
    service = UnifiedCsvToUnifiedService()

    result = service.transform_raw_csv_to_unified(
        source_code=source_code,
        max_rows=max_rows
    )

    return {
        "ok": result["ok"],
        "message": "Raw CSV source → unified dönüşümü çalıştırıldı.",
        "result": result
    }