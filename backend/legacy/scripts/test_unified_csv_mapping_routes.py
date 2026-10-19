from fastapi.testclient import TestClient

from api import app
from test_unified_dataset_discovery import create_sample_files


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

    if "candidates" in data:
        print("Candidates sample:", data.get("candidates", [])[:3])

    if "files" in data:
        files = data.get("files", [])
        print("Files sample count:", len(files[:3]))

        for file_info in files[:3]:
            mapping_result = file_info.get("mapping_result", {})

            print(
                "-",
                file_info.get("folder"),
                "/",
                file_info.get("file_name"),
                "| score:",
                mapping_result.get("readiness_score"),
                "| action:",
                mapping_result.get("suggested_action")
            )

    if "file" in data:
        print("File:", data.get("file"))

    if "mapping_result" in data:
        mapping_result = data.get("mapping_result") or {}
        print("Mapping readiness score:", mapping_result.get("readiness_score"))
        print("Suggested action:", mapping_result.get("suggested_action"))
        print("Missing required fields:", mapping_result.get("missing_required_fields"))

    return data


def find_first_candidate(candidates_data):
    candidates = candidates_data.get("candidates", [])

    if not candidates:
        return None

    return candidates[0]


def test_unified_csv_mapping_routes():
    print("🔍 Unified CSV mapping FastAPI route testi başlıyor...")

    create_sample_files()

    print_endpoint_result(
        title="1) CSV mapping health endpoint",
        method="GET",
        url="/api/v1/unified/csv-mapping/health"
    )

    print_endpoint_result(
        title="2) Discovered CSV mapping endpoint",
        method="GET",
        url="/api/v1/unified/csv-mapping/discovered"
    )

    candidates_data = print_endpoint_result(
        title="3) Best CSV import candidates endpoint",
        method="GET",
        url="/api/v1/unified/csv-mapping/candidates?minimum_score=40"
    )

    first_candidate = find_first_candidate(candidates_data or {})

    if first_candidate:
        folder = first_candidate["folder"]
        file_name = first_candidate["file_name"]

        file_url = (
            "/api/v1/unified/csv-mapping/file"
            f"?folder={folder}"
            f"&file_name={file_name}"
        )

        print_endpoint_result(
            title=f"4) Single file mapping endpoint / {folder}/{file_name}",
            method="GET",
            url=file_url
        )
    else:
        print_line()
        print("Mapping adayı bulunamadı.")

    print_line()
    print("✅ Unified CSV mapping FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_csv_mapping_routes()