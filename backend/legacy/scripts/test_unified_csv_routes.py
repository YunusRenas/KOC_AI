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

    if "file_count" in data:
        print("File count:", data.get("file_count"))

    if "row_count" in data:
        print("Row count:", data.get("row_count"))

    if "files" in data:
        print("Files sample:", data.get("files", [])[:3])

    if "result" in data:
        print("Result:", data.get("result"))

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:3])

    return data


def test_unified_csv_routes():
    print("🔍 Unified CSV FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Sample CSV raw import endpoint",
        method="POST",
        url="/api/v1/unified/csv/import-sample"
    )

    print_endpoint_result(
        title="2) CSV raw summary endpoint",
        method="GET",
        url="/api/v1/unified/csv/raw-summary"
    )

    print_endpoint_result(
        title="3) Sample CSV raw → unified transform endpoint",
        method="POST",
        url="/api/v1/unified/csv/transform-sample"
    )

    print_endpoint_result(
        title="4) Unified summary endpoint",
        method="GET",
        url="/api/v1/unified/summary"
    )

    print_endpoint_result(
        title="5) CSV oyuncu arama kontrolü",
        method="GET",
        url="/api/v1/unified/players/search?keyword=Arda&limit=10"
    )

    print_endpoint_result(
        title="6) CSV takım arama kontrolü",
        method="GET",
        url="/api/v1/unified/teams/search?keyword=Real&limit=10"
    )

    print_endpoint_result(
        title="7) Unified import logs kontrolü",
        method="GET",
        url="/api/v1/unified/import-logs?limit=10"
    )

    print_line()
    print("✅ Unified CSV FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_csv_routes()