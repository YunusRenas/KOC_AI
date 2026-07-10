from db import get_connection
from sportmonks_cache_schema_setup import setup_sportmonks_cache_schema
from sportmonks_cache_sync_service import SportmonksCacheSyncService


def print_line():
    print("-" * 80)


def show_cached_leagues():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_league_id,
                league_name,
                country_name,
                last_synced_at
            FROM sportmonks_cached_leagues
            ORDER BY league_name
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Cache lig örnekleri")
        print_line()

        if not rows:
            print("Lig cache boş.")
            return

        for row in rows:
            external_league_id, league_name, country_name, last_synced_at = row
            print(f"- {external_league_id} | {league_name} | {country_name} | {last_synced_at}")

    except Exception as error:
        print("Lig cache okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_cached_teams():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_team_id,
                team_name,
                short_code,
                country_name,
                last_synced_at
            FROM sportmonks_cached_teams
            ORDER BY team_name
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Cache takım örnekleri")
        print_line()

        if not rows:
            print("Takım cache boş.")
            return

        for row in rows:
            external_team_id, team_name, short_code, country_name, last_synced_at = row
            print(f"- {external_team_id} | {team_name} | {short_code} | {country_name} | {last_synced_at}")

    except Exception as error:
        print("Takım cache okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sync_logs():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                sync_type,
                status,
                records_found,
                records_inserted_or_updated,
                error_message,
                started_at,
                finished_at
            FROM sportmonks_cache_sync_logs
            ORDER BY id DESC
            LIMIT 5;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Son sync logları")
        print_line()

        if not rows:
            print("Sync log yok.")
            return

        for row in rows:
            sync_type, status, records_found, records_inserted_or_updated, error_message, started_at, finished_at = row
            print(
                f"- {sync_type} | {status} | "
                f"found: {records_found} | saved: {records_inserted_or_updated} | "
                f"error: {error_message} | start: {started_at} | finish: {finished_at}"
            )

    except Exception as error:
        print("Sync log okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_sportmonks_cache_sync():
    print("🔍 Sportmonks PostgreSQL cache sync testi başlıyor...")

    print_line()
    print("1) Cache tabloları hazırlanıyor")
    print_line()

    setup_sportmonks_cache_schema()

    print_line()
    print("2) Sportmonks verisi PostgreSQL cache'e yazılıyor")
    print_line()

    service = SportmonksCacheSyncService()
    result = service.sync_all()

    print("Genel OK:", result["ok"])
    print("Lig sonucu:", result["leagues"])
    print("Takım sonucu:", result["teams"])

    show_cached_leagues()
    show_cached_teams()
    show_sync_logs()

    print_line()

    if result["ok"]:
        print("✅ Sportmonks free veri PostgreSQL cache sistemine yazıldı.")
    else:
        print("⚠️ Sync tamamlanamadı. Yukarıdaki hata mesajını kontrol et.")


if __name__ == "__main__":
    test_sportmonks_cache_sync()