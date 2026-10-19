from psycopg2 import sql as pgsql
import time

from db import get_connection
from unified_transfermarkt_import_service import UnifiedTransfermarktImportService
from unified_transfermarkt_appearances_import_service import UnifiedTransfermarktAppearancesImportService


def print_line():
    print("-" * 100)


def print_title(title):
    print_line()
    print(title)
    print_line()


def ask_yes_no(question):
    answer = input(f"{question} (y/n): ").strip().lower()
    return answer in ["y", "yes", "e", "evet"]


def show_core_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        tables = [
            "unified_data_sources",
            "unified_countries",
            "unified_competitions",
            "unified_teams",
            "unified_players",
            "unified_player_team_history",
            "unified_player_market_values",
            "unified_player_transfers",
            "unified_player_season_stats",
            "unified_external_mappings",
            "unified_import_logs"
        ]

        print_title("Unified tablo sayıları")

        for table_name in tables:
            cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(table_name)))
            count = cursor.fetchone()[0]
            print(f"{table_name}: {count}")

    except Exception as error:
        print("Tablo sayıları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_source_mapping_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_title("Kaynak mapping sayıları")

        cursor.execute(
            """
            SELECT
                ds.source_code,
                m.entity_type,
                COUNT(*) AS count
            FROM unified_external_mappings m
            JOIN unified_data_sources ds
                ON ds.id = m.source_id
            GROUP BY ds.source_code, m.entity_type
            ORDER BY ds.source_code, m.entity_type;
            """
        )

        rows = cursor.fetchall()

        if not rows:
            print("Mapping kaydı bulunamadı.")
            return

        for row in rows:
            source_code, entity_type, count = row
            print(f"{source_code} | {entity_type}: {count}")

    except Exception as error:
        print("Kaynak mapping sayıları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_performance_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_title("Performans veri özeti")

        cursor.execute(
            """
            SELECT
                COUNT(*) AS stat_rows,
                COUNT(DISTINCT player_id) AS player_count,
                COUNT(DISTINCT team_id) AS team_count,
                COUNT(DISTINCT competition_id) AS competition_count,
                COALESCE(SUM(appearances), 0) AS total_appearances,
                COALESCE(SUM(minutes_played), 0) AS total_minutes,
                COALESCE(SUM(goals), 0) AS total_goals,
                COALESCE(SUM(assists), 0) AS total_assists
            FROM unified_player_season_stats;
            """
        )

        row = cursor.fetchone()

        print("Stat satırı:", row[0])
        print("Performans verisi olan oyuncu:", row[1])
        print("Takım:", row[2])
        print("Lig:", row[3])
        print("Toplam maç görünümü:", row[4])
        print("Toplam dakika:", row[5])
        print("Toplam gol:", row[6])
        print("Toplam asist:", row[7])

    except Exception as error:
        print("Performans özeti okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_top_performance_players():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_title("Örnek en iyi performans kayıtları")

        cursor.execute(
            """
            SELECT
                p.player_name,
                t.team_name,
                c.competition_name,
                s.season,
                s.appearances,
                s.minutes_played,
                s.goals,
                s.assists,
                (COALESCE(s.goals, 0) + COALESCE(s.assists, 0)) AS goal_contributions
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            ORDER BY
                goal_contributions DESC,
                s.goals DESC,
                s.minutes_played DESC
            LIMIT 20;
            """
        )

        rows = cursor.fetchall()

        if not rows:
            print("Performans kaydı bulunamadı.")
            return

        for row in rows:
            (
                player_name,
                team_name,
                competition_name,
                season,
                appearances,
                minutes_played,
                goals,
                assists,
                goal_contributions
            ) = row

            print(
                f"- {player_name} | "
                f"{team_name} | "
                f"{competition_name} | "
                f"Sezon: {season} | "
                f"Maç: {appearances} | "
                f"Dakika: {minutes_played} | "
                f"G/A: {goals}/{assists} | "
                f"G+A: {goal_contributions}"
            )

    except Exception as error:
        print("Örnek performans kayıtları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def run_expansion(core_limit, appearances_limit):
    start_time = time.time()

    print_title("Transfermarkt veri genişletme başladı")
    print("Core import limiti:", core_limit)
    print("Appearances import limiti:", appearances_limit)

    core_service = UnifiedTransfermarktImportService()
    appearances_service = UnifiedTransfermarktAppearancesImportService()

    print_title("1) Core import çalışıyor")
    core_result = core_service.import_transfermarkt_core(
        max_rows_per_file=core_limit
    )
    print(core_result)

    if not core_result.get("ok"):
        print("Core import başarısız oldu. Appearances import atlanıyor.")
        return

    print_title("2) Appearances import çalışıyor")
    appearances_result = appearances_service.import_appearances_to_season_stats(
        max_rows=appearances_limit
    )
    print(appearances_result)

    print_title("3) Son durum")
    show_core_counts()
    show_source_mapping_counts()
    show_performance_counts()
    show_top_performance_players()

    end_time = time.time()
    duration = round(end_time - start_time, 2)

    print_title("Transfermarkt veri genişletme tamamlandı")
    print("Süre:", duration, "saniye")


def main():
    print_title("Transfermarkt Data Expansion Runner")

    print("Bu script veri kapsamını büyütmek için kullanılır.")
    print()
    print("Önerilen güvenli başlangıç:")
    print("- Core limit: 10000")
    print("- Appearances limit: 50000")
    print()
    print("Daha büyük deneme:")
    print("- Core limit: 50000")
    print("- Appearances limit: 200000")
    print()
    print("Full import için limitleri boş bırakmak gerekir ama şu an bunu önermiyorum.")
    print()

    run_now = ask_yes_no("Veri genişletme çalışsın mı?")

    if not run_now:
        print("İşlem iptal edildi.")
        return

    core_limit_text = input("Core import limiti yaz. Örnek 10000: ").strip()
    appearances_limit_text = input("Appearances import limiti yaz. Örnek 50000: ").strip()

    core_limit = None
    appearances_limit = None

    if core_limit_text:
        core_limit = int(core_limit_text)

    if appearances_limit_text:
        appearances_limit = int(appearances_limit_text)

    run_expansion(
        core_limit=core_limit,
        appearances_limit=appearances_limit
    )


if __name__ == "__main__":
    main()