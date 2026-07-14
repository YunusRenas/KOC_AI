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

    if "data" in data:
        print("Sample data:", data.get("data", [])[:5])

    if "player" in data:
        print("Player:", data.get("player"))

    if "player_1" in data:
        print("Player 1:", data.get("player_1"))

    if "player_2" in data:
        print("Player 2:", data.get("player_2"))

    if "comparison" in data:
        print("Comparison:", data.get("comparison"))

    if "notes" in data:
        print("Notes:", data.get("notes"))

    return data


def get_two_candidate_ids():
    response = client.get("/api/v1/unified/compare/candidates?limit=10")

    if response.status_code != 200:
        return None, None

    data = response.json()
    players = data.get("data", [])

    if len(players) < 2:
        return None, None

    return players[0].get("id"), players[1].get("id")


def test_unified_player_compare_routes():
    print("🔍 Unified Player Compare FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Compare health endpoint",
        method="GET",
        url="/api/v1/unified/compare/health"
    )

    candidates = print_endpoint_result(
        title="2) Compare candidates endpoint / genel",
        method="GET",
        url="/api/v1/unified/compare/candidates?limit=10"
    )

    print_endpoint_result(
        title="3) Compare candidates endpoint / keyword Arda",
        method="GET",
        url="/api/v1/unified/compare/candidates?keyword=Arda&limit=10"
    )

    player_1_id, player_2_id = get_two_candidate_ids()

    if not player_1_id or not player_2_id:
        print_line()
        print("Karşılaştırma için en az 2 oyuncu bulunamadı.")
        print("✅ Unified Player Compare FastAPI route testi tamamlandı.")
        return

    print_endpoint_result(
        title=f"4) Compare profile endpoint / Player ID: {player_1_id}",
        method="GET",
        url=f"/api/v1/unified/compare/profile/{player_1_id}"
    )

    print_endpoint_result(
        title=f"5) Compare profile endpoint / Player ID: {player_2_id}",
        method="GET",
        url=f"/api/v1/unified/compare/profile/{player_2_id}"
    )

    print_endpoint_result(
        title=f"6) Compare two players endpoint / {player_1_id} vs {player_2_id}",
        method="GET",
        url=f"/api/v1/unified/compare/compare?player_1_id={player_1_id}&player_2_id={player_2_id}"
    )

    print_line()
    print("✅ Unified Player Compare FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_player_compare_routes()