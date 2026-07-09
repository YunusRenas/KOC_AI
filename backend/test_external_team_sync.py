from db import get_connection
from external_api_config import ExternalApiConfig
from external_team_sync_service import ExternalTeamSyncService


def print_line():
    print("-" * 70)


def show_latest_teams(limit=20):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_team_id,
                team_name,
                country,
                city,
                founded_year,
                venue_name,
                updated_at
            FROM external_teams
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

        print("\nVeritabanındaki son takım kayıtları:")

        if not rows:
            print("Henüz external_teams içinde kayıt yok.")
            return

        for row in rows:
            (
                external_team_id,
                team_name,
                country,
                city,
                founded_year,
                venue_name,
                updated_at
            ) = row

            print(
                f"- {team_name} | id: {external_team_id} | "
                f"ülke: {country} | şehir: {city} | kuruluş: {founded_year} | stat: {venue_name}"
            )

    except Exception as error:
        print("Takım kayıtları okunurken hata oluştu:")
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
                target_league_id,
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
                target_league_id,
                season,
                inserted_count,
                updated_count,
                error_message,
                started_at,
                finished_at
            ) = row

            print(
                f"- job_id: {job_id} | type: {sync_type} | status: {sync_status} | "
                f"league: {target_league_id} | season: {season} | "
                f"inserted: {inserted_count} | updated: {updated_count}"
            )

            if error_message:
                print(f"  hata: {error_message}")

    except Exception as error:
        print("Sync job kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_external_team_sync():
    print("🔍 External team sync testi başlıyor...\n")

    config = ExternalApiConfig.summary()

    print("Ayarlar:")
    print(f"Provider: {config['provider_name']}")
    print(f"Base URL: {config['base_url']}")
    print(f"API Key: {config['api_key']}")
    print(f"API Key var mı?: {config['has_api_key']}")
    print(f"Varsayılan lig id: {config['default_league_id']}")
    print(f"Varsayılan sezon: {config['default_season']}")
    print_line()

    if not ExternalApiConfig.has_api_key():
        print("⚠️ API key yok. Canlı takım senkronizasyonu atlandı.")
        print("✅ Team sync service dosyası import edildi.")
        print("✅ Veritabanı kontrol fonksiyonları hazır.")
        print("✅ API key girince bu test takımları external_teams tablosuna kaydedecek.")
        print_line()

        show_latest_teams()
        show_latest_sync_jobs()
        return

    service = ExternalTeamSyncService()

    result = service.sync_teams(
        league_id=ExternalApiConfig.DEFAULT_LEAGUE_ID,
        season=ExternalApiConfig.DEFAULT_SEASON
    )

    print("Sync sonucu:")
    print(result)
    print_line()

    if result.get("ok"):
        print("✅ Takım senkronizasyonu başarılı.")
    else:
        print("❌ Takım senkronizasyonu başarısız.")
        print(result.get("error"))

    print_line()
    show_latest_teams()
    print_line()
    show_latest_sync_jobs()


if __name__ == "__main__":
    test_external_team_sync()