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

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "source_coverage" in data:
        print("Source coverage sample:", data.get("source_coverage", [])[:5])

    if "quality_distribution" in data:
        print("Quality distribution:", data.get("quality_distribution"))

    if "count" in data:
        print("Count:", data.get("count"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:5])

    if "player" in data:
        print("Player:", data.get("player"))

    if "current_team" in data:
        print("Current team:", data.get("current_team"))

    if "market_values" in data:
        print("Market values sample:", data.get("market_values", [])[:5])

    if "transfers" in data:
        print("Transfers sample:", data.get("transfers", [])[:5])

    if "sources" in data:
        print("Sources:", data.get("sources"))

    if "mapping_counts" in data:
        print("Mapping counts:", data.get("mapping_counts"))

    if "import_logs" in data:
        print("Import logs sample:", data.get("import_logs", [])[:5])

    return data


def get_first_player_id_from_search(keyword):
    response = client.get(f"/api/v1/unified/global/players/search?keyword={keyword}&limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    players = data.get("data", [])

    if not players:
        return None

    return players[0].get("id")


def test_unified_global_search_routes():
    print("🔍 Unified Global Search FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Global search health endpoint",
        method="GET",
        url="/api/v1/unified/global/health"
    )

    print_endpoint_result(
        title="2) Global summary endpoint",
        method="GET",
        url="/api/v1/unified/global/summary"
    )

    print_endpoint_result(
        title="3) Global player search endpoint / Arda",
        method="GET",
        url="/api/v1/unified/global/players/search?keyword=Arda&limit=10"
    )

    print_endpoint_result(
        title="4) Global player search endpoint / Messi",
        method="GET",
        url="/api/v1/unified/global/players/search?keyword=Messi&limit=10"
    )

    first_player_id = get_first_player_id_from_search("Arda")

    if not first_player_id:
        first_player_id = get_first_player_id_from_search("Messi")

    if first_player_id:
        print_endpoint_result(
            title=f"5) Global player profile endpoint / Player ID: {first_player_id}",
            method="GET",
            url=f"/api/v1/unified/global/players/{first_player_id}"
        )
    else:
        print_line()
        print("Oyuncu bulunamadı. Player profile endpoint örneklenemedi.")

    print_endpoint_result(
        title="6) Top market value players endpoint",
        method="GET",
        url="/api/v1/unified/global/players/top-market-values?limit=10"
    )

    print_endpoint_result(
        title="7) Source coverage endpoint",
        method="GET",
        url="/api/v1/unified/global/sources/coverage"
    )

    print_line()
    print("✅ Unified Global Search FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_global_search_routes()