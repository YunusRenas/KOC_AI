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
        raise ValueError("Desteklenmeyen method")

    print("URL:", url)
    print("Status code:", response.status_code)

    try:
        data = response.json()
    except Exception:
        print("JSON cevap alınamadı.")
        print(response.text[:500])
        return

    print("OK:", data.get("ok"))
    print("Message:", data.get("message"))

    if "count" in data:
        print("Count:", data.get("count"))

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "data" in data:
        sample = data.get("data", [])[:3]
        print("Sample data:", sample)

    if "result" in data:
        print("Result:", data.get("result"))


def test_sportmonks_cache_routes():
    print("🔍 Sportmonks FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Health endpoint",
        method="GET",
        url="/sportmonks/cache/health"
    )

    print_endpoint_result(
        title="2) Summary endpoint",
        method="GET",
        url="/sportmonks/cache/summary"
    )

    print_endpoint_result(
        title="3) Leagues endpoint",
        method="GET",
        url="/sportmonks/cache/leagues?limit=10"
    )

    print_endpoint_result(
        title="4) Teams endpoint",
        method="GET",
        url="/sportmonks/cache/teams?limit=10"
    )

    print_endpoint_result(
        title="5) Team search endpoint",
        method="GET",
        url="/sportmonks/cache/teams/search?keyword=Celtic&limit=10"
    )

    print_endpoint_result(
        title="6) Sync logs endpoint",
        method="GET",
        url="/sportmonks/cache/sync-logs?limit=10"
    )

    print_line()
    print("✅ Sportmonks FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_sportmonks_cache_routes()