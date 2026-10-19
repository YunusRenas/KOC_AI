from db import get_connection
from unified_sportmonks_bridge_service import UnifiedSportmonksBridgeService


def print_line():
    print("-" * 80)


def get_count(cursor, table_name):
    cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
    return cursor.fetchone()[0]


def show_unified_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_line()
        print("Unified tablo sayıları")
        print_line()

        tables = [
            "unified_data_sources",
            "unified_countries",
            "unified_competitions",
            "unified_teams",
            "unified_players",
            "unified_external_mappings",
            "unified_player_team_history",
            "unified_import_logs"
        ]

        for table_name in tables:
            print(f"{table_name}: {get_count(cursor, table_name)}")

    except Exception as error:
        print("Unified tablo sayıları okunurken hata oluştu:")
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
                p.id,
                p.player_name,
                p.date_of_birth,
                p.height,
                p.weight,
                p.primary_position,
                p.detailed_position,
                p.data_quality_level
            FROM unified_players p
            ORDER BY p.player_name
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek unified oyuncular")
        print_line()

        if not rows:
            print("Unified oyuncu bulunamadı.")
            return

        for row in rows:
            (
                player_id,
                player_name,
                date_of_birth,
                height,
                weight,
                primary_position,
                detailed_position,
                data_quality_level
            ) = row

            print(
                f"- {player_id} | {player_name} | "
                f"Doğum: {date_of_birth} | "
                f"Boy: {height} | Kilo: {weight} | "
                f"Pozisyon: {primary_position} / {detailed_position} | "
                f"Kalite: {data_quality_level}"
            )

    except Exception as error:
        print("Örnek unified oyuncular okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_player_team_history():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                p.player_name,
                t.team_name,
                h.jersey_number,
                h.start_date,
                h.end_date,
                h.is_current
            FROM unified_player_team_history h
            JOIN unified_players p
                ON p.id = h.player_id
            JOIN unified_teams t
                ON t.id = h.team_id
            ORDER BY t.team_name, p.player_name
            LIMIT 15;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek unified oyuncu-takım geçmişi")
        print_line()

        if not rows:
            print("Unified oyuncu-takım geçmişi bulunamadı.")
            return

        for row in rows:
            (
                player_name,
                team_name,
                jersey_number,
                start_date,
                end_date,
                is_current
            ) = row

            print(
                f"- {player_name} | {team_name} | "
                f"No: {jersey_number} | "
                f"{start_date} → {end_date} | "
                f"Güncel: {is_current}"
            )

    except Exception as error:
        print("Örnek unified oyuncu-takım geçmişi okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_source_mappings():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                entity_type,
                COUNT(*)
            FROM unified_external_mappings
            GROUP BY entity_type
            ORDER BY entity_type;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("External mapping özeti")
        print_line()

        if not rows:
            print("Mapping bulunamadı.")
            return

        for row in rows:
            entity_type, count = row
            print(f"- {entity_type}: {count}")

    except Exception as error:
        print("Mapping özeti okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_unified_sportmonks_bridge():
    print("🔍 Sportmonks cache → unified bridge testi başlıyor...")

    service = UnifiedSportmonksBridgeService()
    result = service.import_sportmonks_cache_to_unified()

    print_line()
    print("Bridge sonucu")
    print_line()
    print(result)

    show_unified_counts()
    show_source_mappings()
    show_sample_players()
    show_sample_player_team_history()

    print_line()

    if result["ok"]:
        print("✅ Sportmonks cache verisi unified tablolara başarıyla aktarıldı.")
    else:
        print("⚠️ Bridge işlemi başarısız oldu. Mesaj:")
        print(result["message"])


if __name__ == "__main__":
    test_unified_sportmonks_bridge()