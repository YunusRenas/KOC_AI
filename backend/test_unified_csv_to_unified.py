from db import get_connection
from unified_csv_to_unified_service import UnifiedCsvToUnifiedService
from unified_csv_import_service import UnifiedCsvImportService
from test_unified_csv_import import ensure_sample_csv


def print_line():
    print("-" * 80)


def show_counts():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        tables = [
            "unified_countries",
            "unified_competitions",
            "unified_teams",
            "unified_players",
            "unified_player_team_history",
            "unified_player_market_values",
            "unified_external_mappings"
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


def show_sample_csv_players():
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
                p.height,
                nc.country_name AS nationality,
                p.data_quality_level
            FROM unified_players p
            LEFT JOIN unified_countries nc
                ON nc.id = p.nationality_country_id
            WHERE p.player_name IN (
                'Arda Guler',
                'Kenan Yildiz',
                'Santiago Castro',
                'Lucas Bergvall',
                'Semih Kilicsoy'
            )
            ORDER BY p.player_name;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("CSV'den unified_players tablosuna geçen örnek oyuncular")
        print_line()

        if not rows:
            print("CSV oyuncuları bulunamadı.")
            return

        for row in rows:
            (
                player_id,
                player_name,
                date_of_birth,
                primary_position,
                height,
                nationality,
                data_quality_level
            ) = row

            print(
                f"- {player_id} | {player_name} | "
                f"Doğum: {date_of_birth} | "
                f"Pozisyon: {primary_position} | "
                f"Boy: {height} | "
                f"Uyruk: {nationality} | "
                f"Kalite: {data_quality_level}"
            )

    except Exception as error:
        print("Örnek CSV oyuncuları okunurken hata oluştu:")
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
            ORDER BY mv.market_value DESC NULLS LAST
            LIMIT 10;
            """
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek piyasa değerleri")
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


def test_unified_csv_to_unified():
    print("🔍 Raw CSV → Unified dönüşüm testi başlıyor...")

    sample_file_path = ensure_sample_csv()

    raw_import_service = UnifiedCsvImportService()

    raw_result = raw_import_service.import_csv_to_raw(
        file_path=sample_file_path,
        source_code="SAMPLE_GLOBAL_PLAYERS_CSV",
        source_name="Sample Global Players CSV",
        source_type="LOCAL_SAMPLE_CSV",
        description="Kaggle/GitHub CSV dönüşüm testi için örnek global oyuncu dosyası."
    )

    print_line()
    print("Raw import sonucu")
    print_line()
    print(raw_result)

    transform_service = UnifiedCsvToUnifiedService()

    transform_result = transform_service.transform_raw_csv_to_unified(
        source_code="SAMPLE_GLOBAL_PLAYERS_CSV"
    )

    print_line()
    print("Raw CSV → Unified dönüşüm sonucu")
    print_line()
    print(transform_result)

    show_counts()
    show_sample_csv_players()
    show_sample_market_values()

    print_line()

    if transform_result["ok"]:
        print("✅ Raw CSV verisi unified tablolara başarıyla dönüştürüldü.")
    else:
        print("⚠️ Raw CSV → Unified dönüşümü başarısız oldu.")
        print(transform_result["message"])


if __name__ == "__main__":
    test_unified_csv_to_unified()