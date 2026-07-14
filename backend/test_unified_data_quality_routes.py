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

    important_keys = [
        "total_players",
        "missing_birth_date",
        "valid_birth_date",
        "invalid_birth_date",
        "players_with_age",
        "players_without_age",
        "min_age",
        "max_age",
        "checked",
        "updated",
        "skipped"
    ]

    for key in important_keys:
        if key in data:
            print(f"{key}:", data.get(key))

    if "sample_problem_rows" in data:
        print("Sample problem rows:", data.get("sample_problem_rows", [])[:5])

    if "sample_updates" in data:
        print("Sample updates:", data.get("sample_updates", [])[:5])

    if "age_distribution" in data:
        print("Age distribution:", data.get("age_distribution", []))

    if "birth_date_report" in data:
        print("Birth date report:", data.get("birth_date_report"))

    if "age_coverage_report" in data:
        print("Age coverage report:", data.get("age_coverage_report"))

    return data


def test_unified_data_quality_routes():
    print("🔍 Unified Data Quality FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Data quality health endpoint",
        method="GET",
        url="/api/v1/unified/data-quality/health"
    )

    print_endpoint_result(
        title="2) Birth date report endpoint",
        method="GET",
        url="/api/v1/unified/data-quality/birth-date-report"
    )

    print_endpoint_result(
        title="3) Age coverage endpoint",
        method="GET",
        url="/api/v1/unified/data-quality/age-coverage"
    )

    print_endpoint_result(
        title="4) Repair birth dates endpoint / limited",
        method="POST",
        url="/api/v1/unified/data-quality/repair-birth-dates?source_code=TRANSFERMARKT_KAGGLE&limit=1000"
    )

    print_endpoint_result(
        title="5) Full data quality report endpoint",
        method="GET",
        url="/api/v1/unified/data-quality/full-report"
    )

    print_line()
    print("✅ Unified Data Quality FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_data_quality_routes()