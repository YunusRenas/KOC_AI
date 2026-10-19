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
        return None

    print("OK:", data.get("ok"))
    print("Message:", data.get("message"))

    if "count" in data:
        print("Count:", data.get("count"))

    if "summary" in data:
        print("Summary:", data.get("summary"))

    if "data" in data:
        sample = data.get("data", [])[:3]
        print("Sample data:", sample)

    if "player" in data:
        print("Player:", data.get("player"))

    if "squads" in data:
        print("Squads sample:", data.get("squads", [])[:3])

    if "result" in data:
        print("Result:", data.get("result"))

    return data


def get_first_player_id():
    response = client.get("/sportmonks/cache/players?limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    players = data.get("data", [])

    if not players:
        return None

    return players[0].get("external_player_id")


def get_first_team_id_with_squad():
    response = client.get("/sportmonks/cache/squads?limit=1")

    if response.status_code != 200:
        return None

    data = response.json()
    squads = data.get("data", [])

    if not squads:
        return None

    return squads[0].get("external_team_id")


def test_sportmonks_player_cache_routes():
    print("🔍 Sportmonks oyuncu/kadro FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Oyuncu/kadro summary endpoint",
        method="GET",
        url="/sportmonks/cache/players/summary"
    )

    print_endpoint_result(
        title="2) Oyuncu listesi endpoint",
        method="GET",
        url="/sportmonks/cache/players?limit=10"
    )

    print_endpoint_result(
        title="3) Oyuncu arama endpoint",
        method="GET",
        url="/sportmonks/cache/players/search?keyword=a&limit=10"
    )

    print_endpoint_result(
        title="4) Kadro listesi endpoint",
        method="GET",
        url="/sportmonks/cache/squads?limit=10"
    )

    first_team_id = get_first_team_id_with_squad()

    if first_team_id:
        print_endpoint_result(
            title=f"5) Takıma göre kadro endpoint / Team ID: {first_team_id}",
            method="GET",
            url=f"/sportmonks/cache/squads/team/{first_team_id}?limit=20"
        )
    else:
        print_line()
        print("Takım kadro kaydı bulunamadı. Bu endpoint örneklenemedi.")

    first_player_id = get_first_player_id()

    if first_player_id:
        print_endpoint_result(
            title=f"6) Oyuncu detay endpoint / Player ID: {first_player_id}",
            method="GET",
            url=f"/sportmonks/cache/players/{first_player_id}"
        )
    else:
        print_line()
        print("Oyuncu kaydı bulunamadı. Oyuncu detay endpoint örneklenemedi.")

    print_line()
    print("✅ Sportmonks oyuncu/kadro FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_sportmonks_player_cache_routes()