from fastapi.testclient import TestClient

from api import app


client = TestClient(app)


def print_line():
    print("-" * 100)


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

    if "profile" in data:
        profile = data.get("profile") or {}
        print("Player:", profile.get("player_name"))
        print("Team:", profile.get("current_team_name"))
        print("Position:", profile.get("primary_position"), "/", profile.get("detailed_position"))
        print("Scout score:", profile.get("scout_score"))

    if "performance_summary" in data:
        print("Performance summary:", data.get("performance_summary"))

    if "strengths" in data:
        print("Strengths:", data.get("strengths"))

    if "risks" in data:
        print("Risks:", data.get("risks"))

    if "decision" in data:
        print("Decision:", data.get("decision"))

    return data


def get_first_report_player_id():
    response = client.get("/api/v1/unified/player-report/search?limit=10")

    if response.status_code != 200:
        return None

    data = response.json()
    players = data.get("data", [])

    if not players:
        return None

    return players[0].get("id")


def test_unified_player_report_routes():
    print("🔍 Unified Player Scout Report FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Player report health endpoint",
        method="GET",
        url="/api/v1/unified/player-report/health"
    )

    print_endpoint_result(
        title="2) Player report search endpoint / genel",
        method="GET",
        url="/api/v1/unified/player-report/search?limit=10"
    )

    print_endpoint_result(
        title="3) Player report search endpoint / keyword Eto",
        method="GET",
        url="/api/v1/unified/player-report/search?keyword=Eto&limit=10"
    )

    player_id = get_first_report_player_id()

    if not player_id:
        print_line()
        print("Rapor üretmek için oyuncu bulunamadı.")
        print("✅ Unified Player Scout Report FastAPI route testi tamamlandı.")
        return

    print_endpoint_result(
        title=f"4) Player scout report endpoint / Player ID: {player_id}",
        method="GET",
        url=f"/api/v1/unified/player-report/{player_id}"
    )

    print_line()
    print("✅ Unified Player Scout Report FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_player_report_routes()