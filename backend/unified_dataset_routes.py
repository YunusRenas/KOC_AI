import os

from fastapi import APIRouter, Query

from unified_dataset_discovery_service import UnifiedDatasetDiscoveryService
from unified_csv_import_service import UnifiedCsvImportService
from unified_csv_to_unified_service import UnifiedCsvToUnifiedService


router = APIRouter(
    prefix="/api/v1/unified/datasets",
    tags=["Unified Dataset Discovery"]
)


def _normalize_source_code(value):
    value = str(value or "").strip().upper()
    value = value.replace(" ", "_")
    value = value.replace("-", "_")
    value = value.replace(".", "_")
    value = value.replace("/", "_")
    value = value.replace("\\", "_")

    if value == "":
        value = "UNKNOWN_CSV_SOURCE"

    return value


def _find_discovered_file(folder, file_name):
    service = UnifiedDatasetDiscoveryService()
    scan_result = service.scan_csv_files()

    for file_info in scan_result["files"]:
        if file_info.get("folder") == folder and file_info.get("file_name") == file_name:
            return file_info

    return None


@router.get("/health")
def dataset_discovery_health():
    return {
        "ok": True,
        "module": "Unified Dataset Discovery API",
        "message": "Dataset discovery endpointleri aktif."
    }


@router.get("/folders")
def get_dataset_folders():
    service = UnifiedDatasetDiscoveryService()
    return service.ensure_data_source_folders()


@router.get("/scan")
def scan_dataset_csv_files():
    service = UnifiedDatasetDiscoveryService()
    return service.scan_csv_files()


@router.post("/import-discovered")
def import_discovered_csv_to_raw(
    folder: str = Query(..., min_length=1),
    file_name: str = Query(..., min_length=1),
    source_code: str | None = Query(default=None),
    source_name: str | None = Query(default=None),
    source_type: str = Query(default="DISCOVERED_CSV_DATASET"),
    description: str = Query(default="Dataset discovery üzerinden seçilen CSV futbol veri seti."),
    encoding: str = Query(default="utf-8-sig"),
    delimiter: str | None = Query(default=None),
    max_rows: int | None = Query(default=None, ge=1, le=1000000)
):
    discovered_file = _find_discovered_file(
        folder=folder,
        file_name=file_name
    )

    if not discovered_file:
        return {
            "ok": False,
            "message": "Seçilen CSV dosyası bulunamadı. Önce /scan endpointini kontrol et.",
            "result": None
        }

    if "error" in discovered_file:
        return {
            "ok": False,
            "message": "Seçilen CSV dosyası taranırken hata vermiş.",
            "error": discovered_file["error"],
            "result": None
        }

    file_path = discovered_file["file_path"]

    final_source_code = source_code

    if not final_source_code:
        final_source_code = f"{folder}_{os.path.splitext(file_name)[0]}"

    final_source_code = _normalize_source_code(final_source_code)

    final_source_name = source_name

    if not final_source_name:
        final_source_name = f"{folder} / {file_name}"

    service = UnifiedCsvImportService()

    result = service.import_csv_to_raw(
        file_path=file_path,
        source_code=final_source_code,
        source_name=final_source_name,
        source_type=source_type,
        description=description,
        encoding=encoding,
        delimiter=delimiter,
        max_rows=max_rows
    )

    return {
        "ok": result["ok"],
        "message": "Discovered CSV raw import işlemi çalıştırıldı.",
        "folder": folder,
        "file_name": file_name,
        "file_path": file_path,
        "source_code": final_source_code,
        "source_name": final_source_name,
        "dataset_type": discovered_file.get("dataset_type"),
        "is_import_ready": discovered_file.get("is_import_ready"),
        "result": result
    }


@router.post("/import-and-transform-discovered")
def import_and_transform_discovered_csv(
    folder: str = Query(..., min_length=1),
    file_name: str = Query(..., min_length=1),
    source_code: str | None = Query(default=None),
    source_name: str | None = Query(default=None),
    source_type: str = Query(default="DISCOVERED_CSV_DATASET"),
    description: str = Query(default="Dataset discovery üzerinden seçilen CSV futbol veri seti."),
    encoding: str = Query(default="utf-8-sig"),
    delimiter: str | None = Query(default=None),
    max_rows: int | None = Query(default=None, ge=1, le=1000000)
):
    discovered_file = _find_discovered_file(
        folder=folder,
        file_name=file_name
    )

    if not discovered_file:
        return {
            "ok": False,
            "message": "Seçilen CSV dosyası bulunamadı. Önce /scan endpointini kontrol et.",
            "raw_import_result": None,
            "transform_result": None
        }

    if "error" in discovered_file:
        return {
            "ok": False,
            "message": "Seçilen CSV dosyası taranırken hata vermiş.",
            "error": discovered_file["error"],
            "raw_import_result": None,
            "transform_result": None
        }

    file_path = discovered_file["file_path"]

    final_source_code = source_code

    if not final_source_code:
        final_source_code = f"{folder}_{os.path.splitext(file_name)[0]}"

    final_source_code = _normalize_source_code(final_source_code)

    final_source_name = source_name

    if not final_source_name:
        final_source_name = f"{folder} / {file_name}"

    raw_service = UnifiedCsvImportService()

    raw_import_result = raw_service.import_csv_to_raw(
        file_path=file_path,
        source_code=final_source_code,
        source_name=final_source_name,
        source_type=source_type,
        description=description,
        encoding=encoding,
        delimiter=delimiter,
        max_rows=max_rows
    )

    if not raw_import_result["ok"]:
        return {
            "ok": False,
            "message": "Raw import başarısız olduğu için transform çalıştırılmadı.",
            "folder": folder,
            "file_name": file_name,
            "file_path": file_path,
            "source_code": final_source_code,
            "raw_import_result": raw_import_result,
            "transform_result": None
        }

    transform_service = UnifiedCsvToUnifiedService()

    transform_result = transform_service.transform_raw_csv_to_unified(
        source_code=final_source_code,
        max_rows=max_rows
    )

    return {
        "ok": raw_import_result["ok"] and transform_result["ok"],
        "message": "Discovered CSV raw import + unified transform işlemi çalıştırıldı.",
        "folder": folder,
        "file_name": file_name,
        "file_path": file_path,
        "source_code": final_source_code,
        "source_name": final_source_name,
        "dataset_type": discovered_file.get("dataset_type"),
        "is_import_ready": discovered_file.get("is_import_ready"),
        "raw_import_result": raw_import_result,
        "transform_result": transform_result
    }