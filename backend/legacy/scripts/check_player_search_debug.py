from db import get_connection


SEARCH_NAMES = [
    "haaland",
    "erling",
    "mbappe",
    "mbapp",
    "vinicius",
    "vinícius",
    "vini",
    "arda",
    "bacca",
]


def print_section(title):
    print("\n" + "=" * 90)
    print(title)
    print("=" * 90)


def fetch_all(cursor, sql, params=None):
    cursor.execute(sql, params or [])
    columns = [description[0] for description in cursor.description]
    rows = cursor.fetchall()

    result = []

    for row in rows:
        item = {}

        for index, column in enumerate(columns):
            item[column] = row[index]

        result.append(item)

    return result


def main():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        print_section("1) unified_players kolonları")
        columns = fetch_all(
            cursor,
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'unified_players'
            ORDER BY ordinal_position
            """
        )

        for column in columns:
            print(f"{column['column_name']} | {column['data_type']}")

        column_names = [column["column_name"] for column in columns]

        print_section("2) unified_players toplam oyuncu sayısı")
        cursor.execute("SELECT COUNT(*) FROM unified_players")
        total_count = cursor.fetchone()[0]
        print(f"Toplam oyuncu sayısı: {total_count}")

        possible_name_columns = [
            "player_name",
            "full_name",
            "display_name",
            "short_name",
            "name",
        ]

        available_name_columns = [
            column_name
            for column_name in possible_name_columns
            if column_name in column_names
        ]

        print_section("3) İsim aramasında kullanılabilecek kolonlar")
        if available_name_columns:
            print(", ".join(available_name_columns))
        else:
            print("İsim araması için beklenen kolon bulunamadı.")

        if not available_name_columns:
            return

        select_columns = ["id"] + available_name_columns

        optional_columns = [
            "primary_position",
            "detailed_position",
            "date_of_birth",
            "nationality_country_id",
            "created_at",
            "updated_at",
        ]

        for column_name in optional_columns:
            if column_name in column_names:
                select_columns.append(column_name)

        select_sql = ", ".join(select_columns)

        print_section("4) İlk 30 oyuncu")
        first_players = fetch_all(
            cursor,
            f"""
            SELECT {select_sql}
            FROM unified_players
            ORDER BY id ASC
            LIMIT 30
            """
        )

        for player in first_players:
            print(player)

        print_section("5) Önemli oyuncu aramaları")

        for search_name in SEARCH_NAMES:
            where_parts = []
            params = []

            for column_name in available_name_columns:
                where_parts.append(f"LOWER({column_name}) LIKE LOWER(%s)")
                params.append(f"%{search_name}%")

            where_sql = " OR ".join(where_parts)

            players = fetch_all(
                cursor,
                f"""
                SELECT {select_sql}
                FROM unified_players
                WHERE {where_sql}
                ORDER BY id ASC
                LIMIT 20
                """,
                params
            )

            print("\n--- Arama:", search_name, "---")

            if not players:
                print("Sonuç yok.")
            else:
                for player in players:
                    print(player)

        print_section("6) Pozisyon dağılımı")
        if "primary_position" in column_names:
            position_rows = fetch_all(
                cursor,
                """
                SELECT primary_position, COUNT(*) AS count
                FROM unified_players
                GROUP BY primary_position
                ORDER BY count DESC
                LIMIT 30
                """
            )

            for row in position_rows:
                print(f"{row['primary_position']} | {row['count']}")
        else:
            print("primary_position kolonu yok.")

    except Exception as exc:
        print("HATA:", exc)

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


if __name__ == "__main__":
    main()