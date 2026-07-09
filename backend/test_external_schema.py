from db import get_connection


TABLES = [
    "external_data_sources",
    "external_leagues",
    "external_teams",
    "external_players",
    "external_player_statistics",
    "external_team_statistics",
    "external_sync_jobs",
    "player_external_mapping",
    "team_external_mapping"
]


def test_external_schema():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print("🔍 Harici futbol veri tabloları kontrol ediliyor...\n")

        for table_name in TABLES:
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_schema = 'public'
                    AND table_name = %s
                );
                """,
                (table_name,)
            )

            exists = cursor.fetchone()[0]

            if exists:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
                count = cursor.fetchone()[0]
                print(f"✅ {table_name}: hazır | kayıt sayısı: {count}")
            else:
                print(f"❌ {table_name}: bulunamadı")

        print("\n✅ Kontrol tamamlandı.")

    except Exception as error:
        print("❌ Kontrol sırasında hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_external_schema()