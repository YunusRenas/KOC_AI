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

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "data_sources" in data:
        print("Data sources:", data.get("data_sources"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:3])

    if "player" in data:
        print("Player:", data.get("player"))

    if "team_history" in data:
        print("Team history sample:", data.get("team_history", [])[:3])

    if "external_mappings" in data:
        print("External mappings:", data.get("external_mappings"))

    if "result" in data:
        print("Result:", data.get("result"))

    return data


def get_first_player_id():
    response = client.get("/api/v1/unified/players?limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    players = data.get("data", [])

    if not players:
        return None

    return players[0].get("id")


def get_first_team_id():
    response = client.get("/api/v1/unified/teams?limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    teams = data.get("data", [])

    if not teams:
        return None

    return teams[0].get("id")


def test_unified_routes():
    print("🔍 Unified Football Data FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Unified health endpoint",
        method="GET",
        url="/api/v1/unified/health"
    )

    print_endpoint_result(
        title="2) Unified summary endpoint",
        method="GET",
        url="/api/v1/unified/summary"
    )

    print_endpoint_result(
        title="3) Unified data sources endpoint",
        method="GET",
        url="/api/v1/unified/data-sources?limit=10"
    )

    print_endpoint_result(
        title="4) Unified competitions endpoint",
        method="GET",
        url="/api/v1/unified/competitions?limit=10"
    )

    print_endpoint_result(
        title="5) Unified teams endpoint",
        method="GET",
        url="/api/v1/unified/teams?limit=10"
    )

    print_endpoint_result(
        title="6) Unified team search endpoint",
        method="GET",
        url="/api/v1/unified/teams/search?keyword=Celtic&limit=10"
    )

    print_endpoint_result(
        title="7) Unified players endpoint",
        method="GET",
        url="/api/v1/unified/players?limit=10"
    )

    print_endpoint_result(
        title="8) Unified player search endpoint",
        method="GET",
        url="/api/v1/unified/players/search?keyword=a&limit=10"
    )

    first_player_id = get_first_player_id()

    if first_player_id:
        print_endpoint_result(
            title=f"9) Unified player detail endpoint / Player ID: {first_player_id}",
            method="GET",
            url=f"/api/v1/unified/players/{first_player_id}"
        )
    else:
        print_line()
        print("Oyuncu bulunamadı. Player detail endpoint örneklenemedi.")

    first_team_id = get_first_team_id()

    if first_team_id:
        print_endpoint_result(
            title=f"10) Unified team players endpoint / Team ID: {first_team_id}",
            method="GET",
            url=f"/api/v1/unified/teams/{first_team_id}/players?only_current=true&limit=30"
        )
    else:
        print_line()
        print("Takım bulunamadı. Team players endpoint örneklenemedi.")

    print_endpoint_result(
        title="11) Unified import logs endpoint",
        method="GET",
        url="/api/v1/unified/import-logs?limit=10"
    )

    print_line()
    print("✅ Unified Football Data FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_routes()