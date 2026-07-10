from db import get_connection
from data_provider_config import DataProviderConfig
from providers.provider_registry import list_provider_definitions


def seed_provider_sources():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        providers = list_provider_definitions()

        for provider in providers:
            cursor.execute(
                """
                INSERT INTO external_data_sources (
                    provider_name,
                    base_url,
                    is_active,
                    description,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (provider_name)
                DO UPDATE SET
                    base_url = EXCLUDED.base_url,
                    is_active = EXCLUDED.is_active,
                    description = EXCLUDED.description,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (
                    provider["provider_name"],
                    provider["base_url"],
                    True,
                    provider["description"]
                )
            )

        connection.commit()

        print("✅ Provider kayıtları external_data_sources tablosuna işlendi.")
        print(f"✅ Aktif mod: {DataProviderConfig.DATA_PROVIDER_MODE}")
        print(f"✅ Ana provider: {DataProviderConfig.PRIMARY_PROVIDER}")
        print(f"✅ Yedek provider: {DataProviderConfig.FALLBACK_PROVIDER}")

        print("\nKayıt edilen providerlar:")
        for provider in providers:
            print(
                f"- {provider['provider_name']} | "
                f"type: {provider['provider_type']} | "
                f"configured: {provider['configured']}"
            )

    except Exception as error:
        if connection:
            connection.rollback()

        print("❌ Provider seed sırasında hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    seed_provider_sources()