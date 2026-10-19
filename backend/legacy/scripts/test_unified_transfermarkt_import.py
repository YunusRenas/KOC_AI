from db import get_connection
from unified_transfermarkt_import_service import UnifiedTransfermarktImportService


def print_line():
    print("-" * 80)


def show_transfermarkt_counts():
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
            "unified_external_mappings",
            "unified_import_logs"
        ]

        print_line()
        print("Unified tablo sayıları")
        print_line()

        for table_name in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table_name};")
            count = cursor.fetchone()[0]
            print(f"{table_name}: {count}")

    except Exception as error:
        print("Tablo sayıları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_transfermarkt_players():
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
                p.primary_position,
                p.detailed_position,
                p.height,
                nc.country_name AS nationality,
                p.data_quality_level
            FROM unified_players p
            LEFT JOIN unified_countries nc
                ON nc.id = p.nationality_country_id
            JOIN unified_external_mappings m
                ON m.unified_entity_id = p.id
                AND m.entity_type = 'player'
            JOIN unified_data_sources ds
                ON ds.id = m.source_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY p.player_name
            LIMIT 15;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek Transfermarkt oyuncuları")
        print_line()

        if not rows:
            print("Transfermarkt oyuncusu bulunamadı.")
            return

        for row in rows:
            (
                player_id,
                player_name,
                date_of_birth,
                primary_position,
                detailed_position,
                height,
                nationality,
                data_quality_level
            ) = row

            print(
                f"- {player_id} | {player_name} | "
                f"Doğum: {date_of_birth} | "
                f"Pozisyon: {primary_position} / {detailed_position} | "
                f"Boy: {height} | "
                f"Uyruk: {nationality} | "
                f"Kalite: {data_quality_level}"
            )

    except Exception as error:
        print("Örnek Transfermarkt oyuncuları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def show_sample_market_values():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                p.player_name,
                mv.market_value,
                mv.currency,
                mv.market_value_date
            FROM unified_player_market_values mv
            JOIN unified_players p
                ON p.id = mv.player_id
            JOIN unified_data_sources ds
                ON ds.id = mv.source_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY mv.market_value DESC NULLS LAST
            LIMIT 15;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek Transfermarkt piyasa değerleri")
        print_line()

        if not rows:
            print("Piyasa değeri bulunamadı.")
            return

        for row in rows:
            player_name, market_value, currency, market_value_date = row

            print(
                f"- {player_name} | "
                f"{market_value} {currency} | "
                f"Tarih: {market_value_date}"
            )

    except Exception as error:
        print("Piyasa değerleri okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_unified_transfermarkt_import():
    print("🔍 Transfermarkt Kaggle importer testi başlıyor...")

    service = UnifiedTransfermarktImportService()

    result = service.import_transfermarkt_core(
        max_rows_per_file=1000
    )

    print_line()
    print("Transfermarkt import sonucu")
    print_line()
    print(result)

    show_transfermarkt_counts()
    show_sample_transfermarkt_players()
    show_sample_market_values()

    print_line()

    if result["ok"]:
        print("✅ Transfermarkt Kaggle pilot import başarıyla tamamlandı.")
    else:
        print("⚠️ Transfermarkt Kaggle import başarısız oldu.")
        print(result["message"])


if __name__ == "__main__":
    test_unified_transfermarkt_import()