from db import get_connection
from data_provider_config import DataProviderConfig
from providers.provider_registry import provider_architecture_summary


def print_line():
    print("-" * 80)


def show_database_providers():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                provider_name,
                base_url,
                is_active,
                description,
                updated_at
            FROM external_data_sources
            ORDER BY provider_name;
            """
        )

        rows = cursor.fetchall()

        print("\nVeritabanındaki provider kayıtları:")

        if not rows:
            print("Henüz provider kaydı yok.")
            return

        for row in rows:
            provider_name, base_url, is_active, description, updated_at = row

            print(
                f"- {provider_name} | active: {is_active} | "
                f"base_url: {base_url}"
            )

    except Exception as error:
        print("Provider kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_provider_architecture():
    print("🔍 Provider bağımsız veri mimarisi testi başlıyor...\n")

    config = DataProviderConfig.summary()

    print("Genel ayarlar:")
    print(f"Mod: {config['data_provider_mode']}")
    print(f"Ana provider: {config['primary_provider']}")
    print(f"Yedek provider: {config['fallback_provider']}")
    print(f"CSV fallback: {config['csv_fallback_enabled']}")
    print(f"Varsayılan ülke: {config['default_country']}")
    print(f"Varsayılan lig id: {config['default_league_id']}")
    print(f"Güncel sezon: {config['default_current_season']}")
    print(f"Historical sezonlar: {config['historical_seasons'][0]} - {config['historical_seasons'][-1]}")

    print_line()

    print("Provider durumları:")
    for provider_name, info in config["providers"].items():
        print(
            f"- {provider_name} | "
            f"configured: {info['configured']} | "
            f"base_url: {info['base_url']} | "
            f"token: {info['token']}"
        )

    print_line()

    summary = provider_architecture_summary()

    print("Mimari özeti:")
    print(f"Mode: {summary['mode']}")
    print(f"Primary: {summary['primary_provider']}")
    print(f"Fallback: {summary['fallback_provider']}")
    print(f"CSV fallback enabled: {summary['csv_fallback_enabled']}")

    print("\nProvider sırası:")
    for provider in summary["providers"]:
        print(
            f"- priority {provider['priority']}: "
            f"{provider['provider_name']} "
            f"({provider['provider_type']}) "
            f"| configured: {provider['configured']}"
        )

    print_line()

    show_database_providers()

    print_line()
    print("✅ Provider mimarisi testi tamamlandı.")


if __name__ == "__main__":
    test_provider_architecture()