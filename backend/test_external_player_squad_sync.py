from db import get_connection
from external_api_config import ExternalApiConfig
from external_player_squad_sync_service import ExternalPlayerSquadSyncService


def print_line():
    print("-" * 70)


def show_latest_players(limit=20):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_player_id,
                player_name,
                age,
                primary_position,
                updated_at
            FROM external_players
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

        print("\nVeritabanındaki son oyuncular:")

        if not rows:
            print("Henüz external_players içinde kayıt yok.")
            return

        for row in rows:
            external_player_id, player_name, age, primary_position, updated_at = row

            print(
                f"- {player_name} | id: {external_player_id} | "
                f"yaş: {age} | pozisyon: {primary_position}"
            )

    except Exception as error:
        print("Oyuncu kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_latest_memberships(limit=20):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_team_id,
                team_name,
                external_player_id,
                player_name,
                squad_number,
                squad_position,
                season,
                updated_at
            FROM external_player_team_memberships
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

        print("\nVeritabanındaki son oyuncu-takım ilişkileri:")

        if not rows:
            print("Henüz external_player_team_memberships içinde kayıt yok.")
            return

        for row in rows:
            (
                external_team_id,
                team_name,
                external_player_id,
                player_name,
                squad_number,
                squad_position,
                season,
                updated_at
            ) = row

            print(
                f"- {player_name} | takım: {team_name} ({external_team_id}) | "
                f"no: {squad_number} | pozisyon: {squad_position} | sezon: {season}"
            )

    except Exception as error:
        print("Oyuncu-takım ilişkileri okunurken hata oluştu:")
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
                target_team_id,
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
                target_team_id,
                season,
                inserted_count,
                updated_count,
                error_message,
                started_at,
                finished_at
            ) = row

            print(
                f"- job_id: {job_id} | type: {sync_type} | status: {sync_status} | "
                f"team: {target_team_id} | season: {season} | "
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


def test_external_player_squad_sync():
    print("🔍 External player squad sync testi başlıyor...\n")

    config = ExternalApiConfig.summary()

    print("Ayarlar:")
    print(f"Provider: {config['provider_name']}")
    print(f"Base URL: {config['base_url']}")
    print(f"API Key: {config['api_key']}")
    print(f"API Key var mı?: {config['has_api_key']}")
    print(f"Varsayılan sezon: {config['default_season']}")
    print_line()

    if not ExternalApiConfig.has_api_key():
        print("⚠️ API key yok. Canlı kadro senkronizasyonu atlandı.")
        print("✅ Player squad sync service dosyası import edildi.")
        print("✅ Veritabanı kontrol fonksiyonları hazır.")
        print("✅ API key girince bu test takım kadrosunu external_players tablosuna kaydedecek.")
        print_line()

        show_latest_players()
        print_line()
        show_latest_memberships()
        print_line()
        show_latest_sync_jobs()
        return

    service = ExternalPlayerSquadSyncService()

    result = service.sync_team_squad()

    print("Sync sonucu:")
    print(result)
    print_line()

    if result.get("ok"):
        print("✅ Kadro / oyuncu senkronizasyonu başarılı.")
    else:
        print("❌ Kadro / oyuncu senkronizasyonu başarısız.")
        print(result.get("error"))

    print_line()
    show_latest_players()
    print_line()
    show_latest_memberships()
    print_line()
    show_latest_sync_jobs()


if __name__ == "__main__":
    test_external_player_squad_sync()