from db import get_connection
from unified_transfermarkt_appearances_import_service import UnifiedTransfermarktAppearancesImportService


def print_line():
    print("-" * 80)


def show_season_stats_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        print_line()
        print("Sezon istatistikleri tablo sayısı")
        print_line()

        cursor.execute("SELECT COUNT(*) FROM unified_player_season_stats;")
        total_count = cursor.fetchone()[0]
        print("unified_player_season_stats:", total_count)

        cursor.execute(
            """
            SELECT
                ds.source_code,
                COUNT(*) AS count
            FROM unified_player_season_stats s
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            GROUP BY ds.source_code
            ORDER BY count DESC;
            """
        )

        rows = cursor.fetchall()

        for row in rows:
            print(f"- {row[0]}: {row[1]}")

    except Exception as error:
        print("Sezon istatistikleri sayıları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_season_stats():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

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
                s.yellow_cards,
                s.red_cards,
                ds.source_code
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY
                s.goals DESC,
                s.assists DESC,
                s.minutes_played DESC
            LIMIT 20;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek sezon performans kayıtları")
        print_line()

        if not rows:
            print("Sezon performans kaydı bulunamadı.")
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
                yellow_cards,
                red_cards,
                source_code
            ) = row

            print(
                f"- {player_name} | "
                f"Takım: {team_name} | "
                f"Lig: {competition_name} | "
                f"Sezon: {season} | "
                f"Maç: {appearances} | "
                f"Dakika: {minutes_played} | "
                f"G/A: {goals}/{assists} | "
                f"Kart: {yellow_cards}/{red_cards} | "
                f"Kaynak: {source_code}"
            )

    except Exception as error:
        print("Örnek sezon istatistikleri okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_unified_transfermarkt_appearances_import():
    print("🔍 Transfermarkt appearances importer testi başlıyor...")

    service = UnifiedTransfermarktAppearancesImportService()

    result = service.import_appearances_to_season_stats(
        max_rows=5000
    )

    print_line()
    print("Transfermarkt appearances import sonucu")
    print_line()
    print(result)

    show_season_stats_counts()
    show_sample_season_stats()

    print_line()

    if result["ok"]:
        print("✅ Transfermarkt appearances pilot import başarıyla tamamlandı.")
    else:
        print("⚠️ Transfermarkt appearances import başarısız oldu.")
        print(result["message"])


if __name__ == "__main__":
    test_unified_transfermarkt_appearances_import()