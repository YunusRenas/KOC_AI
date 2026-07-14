from fastapi.testclient import TestClient

from api import app


client = TestClient(app)


def print_line():
    print("-" * 80)


def print_endpoint_result(title, url):
    print_line()
    print(title)
    print_line()

    response = client.get(url)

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

    if "filters" in data:
        print("Filters:", data.get("filters"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:5])

    if "positions" in data:
        print("Positions sample:", data.get("positions", [])[:10])

    if "nationalities" in data:
        print("Nationalities sample:", data.get("nationalities", [])[:10])

    if "teams" in data:
        print("Teams sample:", data.get("teams", [])[:10])

    if "feet" in data:
        print("Feet:", data.get("feet"))

    if "quality_levels" in data:
        print("Quality levels:", data.get("quality_levels"))

    return data


def test_unified_scout_filter_routes():
    print("🔍 Unified Scout Filter FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Scout health endpoint",
        url="/api/v1/unified/scout/health"
    )

    print_endpoint_result(
        title="2) Scout options endpoint",
        url="/api/v1/unified/scout/options"
    )

    print_endpoint_result(
        title="3) Scout players search endpoint / genel genç aday",
        url="/api/v1/unified/scout/players/search?max_age=23&max_market_value=10000000&min_quality=2&limit=10"
    )

    print_endpoint_result(
        title="4) Scout players search endpoint / Turkey",
        url="/api/v1/unified/scout/players/search?nationality=Turkey&max_age=28&min_quality=2&limit=10"
    )

    print_endpoint_result(
        title="5) Scout players search endpoint / Midfield",
        url="/api/v1/unified/scout/players/search?position=Midfield&max_age=26&min_quality=2&limit=10"
    )

    print_endpoint_result(
        title="6) Young talents endpoint",
        url="/api/v1/unified/scout/young-talents?max_age=23&max_market_value=10000000&min_quality=2&limit=10"
    )

    print_endpoint_result(
        title="7) Value opportunities endpoint",
        url="/api/v1/unified/scout/value-opportunities?min_age=18&max_age=27&max_market_value=5000000&min_quality=2&limit=10"
    )

    print_endpoint_result(
        title="8) Position shortlist endpoint",
        url="/api/v1/unified/scout/position-shortlist?position=Attack&max_age=26&min_quality=2&limit=10"
    )

    print_line()
    print("✅ Unified Scout Filter FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_scout_filter_routes()