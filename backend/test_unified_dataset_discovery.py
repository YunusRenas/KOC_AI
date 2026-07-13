import csv
import os

from unified_dataset_discovery_service import UnifiedDatasetDiscoveryService


def print_line():
    print("-" * 80)


def create_sample_files():
    service = UnifiedDatasetDiscoveryService()
    folders_result = service.ensure_data_source_folders()

    sample_folder = folders_result["folders"]["sample"]
    kaggle_folder = folders_result["folders"]["kaggle"]

    sample_player_file = os.path.join(sample_folder, "sample_players_for_discovery.csv")

    with open(sample_player_file, "w", encoding="utf-8-sig", newline="") as file:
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
                "market_value_eur"
            ]
        )

        writer.writeheader()

        writer.writerow({
            "player_name": "Sample Player One",
            "team_name": "Sample FC",
            "competition_name": "Sample League",
            "country_name": "Sample Country",
            "nationality": "Sample Nation",
            "position": "CM",
            "date_of_birth": "2000-01-01",
            "market_value_eur": "1000000"
        })

        writer.writerow({
            "player_name": "Sample Player Two",
            "team_name": "Sample FC",
            "competition_name": "Sample League",
            "country_name": "Sample Country",
            "nationality": "Sample Nation",
            "position": "ST",
            "date_of_birth": "2001-02-02",
            "market_value_eur": "2000000"
        })

    kaggle_player_file = os.path.join(kaggle_folder, "kaggle_style_players_preview.csv")

    with open(kaggle_player_file, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "Player",
                "Team",
                "League",
                "Country",
                "Nationality",
                "Position",
                "goals",
                "assists",
                "minutes"
            ]
        )

        writer.writeheader()

        writer.writerow({
            "Player": "Kaggle Player One",
            "Team": "Kaggle FC",
            "League": "Kaggle Super League",
            "Country": "Kaggleland",
            "Nationality": "Kaggle Nation",
            "Position": "LW",
            "goals": "10",
            "assists": "8",
            "minutes": "2200"
        })

    return {
        "sample_player_file": sample_player_file,
        "kaggle_player_file": kaggle_player_file
    }


def test_unified_dataset_discovery():
    print("🔍 Unified dataset discovery testi başlıyor...")

    created_files = create_sample_files()

    print_line()
    print("Oluşturulan örnek dosyalar")
    print_line()

    for key, value in created_files.items():
        print(f"{key}: {value}")

    service = UnifiedDatasetDiscoveryService()

    folders_result = service.ensure_data_source_folders()

    print_line()
    print("Veri kaynağı klasörleri")
    print_line()
    print("Ana klasör:", folders_result["data_sources_dir"])

    for folder_name, folder_path in folders_result["folders"].items():
        print(f"- {folder_name}: {folder_path}")

    scan_result = service.scan_csv_files()

    print_line()
    print("CSV tarama sonucu")
    print_line()
    print("OK:", scan_result["ok"])
    print("Count:", scan_result["count"])
    print("Message:", scan_result["message"])

    for file_info in scan_result["files"]:
        print_line()
        print("Dosya:", file_info["file_name"])
        print("Klasör:", file_info["folder"])
        print("Yol:", file_info["file_path"])
        print("Satır:", file_info.get("total_rows"))
        print("Kolon sayısı:", file_info.get("column_count"))
        print("Tahmini dataset tipi:", file_info.get("dataset_type"))
        print("Importa hazır mı:", file_info.get("is_import_ready"))
        print("Import hazır skoru:", file_info.get("import_ready_score"))
        print("Kolonlar:", file_info.get("columns"))
        print("Önizleme:", file_info.get("preview_rows", [])[:2])

    print_line()
    print("✅ Unified dataset discovery testi tamamlandı.")


if __name__ == "__main__":
    test_unified_dataset_discovery()