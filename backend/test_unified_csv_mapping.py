from unified_csv_mapping_service import UnifiedCsvMappingService
from unified_dataset_discovery_service import UnifiedDatasetDiscoveryService
from test_unified_dataset_discovery import create_sample_files


def print_line():
    print("-" * 80)


def show_mapping_result(title, result):
    print_line()
    print(title)
    print_line()

    print("OK:", result["ok"])
    print("Column count:", result["column_count"])
    print("Matched count:", result["matched_count"])
    print("Required found:", result["required_found"])
    print("Important found:", result["important_found"])
    print("Readiness score:", result["readiness_score"])
    print("Import ready:", result["is_import_ready"])
    print("Suggested action:", result["suggested_action"])
    print("Missing required fields:", result["missing_required_fields"])

    print_line()
    print("Mapping")
    print_line()

    for field, mapping in result["mapping"].items():
        print(
            f"{field}: "
            f"matched={mapping['matched']} | "
            f"column={mapping['column']} | "
            f"type={mapping['match_type']}"
        )


def test_unified_csv_mapping():
    print("🔍 Unified CSV mapping testi başlıyor...")

    create_sample_files()

    service = UnifiedCsvMappingService()

    standard_columns = [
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

    kaggle_style_columns = [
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

    weak_columns = [
        "id",
        "random_text",
        "unknown_value"
    ]

    standard_result = service.suggest_mapping_for_columns(standard_columns)
    show_mapping_result("1) Standart kolon mapping testi", standard_result)

    kaggle_result = service.suggest_mapping_for_columns(kaggle_style_columns)
    show_mapping_result("2) Kaggle tarzı kolon mapping testi", kaggle_result)

    weak_result = service.suggest_mapping_for_columns(weak_columns)
    show_mapping_result("3) Zayıf kolon mapping testi", weak_result)

    discovery_service = UnifiedDatasetDiscoveryService()
    discovery_service.ensure_data_source_folders()

    discovered_mapping = service.suggest_mapping_for_discovered_files()

    print_line()
    print("4) Discovered dosyalar mapping özeti")
    print_line()

    print("OK:", discovered_mapping["ok"])
    print("Count:", discovered_mapping["count"])
    print("Message:", discovered_mapping["message"])

    for file_info in discovered_mapping["files"]:
        mapping_result = file_info.get("mapping_result", {})

        print_line()
        print("Dosya:", file_info.get("file_name"))
        print("Klasör:", file_info.get("folder"))
        print("Dataset type:", file_info.get("dataset_type"))
        print("Readiness score:", mapping_result.get("readiness_score"))
        print("Suggested action:", mapping_result.get("suggested_action"))
        print("Missing:", mapping_result.get("missing_required_fields"))

    candidates = service.get_best_import_candidates(minimum_score=40)

    print_line()
    print("5) En iyi import adayları")
    print_line()

    print("OK:", candidates["ok"])
    print("Count:", candidates["count"])
    print("Message:", candidates["message"])

    for candidate in candidates["candidates"]:
        print(
            f"- {candidate['folder']} / {candidate['file_name']} | "
            f"score: {candidate['readiness_score']} | "
            f"action: {candidate['suggested_action']} | "
            f"rows: {candidate['total_rows']}"
        )

    print_line()
    print("✅ Unified CSV mapping testi tamamlandı.")


if __name__ == "__main__":
    test_unified_csv_mapping()