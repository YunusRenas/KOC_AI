from unified_data_quality_service import UnifiedDataQualityService


def print_line():
    print("-" * 100)


def print_title(title):
    print_line()
    print(title)
    print_line()


def test_unified_data_quality():
    print("🔍 Unified Data Quality testi başlıyor...")

    service = UnifiedDataQualityService()

    print_title("1) Doğum tarihi kalite raporu / düzeltme öncesi")
    before_report = service.get_player_birth_date_quality_report()
    print(before_report)

    print_title("2) Yaş kapsam raporu / düzeltme öncesi")
    before_age_report = service.get_age_coverage_report()
    print(before_age_report)

    print_title("3) Transfermarkt doğum tarihi düzeltme")
    repair_result = service.repair_player_birth_dates_from_mappings(
        source_code="TRANSFERMARKT_KAGGLE",
        limit=None
    )
    print(repair_result)

    print_title("4) Doğum tarihi kalite raporu / düzeltme sonrası")
    after_report = service.get_player_birth_date_quality_report()
    print(after_report)

    print_title("5) Yaş kapsam raporu / düzeltme sonrası")
    after_age_report = service.get_age_coverage_report()
    print(after_age_report)

    print_line()

    if (
        before_age_report["ok"]
        and after_age_report["ok"]
        and after_age_report["players_with_age"] >= before_age_report["players_with_age"]
    ):
        print("✅ Unified Data Quality testi tamamlandı.")
    else:
        print("⚠️ Unified Data Quality testinde beklenen iyileşme görülmedi.")


if __name__ == "__main__":
    test_unified_data_quality()