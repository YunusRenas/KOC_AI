import csv
import os

from db import get_connection
from unified_csv_import_service import UnifiedCsvImportService


def print_line():
    print("-" * 80)


def ensure_sample_csv():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sample_dir = os.path.join(base_dir, "data_sources", "sample")

    os.makedirs(sample_dir, exist_ok=True)

    file_path = os.path.join(sample_dir, "sample_global_players.csv")

    rows = [
        {
            "player_name": "Arda Guler",
            "team_name": "Real Madrid",
            "competition_name": "La Liga",
            "country_name": "Spain",
            "nationality": "Turkey",
            "position": "AM",
            "date_of_birth": "2005-02-25",
            "height": "176",
            "market_value_eur": "45000000"
        },
        {
            "player_name": "Kenan Yildiz",
            "team_name": "Juventus",
            "competition_name": "Serie A",
            "country_name": "Italy",
            "nationality": "Turkey",
            "position": "LW",
            "date_of_birth": "2005-05-04",
            "height": "185",
            "market_value_eur": "30000000"
        },
        {
            "player_name": "Santiago Castro",
            "team_name": "Bologna",
            "competition_name": "Serie A",
            "country_name": "Italy",
            "nationality": "Argentina",
            "position": "ST",
            "date_of_birth": "2004-09-18",
            "height": "179",
            "market_value_eur": "25000000"
        },
        {
            "player_name": "Lucas Bergvall",
            "team_name": "Tottenham",
            "competition_name": "Premier League",
            "country_name": "England",
            "nationality": "Sweden",
            "position": "CM",
            "date_of_birth": "2006-02-02",
            "height": "186",
            "market_value_eur": "18000000"
        },
        {
            "player_name": "Semih Kilicsoy",
            "team_name": "Besiktas",
            "competition_name": "Super Lig",
            "country_name": "Turkey",
            "nationality": "Turkey",
            "position": "ST",
            "date_of_birth": "2005-08-15",
            "height": "178",
            "market_value_eur": "12000000"
        }
    ]

    with open(file_path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "player_name",
                "team_name",
                "competition_name",
                "country_name",
                "nationality",
                "position",
                "date_of_birth",
                "height",
                "market_value_eur"
            ]
        )

        writer.writeheader()
        writer.writerows(rows)

    return file_path


def show_raw_import_rows(limit=10):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                r.row_number,
                r.raw_data
            FROM unified_raw_import_rows r
            ORDER BY r.id DESC
            LIMIT %s;
            """,
            (limit,)
        )

        rows = cursor.fetchall()

        print_line()
        print("Örnek raw import satırları")
        print_line()

        if not rows:
            print("Raw import satırı bulunamadı.")
            return

        for row in rows:
            row_number, raw_data = row
            print(f"{row_number}: {raw_data}")

    except Exception as error:
        print("Raw import satırları okunurken hata oluştu:")
        print(error)

    finally:
        if connection:
            connection.close()


def test_unified_csv_import():
    print("🔍 Unified CSV/Kaggle import altyapısı testi başlıyor...")

    sample_file_path = ensure_sample_csv()

    print_line()
    print("Sample CSV oluşturuldu")
    print_line()
    print(sample_file_path)

    service = UnifiedCsvImportService()

    result = service.import_csv_to_raw(
        file_path=sample_file_path,
        source_code="SAMPLE_GLOBAL_PLAYERS_CSV",
        source_name="Sample Global Players CSV",
        source_type="LOCAL_SAMPLE_CSV",
        description="Kaggle/GitHub CSV import altyapısını test etmek için örnek global oyuncu dosyası."
    )

    print_line()
    print("Import sonucu")
    print_line()
    print(result)

    summary = service.get_raw_import_summary()

    print_line()
    print("Raw import özeti")
    print_line()
    print(summary)

    show_raw_import_rows(limit=10)

    print_line()

    if result["ok"]:
        print("✅ CSV dosyası raw import sistemine başarıyla aktarıldı.")
    else:
        print("⚠️ CSV import başarısız oldu.")
        print(result["message"])


if __name__ == "__main__":
    test_unified_csv_import()