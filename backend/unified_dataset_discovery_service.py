import csv
import os
from datetime import datetime


class UnifiedDatasetDiscoveryService:
    def __init__(self):
        self.backend_dir = os.path.dirname(os.path.abspath(__file__))
        self.data_sources_dir = os.path.join(self.backend_dir, "data_sources")

        self.required_folders = [
            "kaggle",
            "github",
            "manual",
            "sample",
            "processed"
        ]

    def ensure_data_source_folders(self):
        created_folders = []

        os.makedirs(self.data_sources_dir, exist_ok=True)

        for folder_name in self.required_folders:
            folder_path = os.path.join(self.data_sources_dir, folder_name)

            if not os.path.exists(folder_path):
                os.makedirs(folder_path, exist_ok=True)
                created_folders.append(folder_path)

        return {
            "ok": True,
            "data_sources_dir": self.data_sources_dir,
            "created_folders": created_folders,
            "folders": self.get_folder_paths(),
            "message": "Veri kaynağı klasörleri hazırlandı."
        }

    def get_folder_paths(self):
        folders = {}

        for folder_name in self.required_folders:
            folders[folder_name] = os.path.join(self.data_sources_dir, folder_name)

        return folders

    def _detect_delimiter(self, file_path, encoding="utf-8-sig"):
        try:
            with open(file_path, "r", encoding=encoding, newline="") as file:
                sample = file.read(4096)

            possible_delimiters = [",", ";", "\t", "|"]

            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=possible_delimiters)
                return dialect.delimiter
            except Exception:
                comma_count = sample.count(",")
                semicolon_count = sample.count(";")
                tab_count = sample.count("\t")

                if semicolon_count > comma_count and semicolon_count > tab_count:
                    return ";"

                if tab_count > comma_count:
                    return "\t"

                return ","

        except Exception:
            return ","

    def _read_csv_preview(self, file_path, encoding="utf-8-sig", max_preview_rows=5):
        delimiter = self._detect_delimiter(file_path, encoding=encoding)

        with open(file_path, "r", encoding=encoding, newline="") as file:
            reader = csv.DictReader(file, delimiter=delimiter)

            columns = reader.fieldnames or []
            preview_rows = []
            total_rows = 0

            for row in reader:
                total_rows += 1

                if len(preview_rows) < max_preview_rows:
                    preview_rows.append(row)

        return {
            "delimiter": delimiter,
            "columns": columns,
            "preview_rows": preview_rows,
            "total_rows": total_rows
        }

    def _guess_dataset_type(self, columns):
        normalized_columns = [
            str(column).lower().strip().replace(" ", "_")
            for column in columns
        ]

        player_signals = [
            "player",
            "player_name",
            "name",
            "short_name",
            "date_of_birth",
            "birth_date",
            "nationality",
            "position"
        ]

        team_signals = [
            "team",
            "team_name",
            "club",
            "squad"
        ]

        match_signals = [
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "match_date",
            "date"
        ]

        market_value_signals = [
            "market_value",
            "value",
            "market_value_eur",
            "transfer_value"
        ]

        stat_signals = [
            "goals",
            "assists",
            "minutes",
            "shots",
            "passes",
            "tackles",
            "xg",
            "xa"
        ]

        score = {
            "player_dataset": 0,
            "team_dataset": 0,
            "match_dataset": 0,
            "market_value_dataset": 0,
            "player_stats_dataset": 0
        }

        for column in normalized_columns:
            if column in player_signals or "player" in column:
                score["player_dataset"] += 1

            if column in team_signals or "team" in column or "club" in column:
                score["team_dataset"] += 1

            if column in match_signals or "match" in column:
                score["match_dataset"] += 1

            if column in market_value_signals or "market" in column or "value" in column:
                score["market_value_dataset"] += 1

            if column in stat_signals:
                score["player_stats_dataset"] += 1

        best_type = max(score, key=score.get)

        if score[best_type] == 0:
            best_type = "unknown_csv_dataset"

        return {
            "best_type": best_type,
            "score": score
        }

    def _is_import_ready(self, columns):
        normalized_columns = [
            str(column).lower().strip().replace(" ", "_")
            for column in columns
        ]

        has_player_name = (
            "player_name" in normalized_columns
            or "player" in normalized_columns
            or "name" in normalized_columns
        )

        has_team_name = (
            "team_name" in normalized_columns
            or "team" in normalized_columns
            or "club" in normalized_columns
            or "squad" in normalized_columns
        )

        has_competition = (
            "competition_name" in normalized_columns
            or "competition" in normalized_columns
            or "league" in normalized_columns
        )

        has_country = (
            "country_name" in normalized_columns
            or "country" in normalized_columns
        )

        ready_score = 0

        if has_player_name:
            ready_score += 1

        if has_team_name:
            ready_score += 1

        if has_competition:
            ready_score += 1

        if has_country:
            ready_score += 1

        return {
            "is_ready": ready_score >= 2,
            "ready_score": ready_score,
            "checks": {
                "has_player_name": has_player_name,
                "has_team_name": has_team_name,
                "has_competition": has_competition,
                "has_country": has_country
            }
        }

    def scan_csv_files(self):
        self.ensure_data_source_folders()

        discovered_files = []

        for folder_name in self.required_folders:
            folder_path = os.path.join(self.data_sources_dir, folder_name)

            for root, _, files in os.walk(folder_path):
                for file_name in files:
                    if not file_name.lower().endswith(".csv"):
                        continue

                    file_path = os.path.join(root, file_name)

                    try:
                        file_stat = os.stat(file_path)
                        preview = self._read_csv_preview(file_path)
                        dataset_type = self._guess_dataset_type(preview["columns"])
                        import_ready = self._is_import_ready(preview["columns"])

                        discovered_files.append({
                            "folder": folder_name,
                            "file_name": file_name,
                            "file_path": file_path,
                            "file_size_bytes": file_stat.st_size,
                            "modified_at": datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
                            "delimiter": preview["delimiter"],
                            "total_rows": preview["total_rows"],
                            "column_count": len(preview["columns"]),
                            "columns": preview["columns"],
                            "preview_rows": preview["preview_rows"],
                            "dataset_type": dataset_type["best_type"],
                            "dataset_type_score": dataset_type["score"],
                            "is_import_ready": import_ready["is_ready"],
                            "import_ready_score": import_ready["ready_score"],
                            "import_ready_checks": import_ready["checks"]
                        })

                    except Exception as error:
                        discovered_files.append({
                            "folder": folder_name,
                            "file_name": file_name,
                            "file_path": file_path,
                            "error": str(error),
                            "is_import_ready": False
                        })

        return {
            "ok": True,
            "data_sources_dir": self.data_sources_dir,
            "count": len(discovered_files),
            "files": discovered_files,
            "message": "CSV veri kaynakları tarandı."
        }