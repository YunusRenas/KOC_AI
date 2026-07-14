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

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "season_distribution" in data:
        print("Season distribution sample:", data.get("season_distribution", [])[:5])

    if "competition_distribution" in data:
        print("Competition distribution sample:", data.get("competition_distribution", [])[:5])

    if "latest_logs" in data:
        print("Latest logs sample:", data.get("latest_logs", [])[:3])

    if "count" in data:
        print("Count:", data.get("count"))

    if "data" in data:
        print("Sample data:", data.get("data", [])[:5])

    return data


def get_first_player_id_from_top_goals():
    response = client.get("/api/v1/unified/transfermarkt/appearances/top-goals?limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    players = data.get("data", [])

    if not players:
        return None

    return players[0].get("player_id")


def test_transfermarkt_appearances_routes():
    print("🔍 Transfermarkt appearances FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Appearances health endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/appearances/health"
    )

    print_endpoint_result(
        title="2) Appearances pilot import endpoint",
        method="POST",
        url="/api/v1/unified/transfermarkt/appearances/import?max_rows=5000"
    )

    print_endpoint_result(
        title="3) Appearances summary endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/appearances/summary"
    )

    print_endpoint_result(
        title="4) Top goal players endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/appearances/top-goals?limit=10"
    )

    print_endpoint_result(
        title="5) Top assist players endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/appearances/top-assists?limit=10"
    )

    print_endpoint_result(
        title="6) Top minutes players endpoint",
        method="GET",
        url="/api/v1/unified/transfermarkt/appearances/top-minutes?limit=10"
    )

    first_player_id = get_first_player_id_from_top_goals()

    if first_player_id:
        print_endpoint_result(
            title=f"7) Player season stats endpoint / Player ID: {first_player_id}",
            method="GET",
            url=f"/api/v1/unified/transfermarkt/appearances/player/{first_player_id}?limit=10"
        )
    else:
        print_line()
        print("Oyuncu bulunamadı. Player season stats endpoint örneklenemedi.")

    print_line()
    print("✅ Transfermarkt appearances FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_transfermarkt_appearances_routes()