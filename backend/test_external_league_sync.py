from db import get_connection
from external_api_config import ExternalApiConfig
from external_league_sync_service import ExternalLeagueSyncService


def print_line():
    print("-" * 70)


def show_latest_leagues(limit=10):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_league_id,
                league_name,
                country,
                season,
                league_type,
                updated_at
            FROM external_leagues
            WHERE provider_name = %s
            ORDER BY updated_at DESC
            LIMIT %s;
            """,
            (
                ExternalApiConfig.PROVIDER_NAME,
                limit
            )
        )

        rows = cursor.fetchall()

        print("\nVeritabanındaki son lig kayıtları:")

        if not rows:
            print("Henüz external_leagues içinde kayıt yok.")
            return

        for row in rows:
            external_league_id, league_name, country, season, league_type, updated_at = row

            print(
                f"- {league_name} | id: {external_league_id} | "
                f"ülke: {country} | sezon: {season} | tip: {league_type}"
            )

    except Exception as error:
        print("Lig kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_latest_sync_jobs(limit=5):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                sync_type,
                sync_status,
                season,
                inserted_count,
                updated_count,
                error_message,
                started_at,
                finished_at
            FROM external_sync_jobs
            WHERE provider_name = %s
            ORDER BY id DESC
            LIMIT %s;
            """,
            (
                ExternalApiConfig.PROVIDER_NAME,
                limit
            )
        )

        rows = cursor.fetchall()

        print("\nSon sync job kayıtları:")

        if not rows:
            print("Henüz external_sync_jobs içinde kayıt yok.")
            return

        for row in rows:
            (
                job_id,
                sync_type,
                sync_status,
                season,
                inserted_count,
                updated_count,
                error_message,
                started_at,
                finished_at
            ) = row

            print(
                f"- job_id: {job_id} | type: {sync_type} | status: {sync_status} | "
                f"season: {season} | inserted: {inserted_count} | updated: {updated_count}"
            )

            if error_message:
                print(f"  hata: {error_message}")

    except Exception as error:
        print("Sync job kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_external_league_sync():
    print("🔍 External league sync testi başlıyor...\n")

    config = ExternalApiConfig.summary()

    print("Ayarlar:")
    print(f"Provider: {config['provider_name']}")
    print(f"Base URL: {config['base_url']}")
    print(f"API Key: {config['api_key']}")
    print(f"API Key var mı?: {config['has_api_key']}")
    print(f"Varsayılan ülke: {config['default_country']}")
    print(f"Varsayılan sezon: {config['default_season']}")
    print_line()

    if not ExternalApiConfig.has_api_key():
        print("⚠️ API key yok. Canlı lig senkronizasyonu atlandı.")
        print("✅ League sync service dosyası import edildi.")
        print("✅ Veritabanı kontrol fonksiyonları hazır.")
        print("✅ API key girince bu test ligleri external_leagues tablosuna kaydedecek.")
        print_line()

        show_latest_leagues()
        show_latest_sync_jobs()
        return

    service = ExternalLeagueSyncService()

    result = service.sync_leagues(
        country=ExternalApiConfig.DEFAULT_COUNTRY,
        season=ExternalApiConfig.DEFAULT_SEASON
    )

    print("Sync sonucu:")
    print(result)
    print_line()

    if result.get("ok"):
        print("✅ Lig senkronizasyonu başarılı.")
    else:
        print("❌ Lig senkronizasyonu başarısız.")
        print(result.get("error"))

    print_line()
    show_latest_leagues()
    print_line()
    show_latest_sync_jobs()


if __name__ == "__main__":
    test_external_league_sync()