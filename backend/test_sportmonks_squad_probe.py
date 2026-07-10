from providers.sportmonks_provider import SportmonksFootballProvider
from sportmonks_cache_query_service import SportmonksCacheQueryService


def print_line():
    print("-" * 80)


def short_text(value, max_length=250):
    value = str(value)

    if len(value) <= max_length:
        return value

    return value[:max_length] + "..."


def get_cached_team_examples(limit=3):
    service = SportmonksCacheQueryService()
    result = service.get_teams(limit=limit)

    if not result["ok"]:
        print("Takım cache okunamadı:")
        print(result["message"])
        return []

    return result["data"]


def find_interesting_keys(value, path="root", depth=0, results=None):
    if results is None:
        results = []

    if depth > 4:
        return results

    if isinstance(value, dict):
        for key, child_value in value.items():
            lower_key = str(key).lower()

            if (
                "player" in lower_key
                or "squad" in lower_key
                or "participant" in lower_key
                or "position" in lower_key
                or "team" in lower_key
            ):
                results.append(f"{path}.{key}")

            find_interesting_keys(
                child_value,
                path=f"{path}.{key}",
                depth=depth + 1,
                results=results
            )

    elif isinstance(value, list):
        for index, item in enumerate(value[:3]):
            find_interesting_keys(
                item,
                path=f"{path}[{index}]",
                depth=depth + 1,
                results=results
            )

    return results


def print_response_summary(title, raw_result):
    print_line()
    print(title)
    print_line()

    print("OK:", raw_result.get("ok"))
    print("Error:", raw_result.get("error"))

    data = raw_result.get("data", [])
    raw_response = raw_result.get("raw_response", {})

    print("Data count:", len(data))

    if raw_response:
        print("Raw response keys:", list(raw_response.keys()))

        message = raw_response.get("message")
        if message:
            print("Message:", message)

        errors = raw_response.get("errors")
        if errors:
            print("Errors:", errors)

    if data:
        first_item = data[0]

        if isinstance(first_item, dict):
            print("First item keys:", list(first_item.keys()))
            print("First item preview:", short_text(first_item))

            interesting_paths = find_interesting_keys(first_item)

            if interesting_paths:
                print("Oyuncu/kadro ile ilgili görünen alanlar:")
                for path in interesting_paths[:20]:
                    print("-", path)
            else:
                print("Oyuncu/kadro ile ilgili belirgin alan bulunamadı.")
        else:
            print("First item:", short_text(first_item))


def test_sportmonks_squad_probe():
    print("🔍 Sportmonks squad/player erişim testi başlıyor...")

    provider = SportmonksFootballProvider()

    if not provider.is_configured():
        print("⚠️ Sportmonks token yok. Test yapılamadı.")
        return

    teams = get_cached_team_examples(limit=3)

    if not teams:
        print("⚠️ Cache içinde takım yok.")
        print("Önce şunu çalıştır:")
        print("python test_sportmonks_cache_sync.py")
        return

    print_line()
    print("Test edilecek takımlar")
    print_line()

    for team in teams:
        print(
            f"- {team['external_team_id']} | "
            f"{team['team_name']} | "
            f"{team['country_name']}"
        )

    for team in teams:
        team_id = team["external_team_id"]
        team_name = team["team_name"]

        print_line()
        print(f"Takım testi: {team_name} / ID: {team_id}")
        print_line()

        candidate_requests = [
            {
                "title": "1) /teams/{team_id}?include=players",
                "endpoint": f"/teams/{team_id}",
                "params": {
                    "include": "players"
                }
            },
            {
                "title": "2) /squads/teams/{team_id}",
                "endpoint": f"/squads/teams/{team_id}",
                "params": {}
            },
            {
                "title": "3) /squads/teams/{team_id}?include=player",
                "endpoint": f"/squads/teams/{team_id}",
                "params": {
                    "include": "player"
                }
            }
        ]

        for request in candidate_requests:
            raw_result = provider.get_raw(
                endpoint=request["endpoint"],
                params=request["params"]
            )

            print_response_summary(
                title=request["title"],
                raw_result=raw_result
            )

    print_line()
    print("✅ Sportmonks squad/player erişim testi tamamlandı.")
    print("Bu çıktıdan sonra hangi endpoint oyuncu/kadro verisi veriyor netleşecek.")


if __name__ == "__main__":
    test_sportmonks_squad_probe()