from data_provider_config import DataProviderConfig
from providers.sportmonks_provider import SportmonksFootballProvider


def print_line():
    print("-" * 80)


def short_text(value, max_length=120):
    value = str(value)

    if len(value) <= max_length:
        return value

    return value[:max_length] + "..."


def extract_display_name(item):
    if not isinstance(item, dict):
        return str(item)

    possible_name_keys = [
        "name",
        "display_name",
        "common_name",
        "official_name",
        "short_code"
    ]

    for key in possible_name_keys:
        if key in item and item[key]:
            return item[key]

    return str(item)


def print_sample_data(title, data, limit=5):
    print_line()
    print(title)
    print_line()

    if not data:
        print("Kayıt gelmedi.")
        return

    for index, item in enumerate(data[:limit], start=1):
        if isinstance(item, dict):
            item_id = item.get("id", "id yok")
            name = extract_display_name(item)
            print(f"{index}) id: {item_id} | name: {short_text(name)}")
        else:
            print(f"{index}) {short_text(item)}")


def print_raw_error(result):
    print_line()
    print("Hata detayı")
    print_line()

    print("OK:", result.ok)
    print("Error:", result.error)

    if result.raw_response:
        print("Raw response keys:", list(result.raw_response.keys()))

        message = result.raw_response.get("message")
        if message:
            print("Message:", message)

        errors = result.raw_response.get("errors")
        if errors:
            print("Errors:", errors)

        subscription = result.raw_response.get("subscription")
        if subscription:
            print("Subscription bilgisi geldi.")

        rate_limit = result.raw_response.get("rate_limit")
        if rate_limit:
            print("Rate limit bilgisi geldi.")


def test_sportmonks_live_connection():
    print("🔍 Sportmonks canlı bağlantı testi başlıyor...")

    config = DataProviderConfig.summary()
    sportmonks_info = config["providers"]["SPORTMONKS"]

    print_line()
    print("Config kontrolü")
    print_line()
    print("Base URL:", sportmonks_info["base_url"])
    print("Token:", sportmonks_info["token"])
    print("Configured:", sportmonks_info["configured"])
    print("Primary provider:", config["primary_provider"])
    print("Fallback provider:", config["fallback_provider"])

    provider = SportmonksFootballProvider()

    print_line()
    print("Provider sınıf kontrolü")
    print_line()
    print("Provider name:", provider.provider_name)
    print("Provider configured:", provider.is_configured())

    if not provider.is_configured():
        print_line()
        print("⚠️ Sportmonks token bulunamadı veya geçersiz görünüyor.")
        print("Bu hata değil. Henüz token eklenmemiş demek.")
        print()
        print("Yapman gereken:")
        print("1. backend/.env dosyasını aç")
        print("2. SPORTMONKS_API_TOKEN= satırına gerçek tokenını ekle")
        print("3. Bu dosyayı tekrar çalıştır")
        print_line()
        print("✅ Token olmadan güvenli çıkış testi başarılı.")
        return

    print_line()
    print("1) Status testi")
    print_line()

    status_result = provider.status()

    print("OK:", status_result.ok)
    print("Error:", status_result.error)
    print("Data count:", len(status_result.data))

    if not status_result.ok:
        print_raw_error(status_result)
        print("❌ Status testi başarısız.")
        return

    print_sample_data("Status örnek veri", status_result.data)

    print_line()
    print("2) Leagues testi")
    print_line()

    leagues_result = provider.get_leagues()

    print("OK:", leagues_result.ok)
    print("Error:", leagues_result.error)
    print("Data count:", len(leagues_result.data))

    if not leagues_result.ok:
        print_raw_error(leagues_result)
        print("❌ Leagues testi başarısız.")
        return

    print_sample_data("Leagues örnek veri", leagues_result.data)

    print_line()
    print("3) Teams testi")
    print_line()

    teams_result = provider.get_teams()

    print("OK:", teams_result.ok)
    print("Error:", teams_result.error)
    print("Data count:", len(teams_result.data))

    if not teams_result.ok:
        print_raw_error(teams_result)
        print("❌ Teams testi başarısız.")
        return

    print_sample_data("Teams örnek veri", teams_result.data)

    print_line()
    print("✅ Sportmonks canlı bağlantı testi tamamlandı.")
    print("✅ Token okunuyor.")
    print("✅ Provider çalışıyor.")
    print("✅ En az temel endpointler cevap veriyor.")


if __name__ == "__main__":
    test_sportmonks_live_connection()