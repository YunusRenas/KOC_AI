from db import get_connection
from unified_schema_setup import setup_unified_football_schema


def print_line():
    print("-" * 80)


def get_table_count(cursor, table_name):
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name = %s;
        """,
        (table_name,)
    )

    return cursor.fetchone()[0]


def test_unified_schema():
    print("🔍 Unified Football Data schema testi başlıyor...")

    setup_unified_football_schema()

    expected_tables = [
        "unified_data_sources",
        "unified_countries",
        "unified_competitions",
        "unified_teams",
        "unified_players",
        "unified_external_mappings",
        "unified_player_team_history",
        "unified_player_season_stats",
        "unified_player_market_values",
        "unified_player_transfers",
        "unified_matches",
        "unified_match_events",
        "unified_import_logs"
    ]

    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_line()
        print("Tablo kontrolü")
        print_line()

        missing_tables = []

        for table_name in expected_tables:
            count = get_table_count(cursor, table_name)

            if count == 1:
                print(f"✅ {table_name}")
            else:
                print(f"❌ {table_name}")
                missing_tables.append(table_name)

        print_line()

        if missing_tables:
            print("⚠️ Eksik tablolar var:")
            for table_name in missing_tables:
                print("-", table_name)
        else:
            print("✅ Tüm unified tablolar başarıyla oluşturuldu.")

    except Exception as error:
        print("❌ Unified schema testinde hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_unified_schema()