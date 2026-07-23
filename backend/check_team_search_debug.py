from db import get_connection


def print_section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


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

        print_section("1) unified_teams kolonları")
        columns = fetch_all(
            cursor,
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'unified_teams'
            ORDER BY ordinal_position
            """
        )

        for column in columns:
            print(f"{column['column_name']} | {column['data_type']}")

        print_section("2) unified_teams toplam takım sayısı")
        cursor.execute("SELECT COUNT(*) FROM unified_teams")
        total_count = cursor.fetchone()[0]
        print(f"Toplam takım sayısı: {total_count}")

        print_section("3) İlk 30 takım")
        teams = fetch_all(
            cursor,
            """
            SELECT id, team_name
            FROM unified_teams
            ORDER BY team_name ASC
            LIMIT 30
            """
        )

        for team in teams:
            print(f"{team['id']} | {team['team_name']}")

        print_section("4) Real araması")
        real_teams = fetch_all(
            cursor,
            """
            SELECT id, team_name
            FROM unified_teams
            WHERE LOWER(team_name) LIKE LOWER(%s)
            ORDER BY team_name ASC
            LIMIT 30
            """,
            ["%real%"]
        )

        if not real_teams:
            print("Real kelimesiyle eşleşen takım bulunamadı.")
        else:
            for team in real_teams:
                print(f"{team['id']} | {team['team_name']}")

        print_section("5) Madrid araması")
        madrid_teams = fetch_all(
            cursor,
            """
            SELECT id, team_name
            FROM unified_teams
            WHERE LOWER(team_name) LIKE LOWER(%s)
            ORDER BY team_name ASC
            LIMIT 30
            """,
            ["%madrid%"]
        )

        if not madrid_teams:
            print("Madrid kelimesiyle eşleşen takım bulunamadı.")
        else:
            for team in madrid_teams:
                print(f"{team['id']} | {team['team_name']}")

        print_section("6) Manchester araması")
        manchester_teams = fetch_all(
            cursor,
            """
            SELECT id, team_name
            FROM unified_teams
            WHERE LOWER(team_name) LIKE LOWER(%s)
            ORDER BY team_name ASC
            LIMIT 30
            """,
            ["%manchester%"]
        )

        if not manchester_teams:
            print("Manchester kelimesiyle eşleşen takım bulunamadı.")
        else:
            for team in manchester_teams:
                print(f"{team['id']} | {team['team_name']}")

    except Exception as exc:
        print("HATA:", exc)

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


if __name__ == "__main__":
    main()