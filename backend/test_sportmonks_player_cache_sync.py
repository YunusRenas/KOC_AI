from db import get_connection
from sportmonks_cache_schema_setup import setup_sportmonks_cache_schema
from sportmonks_player_cache_schema_setup import setup_sportmonks_player_cache_schema
from sportmonks_player_cache_sync_service import SportmonksPlayerCacheSyncService


def print_line():
    print("-" * 80)


def show_player_cache_summary():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_players;")
        player_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_squads;")
        squad_count = cursor.fetchone()[0]

        print_line()
        print("Oyuncu/kadro cache özeti")
        print_line()
        print("Oyuncu sayısı:", player_count)
        print("Kadro kaydı sayısı:", squad_count)

    except Exception as error:
        print("Oyuncu/kadro cache özeti okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_players():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                external_player_id,
                player_name,
                display_name,
                common_name,
                position_id,
                detailed_position_id
            FROM sportmonks_cached_players
            ORDER BY player_name
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek oyuncular")
        print_line()

        if not rows:
            print("Oyuncu cache boş.")
            return

        for row in rows:
            external_player_id, player_name, display_name, common_name, position_id, detailed_position_id = row

            print(
                f"- {external_player_id} | "
                f"name: {player_name} | "
                f"display: {display_name} | "
                f"common: {common_name} | "
                f"position: {position_id} | "
                f"detailed: {detailed_position_id}"
            )

    except Exception as error:
        print("Örnek oyuncular okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_squads():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                s.external_squad_id,
                s.external_team_id,
                t.team_name,
                s.external_player_id,
                p.player_name,
                s.jersey_number,
                s.captain,
                s.start_date,
                s.end_date
            FROM sportmonks_cached_squads s
            LEFT JOIN sportmonks_cached_teams t
                ON t.external_team_id = s.external_team_id
            LEFT JOIN sportmonks_cached_players p
                ON p.external_player_id = s.external_player_id
            ORDER BY t.team_name, p.player_name
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek kadro kayıtları")
        print_line()

        if not rows:
            print("Kadro cache boş.")
            return

        for row in rows:
            (
                external_squad_id,
                external_team_id,
                team_name,
                external_player_id,
                player_name,
                jersey_number,
                captain,
                start_date,
                end_date
            ) = row

            print(
                f"- squad: {external_squad_id} | "
                f"team: {team_name} ({external_team_id}) | "
                f"player: {player_name} ({external_player_id}) | "
                f"no: {jersey_number} | "
                f"captain: {captain} | "
                f"{start_date} - {end_date}"
            )

    except Exception as error:
        print("Örnek kadro kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_sportmonks_player_cache_sync():
    print("🔍 Sportmonks oyuncu/kadro cache sync testi başlıyor...")

    print_line()
    print("1) Gerekli tablolar hazırlanıyor")
    print_line()

    setup_sportmonks_cache_schema()
    setup_sportmonks_player_cache_schema()

    print_line()
    print("2) Oyuncu/kadro verisi Sportmonks'tan çekilip PostgreSQL'e yazılıyor")
    print_line()

    service = SportmonksPlayerCacheSyncService()
    result = service.sync_cached_teams_squads(team_limit=3)

    print("Sonuç:")
    print(result)

    show_player_cache_summary()
    show_sample_players()
    show_sample_squads()

    print_line()

    if result["ok"]:
        print("✅ Sportmonks oyuncu/kadro verisi PostgreSQL cache sistemine yazıldı.")
    else:
        print("⚠️ Oyuncu/kadro sync tamamlanamadı. Yukarıdaki mesajı kontrol et.")


if __name__ == "__main__":
    test_sportmonks_player_cache_sync()