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

    if "used_limit" in data:
        print("Used limit:", data.get("used_limit"))

    if "result" in data:
        print("Result:", data.get("result"))

    if "files" in data:
        print("Files sample:", data.get("files", [])[:5])
        print("Missing required:", data.get("missing_required"))

    if "mapping_counts" in data:
        print("Mapping counts:", data.get("mapping_counts"))

    if "extra_counts" in data:
        print("Extra counts:", data.get("extra_counts"))

    if "latest_logs" in data:
        print("Latest logs sample:", data.get("latest_logs", [])[:3])

    if "count" in data:
        print("Count:", data.get("count"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:5])

    return data


def test_unified_transfermarkt_routes():
    print("🔍 Transfermarkt Kaggle FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Transfermarkt health endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/health"
    )

    print_endpoint_result(
        title="2) Transfermarkt file check endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/files"
    )

    print_endpoint_result(
        title="3) Transfermarkt pilot import endpoint",
        method="POST",
        url="/api/v1/unified/transfermarkt/import?max_rows_per_file=500"
    )

    print_endpoint_result(
        title="4) Transfermarkt summary endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/summary"
    )

    print_endpoint_result(
        title="5) Transfermarkt sample players endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/players/sample?limit=10"
    )

    print_endpoint_result(
        title="6) Transfermarkt sample market values endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/market-values/sample?limit=10"
    )

    print_endpoint_result(
        title="7) Transfermarkt sample transfers endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/transfers/sample?limit=10"
    )

    print_line()
    print("✅ Transfermarkt Kaggle FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_transfermarkt_routes()