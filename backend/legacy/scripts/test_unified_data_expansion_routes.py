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

    if "profiles" in data:
        print("Profiles:", data.get("profiles"))

    if "table_counts" in data:
        print("Table counts:", data.get("table_counts"))

    if "performance_summary" in data:
        print("Performance summary:", data.get("performance_summary"))

    if "duration_seconds" in data:
        print("Duration seconds:", data.get("duration_seconds"))

    if "core_result" in data:
        print("Core result:", data.get("core_result"))

    if "appearances_result" in data:
        print("Appearances result:", data.get("appearances_result"))

    return data


def test_unified_data_expansion_routes():
    print("🔍 Unified Data Expansion FastAPI route testi başlıyor...")

    print_endpoint_result(
        title="1) Data expansion health endpoint",
        method="GET",
        url="/api/v1/unified/data-expansion/health"
    )

    print_endpoint_result(
        title="2) Data expansion summary endpoint",
        method="GET",
        url="/api/v1/unified/data-expansion/summary"
    )

    print_endpoint_result(
        title="3) Data expansion pilot profile endpoint",
        method="POST",
        url="/api/v1/unified/data-expansion/run?profile=pilot"
    )

    print_endpoint_result(
        title="4) Data expansion summary endpoint / after pilot",
        method="GET",
        url="/api/v1/unified/data-expansion/summary"
    )

    print_line()
    print("✅ Unified Data Expansion FastAPI route testi tamamlandı.")


if __name__ == "__main__":
    test_unified_data_expansion_routes()