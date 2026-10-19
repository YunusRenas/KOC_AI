from fastapi.testclient import TestClient

from api import app


client = TestClient(app)


def print_line():
    print("-" * 80)


def print_endpoint_result(title, method, url):
    print_line()
    print(title)
    print_line()

    if method == "GET":
        response = client.get(url)
    elif method == "POST":
        response = client.post(url)
    else:
        raise ValueError("Desteklenmeyen HTTP metodu.")

    print("URL:", url)
    print("Status code:", response.status_code)

    try:
        data = response.json()
    except Exception:
        print("JSON cevap alınamadı.")
        print(response.text[:500])
        return None

    print("OK:", data.get("ok"))
    print("Message:", data.get("message"))

    if "count" in data:
        print("Count:", data.get("count"))

    if "files" in data:
        print("Files sample:", data.get("files", [])[:3])

    if "folders" in data:
        print("Folders:", data.get("folders"))

    if "result" in data:
        print("Result:", data.get("result"))

    if "raw_import_result" in data:
        print("Raw import result:", data.get("raw_import_result"))

    if "transform_result" in data:
        print("Transform result:", data.get("transform_result"))

    if "data" in data:
        print("Data sample:", data.get("data", [])[:3])

    if "summary" in data:
        print("Summary:", data.get("summary"))

    return data


def find_first_ready_csv(scan_data):
    files = scan_data.get("files", [])

    for file_info in files:
        if file_info.get("is_import_ready") and file_info.get("folder") in ["sample", "kaggle", "github", "manual"]:
            return file_info

    return None


def test_unified_dataset_routes():
    print("🔍 Unified dataset FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Dataset health endpoint",
        method="GET",
        url="/api/v1/unified/datasets/health"
    )

    print_endpoint_result(
        title="2) Dataset folders endpoint",
        method="GET",
        url="/api/v1/unified/datasets/folders"
    )

    scan_data = print_endpoint_result(
        title="3) Dataset scan endpoint",
        method="GET",
        url="/api/v1/unified/datasets/scan"
    )

    ready_file = find_first_ready_csv(scan_data or {})

    if ready_file:
        folder = ready_file["folder"]
        file_name = ready_file["file_name"]

        print_line()
        print("Import için seçilen dosya")
        print_line()
        print("Folder:", folder)
        print("File:", file_name)
        print("Dataset type:", ready_file.get("dataset_type"))
        print("Import ready:", ready_file.get("is_import_ready"))

        import_url = (
            "/api/v1/unified/datasets/import-discovered"
            f"?folder={folder}"
            f"&file_name={file_name}"
            "&source_code=DISCOVERY_ROUTE_TEST_CSV"
            "&source_name=Discovery Route Test CSV"
            "&max_rows=10"
        )

        print_endpoint_result(
            title="4) Import discovered CSV endpoint",
            method="POST",
            url=import_url
        )

        transform_url = (
            "/api/v1/unified/datasets/import-and-transform-discovered"
            f"?folder={folder}"
            f"&file_name={file_name}"
            "&source_code=DISCOVERY_ROUTE_TEST_CSV"
            "&source_name=Discovery Route Test CSV"
            "&max_rows=10"
        )

        print_endpoint_result(
            title="5) Import + transform discovered CSV endpoint",
            method="POST",
            url=transform_url
        )

        print_endpoint_result(
            title="6) Unified player search after discovered import",
            method="GET",
            url="/api/v1/unified/players/search?keyword=Sample&limit=10"
        )

    else:
        print_line()
        print("Importa hazır CSV bulunamadı. Önce test_unified_dataset_discovery.py çalıştır.")

    print_line()
    print("✅ Unified dataset FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_dataset_routes()