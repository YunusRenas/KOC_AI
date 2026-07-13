from fastapi import APIRouter, Query

from unified_csv_mapping_service import UnifiedCsvMappingService
from unified_dataset_discovery_service import UnifiedDatasetDiscoveryService


router = APIRouter(
    prefix="/api/v1/unified/csv-mapping",
    tags=["Unified CSV Mapping"]
)


def _find_discovered_file(folder, file_name):
    discovery_service = UnifiedDatasetDiscoveryService()
    scan_result = discovery_service.scan_csv_files()

    for file_info in scan_result["files"]:
        if file_info.get("folder") == folder and file_info.get("file_name") == file_name:
            return file_info

    return None


@router.get("/health")
def csv_mapping_health():
    return {
        "ok": True,
        "module": "Unified CSV Mapping API",
        "message": "CSV mapping endpointleri aktif."
    }


@router.get("/discovered")
def get_discovered_csv_mapping_suggestions():
    service = UnifiedCsvMappingService()
    return service.suggest_mapping_for_discovered_files()


@router.get("/candidates")
def get_best_csv_import_candidates(
    minimum_score: int = Query(default=40, ge=0, le=100)
):
    service = UnifiedCsvMappingService()
    return service.get_best_import_candidates(minimum_score=minimum_score)


@router.get("/file")
def get_mapping_for_single_discovered_file(
    folder: str = Query(..., min_length=1),
    file_name: str = Query(..., min_length=1)
):
    discovered_file = _find_discovered_file(
        folder=folder,
        file_name=file_name
    )

    if not discovered_file:
        return {
            "ok": False,
            "message": "Dosya bulunamadı. Önce /api/v1/unified/datasets/scan endpointini kontrol et.",
            "file": None,
            "mapping_result": None
        }

    if "error" in discovered_file:
        return {
            "ok": False,
            "message": "Dosya taranırken hata oluşmuş.",
            "file": discovered_file,
            "mapping_result": None
        }

    columns = discovered_file.get("columns", [])

    if not columns:
        return {
            "ok": False,
            "message": "Dosyada kolon bulunamadı.",
            "file": discovered_file,
            "mapping_result": None
        }

    service = UnifiedCsvMappingService()
    mapping_result = service.suggest_mapping_for_columns(columns)

    return {
        "ok": True,
        "message": "Tek CSV dosyası için mapping önerisi getirildi.",
        "file": {
            "folder": discovered_file.get("folder"),
            "file_name": discovered_file.get("file_name"),
            "file_path": discovered_file.get("file_path"),
            "dataset_type": discovered_file.get("dataset_type"),
            "total_rows": discovered_file.get("total_rows"),
            "column_count": discovered_file.get("column_count"),
            "columns": discovered_file.get("columns"),
            "preview_rows": discovered_file.get("preview_rows", [])[:5]
        },
        "mapping_result": mapping_result
    }