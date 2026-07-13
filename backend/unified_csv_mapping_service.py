from unified_dataset_discovery_service import UnifiedDatasetDiscoveryService


class UnifiedCsvMappingService:
    def __init__(self):
        self.discovery_service = UnifiedDatasetDiscoveryService()

        self.canonical_fields = {
            "player_name": [
                "player_name",
                "player",
                "name",
                "full_name",
                "player_full_name",
                "short_name",
                "Player",
                "Name",
                "Full Name"
            ],
            "team_name": [
                "team_name",
                "team",
                "club",
                "squad",
                "current_club",
                "Team",
                "Club",
                "Squad"
            ],
            "competition_name": [
                "competition_name",
                "competition",
                "league",
                "comp",
                "tournament",
                "Competition",
                "League",
                "Comp"
            ],
            "country_name": [
                "country_name",
                "country",
                "league_country",
                "team_country",
                "Country"
            ],
            "nationality": [
                "nationality",
                "nation",
                "player_nation",
                "birth_country",
                "Nationality",
                "Nation"
            ],
            "position": [
                "position",
                "pos",
                "role",
                "main_position",
                "primary_position",
                "Position",
                "Pos"
            ],
            "date_of_birth": [
                "date_of_birth",
                "birth_date",
                "dob",
                "born",
                "Date of Birth",
                "Birth Date"
            ],
            "age": [
                "age",
                "Age"
            ],
            "height": [
                "height",
                "height_cm",
                "Height",
                "Height cm"
            ],
            "weight": [
                "weight",
                "weight_kg",
                "Weight",
                "Weight kg"
            ],
            "market_value": [
                "market_value",
                "market_value_eur",
                "value",
                "market value",
                "Market Value",
                "Market value",
                "Value"
            ],
            "goals": [
                "goals",
                "goal",
                "Gls",
                "Goals",
                "goals_scored"
            ],
            "assists": [
                "assists",
                "Ast",
                "Assists"
            ],
            "minutes": [
                "minutes",
                "minutes_played",
                "min",
                "Min",
                "MP",
                "Minutes"
            ],
            "appearances": [
                "appearances",
                "apps",
                "matches",
                "games",
                "Apps",
                "Matches"
            ],
            "xg": [
                "xg",
                "xG",
                "expected_goals",
                "Expected Goals"
            ],
            "xa": [
                "xa",
                "xA",
                "expected_assists",
                "Expected Assists"
            ]
        }

    def _normalize_column(self, value):
        value = str(value or "").strip().lower()
        value = value.replace("-", "_")
        value = value.replace(" ", "_")
        value = value.replace(".", "_")
        value = value.replace("/", "_")
        value = value.replace("\\", "_")

        while "__" in value:
            value = value.replace("__", "_")

        return value

    def _build_normalized_lookup(self, columns):
        lookup = {}

        for column in columns:
            normalized = self._normalize_column(column)

            if normalized not in lookup:
                lookup[normalized] = column

        return lookup

    def _find_best_column_for_field(self, columns, possible_names):
        normalized_lookup = self._build_normalized_lookup(columns)

        for possible_name in possible_names:
            normalized_possible = self._normalize_column(possible_name)

            if normalized_possible in normalized_lookup:
                return {
                    "matched": True,
                    "column": normalized_lookup[normalized_possible],
                    "match_type": "exact"
                }

        for column in columns:
            normalized_column = self._normalize_column(column)

            for possible_name in possible_names:
                normalized_possible = self._normalize_column(possible_name)

                if normalized_possible and normalized_possible in normalized_column:
                    return {
                        "matched": True,
                        "column": column,
                        "match_type": "partial"
                    }

        return {
            "matched": False,
            "column": None,
            "match_type": None
        }

    def suggest_mapping_for_columns(self, columns):
        mapping = {}
        matched_count = 0

        for canonical_field, possible_names in self.canonical_fields.items():
            result = self._find_best_column_for_field(
                columns=columns,
                possible_names=possible_names
            )

            mapping[canonical_field] = result

            if result["matched"]:
                matched_count += 1

        required_fields = [
            "player_name",
            "team_name",
            "competition_name",
            "country_name"
        ]

        important_fields = [
            "nationality",
            "position",
            "date_of_birth",
            "height",
            "market_value"
        ]

        required_found = 0
        important_found = 0

        for field in required_fields:
            if mapping[field]["matched"]:
                required_found += 1

        for field in important_fields:
            if mapping[field]["matched"]:
                important_found += 1

        readiness_score = required_found * 20 + important_found * 4

        if readiness_score > 100:
            readiness_score = 100

        if required_found >= 2:
            is_import_ready = True
        else:
            is_import_ready = False

        if required_found >= 3 and important_found >= 2:
            suggested_action = "IMPORT_AND_TRANSFORM"
        elif required_found >= 2:
            suggested_action = "IMPORT_RAW_REVIEW_MAPPING"
        else:
            suggested_action = "RAW_IMPORT_ONLY"

        missing_required_fields = []

        for field in required_fields:
            if not mapping[field]["matched"]:
                missing_required_fields.append(field)

        return {
            "ok": True,
            "columns": columns,
            "column_count": len(columns),
            "mapping": mapping,
            "matched_count": matched_count,
            "required_found": required_found,
            "important_found": important_found,
            "readiness_score": readiness_score,
            "is_import_ready": is_import_ready,
            "missing_required_fields": missing_required_fields,
            "suggested_action": suggested_action,
            "message": "CSV kolon mapping önerisi oluşturuldu."
        }

    def suggest_mapping_for_discovered_files(self):
        scan_result = self.discovery_service.scan_csv_files()

        mapped_files = []

        for file_info in scan_result["files"]:
            columns = file_info.get("columns", [])

            if not columns:
                mapped_files.append({
                    **file_info,
                    "mapping_result": {
                        "ok": False,
                        "message": "Kolon bulunamadı veya dosya okunamadı."
                    }
                })
                continue

            mapping_result = self.suggest_mapping_for_columns(columns)

            mapped_files.append({
                **file_info,
                "mapping_result": mapping_result
            })

        return {
            "ok": True,
            "count": len(mapped_files),
            "files": mapped_files,
            "message": "Discovered CSV dosyaları için mapping önerileri oluşturuldu."
        }

    def get_best_import_candidates(self, minimum_score=40):
        mapping_scan = self.suggest_mapping_for_discovered_files()

        candidates = []

        for file_info in mapping_scan["files"]:
            mapping_result = file_info.get("mapping_result", {})

            if not mapping_result.get("ok"):
                continue

            readiness_score = mapping_result.get("readiness_score", 0)

            if readiness_score >= minimum_score:
                candidates.append({
                    "folder": file_info.get("folder"),
                    "file_name": file_info.get("file_name"),
                    "file_path": file_info.get("file_path"),
                    "dataset_type": file_info.get("dataset_type"),
                    "total_rows": file_info.get("total_rows"),
                    "column_count": file_info.get("column_count"),
                    "readiness_score": readiness_score,
                    "suggested_action": mapping_result.get("suggested_action"),
                    "missing_required_fields": mapping_result.get("missing_required_fields"),
                    "mapping": mapping_result.get("mapping")
                })

        candidates.sort(
            key=lambda item: item["readiness_score"],
            reverse=True
        )

        return {
            "ok": True,
            "count": len(candidates),
            "candidates": candidates,
            "message": "Import için en uygun CSV adayları getirildi."
        }