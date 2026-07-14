import csv
import json
import os
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_schema_setup import setup_unified_football_schema


class UnifiedTransfermarktAppearancesImportService:
    def __init__(self):
        self.source_code = "TRANSFERMARKT_KAGGLE"
        self.source_name = "Transfermarkt Kaggle Dataset"
        self.backend_dir = os.path.dirname(os.path.abspath(__file__))
        self.kaggle_dir = os.path.join(self.backend_dir, "data_sources", "kaggle")

    def _json_default(self, value):
        if isinstance(value, (datetime, date)):
            return value.isoformat()

        if isinstance(value, Decimal):
            return float(value)

        return str(value)

    def _safe_json(self, value):
        if value is None:
            return json.dumps({}, ensure_ascii=False)

        return json.dumps(
            value,
            ensure_ascii=False,
            default=self._json_default
        )

    def _to_str(self, value):
        if value is None:
            return None

        final_value = str(value).strip()

        if final_value == "":
            return None

        if final_value.lower() in ["nan", "none", "null"]:
            return None

        return final_value

    def _to_int(self, value):
        value = self._to_str(value)

        if value is None:
            return 0

        try:
            return int(float(value))
        except Exception:
            return 0

    def _pick(self, row, keys, default=None):
        for key in keys:
            if key in row:
                value = self._to_str(row.get(key))

                if value is not None:
                    return value

        return default

    def _csv_path(self, file_name):
        return os.path.join(self.kaggle_dir, file_name)

    def _file_exists(self, file_name):
        return os.path.exists(self._csv_path(file_name))

    def _read_csv(self, file_name, max_rows=None):
        file_path = self._csv_path(file_name)

        if not os.path.exists(file_path):
            return []

        rows = []

        with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            for index, row in enumerate(reader):
                if max_rows is not None and index >= max_rows:
                    break

                rows.append(row)

        return rows

    def _build_game_lookup(self):
        games = self._read_csv("games.csv", max_rows=None)

        lookup = {}

        for game in games:
            game_id = self._pick(game, ["game_id"])

            if not game_id:
                continue

            lookup[game_id] = {
                "game_id": game_id,
                "competition_id": self._pick(game, ["competition_id"]),
                "season": self._pick(game, ["season"]),
                "date": self._pick(game, ["date"])
            }

        return lookup

    def _season_from_date(self, date_value):
        date_value = self._to_str(date_value)

        if date_value is None:
            return "Unknown"

        try:
            year = int(date_value[:4])
            month = int(date_value[5:7])

            if month >= 7:
                return f"{year}/{year + 1}"

            return f"{year - 1}/{year}"
        except Exception:
            return "Unknown"

    def _ensure_optional_columns(self, cursor):
        cursor.execute(
            """
            ALTER TABLE unified_player_season_stats
            ADD COLUMN IF NOT EXISTS appearances INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS starts INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS minutes_played INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS goals INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS assists INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS yellow_cards INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS red_cards INTEGER DEFAULT 0,
            ADD COLUMN IF NOT EXISTS raw_data JSONB DEFAULT '{}'::jsonb,
            ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
            """
        )

    def _get_or_create_source(self, cursor):
        cursor.execute(
            """
            INSERT INTO unified_data_sources (
                source_code,
                source_name,
                source_type,
                description,
                is_active,
                updated_at
            )
            VALUES (%s, %s, %s, %s, TRUE, CURRENT_TIMESTAMP)
            ON CONFLICT (source_code)
            DO UPDATE SET
                source_name = EXCLUDED.source_name,
                source_type = EXCLUDED.source_type,
                description = EXCLUDED.description,
                is_active = TRUE,
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                self.source_code,
                self.source_name,
                "KAGGLE_DATASET",
                "Kaggle üzerindeki Transfermarkt futbol veri setinden içe aktarılan veriler."
            )
        )

        return cursor.fetchone()[0]

    def _start_import_log(self, cursor, source_id):
        cursor.execute(
            """
            INSERT INTO unified_import_logs (
                source_id,
                import_type,
                status,
                file_name,
                started_at
            )
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                source_id,
                "TRANSFERMARKT_APPEARANCES_IMPORT",
                "STARTED",
                "appearances.csv"
            )
        )

        return cursor.fetchone()[0]

    def _finish_import_log(
        self,
        cursor,
        log_id,
        status,
        records_found,
        records_inserted,
        records_updated,
        error_message=None
    ):
        cursor.execute(
            """
            UPDATE unified_import_logs
            SET
                status = %s,
                records_found = %s,
                records_inserted = %s,
                records_updated = %s,
                error_message = %s,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = %s;
            """,
            (
                status,
                records_found,
                records_inserted,
                records_updated,
                error_message,
                log_id
            )
        )

    def _get_mapped_entity_id(self, cursor, source_id, entity_type, external_id):
        external_id = self._to_str(external_id)

        if external_id is None:
            return None

        cursor.execute(
            """
            SELECT unified_entity_id
            FROM unified_external_mappings
            WHERE source_id = %s
            AND entity_type = %s
            AND external_id = %s
            LIMIT 1;
            """,
            (
                source_id,
                entity_type,
                external_id
            )
        )

        row = cursor.fetchone()

        if not row:
            return None

        return row[0]

    def _aggregate_appearances(self, rows, game_lookup):
        grouped = defaultdict(
            lambda: {
                "appearances": 0,
                "starts": 0,
                "minutes_played": 0,
                "goals": 0,
                "assists": 0,
                "yellow_cards": 0,
                "red_cards": 0,
                "raw_rows_sample": []
            }
        )

        for row in rows:
            player_external_id = self._pick(row, ["player_id"])
            game_id = self._pick(row, ["game_id"])
            team_external_id = self._pick(row, ["player_club_id", "club_id", "team_id"])

            game_info = game_lookup.get(game_id, {})

            competition_external_id = (
                self._pick(row, ["competition_id"])
                or game_info.get("competition_id")
            )

            season = game_info.get("season")

            if not season:
                season = self._season_from_date(
                    self._pick(row, ["date"]) or game_info.get("date")
                )

            key = (
                player_external_id,
                team_external_id,
                competition_external_id,
                season
            )

            grouped_item = grouped[key]

            grouped_item["appearances"] += 1
            grouped_item["minutes_played"] += self._to_int(self._pick(row, ["minutes_played"]))
            grouped_item["goals"] += self._to_int(self._pick(row, ["goals"]))
            grouped_item["assists"] += self._to_int(self._pick(row, ["assists"]))
            grouped_item["yellow_cards"] += self._to_int(self._pick(row, ["yellow_cards"]))
            grouped_item["red_cards"] += self._to_int(self._pick(row, ["red_cards"]))

            if len(grouped_item["raw_rows_sample"]) < 5:
                grouped_item["raw_rows_sample"].append(row)

        return grouped

    def _upsert_season_stat(
        self,
        cursor,
        source_id,
        player_id,
        team_id,
        competition_id,
        season,
        stat
    ):
        cursor.execute(
            """
            SELECT id
            FROM unified_player_season_stats
            WHERE player_id = %s
            AND team_id IS NOT DISTINCT FROM %s
            AND competition_id IS NOT DISTINCT FROM %s
            AND season = %s
            AND source_id = %s
            LIMIT 1;
            """,
            (
                player_id,
                team_id,
                competition_id,
                season,
                source_id
            )
        )

        existing = cursor.fetchone()

        raw_data = {
            "import_type": "appearances_aggregated",
            "raw_rows_sample": stat.get("raw_rows_sample", [])
        }

        if existing:
            cursor.execute(
                """
                UPDATE unified_player_season_stats
                SET
                    appearances = %s,
                    starts = %s,
                    minutes_played = %s,
                    goals = %s,
                    assists = %s,
                    yellow_cards = %s,
                    red_cards = %s,
                    raw_data = %s::jsonb,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    stat["appearances"],
                    stat["starts"],
                    stat["minutes_played"],
                    stat["goals"],
                    stat["assists"],
                    stat["yellow_cards"],
                    stat["red_cards"],
                    self._safe_json(raw_data),
                    existing[0]
                )
            )

            return "updated"

        cursor.execute(
            """
            INSERT INTO unified_player_season_stats (
                player_id,
                team_id,
                competition_id,
                season,
                appearances,
                starts,
                minutes_played,
                goals,
                assists,
                yellow_cards,
                red_cards,
                source_id,
                raw_data,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
            """,
            (
                player_id,
                team_id,
                competition_id,
                season,
                stat["appearances"],
                stat["starts"],
                stat["minutes_played"],
                stat["goals"],
                stat["assists"],
                stat["yellow_cards"],
                stat["red_cards"],
                source_id,
                self._safe_json(raw_data)
            )
        )

        return "inserted"

    def import_appearances_to_season_stats(self, max_rows=None):
        setup_unified_football_schema()

        connection = None
        log_id = None

        try:
            if not self._file_exists("appearances.csv"):
                return {
                    "ok": False,
                    "message": "appearances.csv bulunamadı.",
                    "records_found": 0,
                    "records_inserted": 0,
                    "records_updated": 0
                }

            connection = get_connection()
            cursor = connection.cursor()

            self._ensure_optional_columns(cursor)

            source_id = self._get_or_create_source(cursor)
            log_id = self._start_import_log(cursor, source_id)

            print("Transfermarkt appearances import başladı...")
            print("Klasör:", self.kaggle_dir)
            print("Limit:", max_rows)

            game_lookup = self._build_game_lookup()
            rows = self._read_csv("appearances.csv", max_rows=max_rows)

            grouped = self._aggregate_appearances(rows, game_lookup)

            inserted = 0
            updated = 0
            skipped = 0

            for key, stat in grouped.items():
                player_external_id, team_external_id, competition_external_id, season = key

                player_id = self._get_mapped_entity_id(
                    cursor=cursor,
                    source_id=source_id,
                    entity_type="player",
                    external_id=player_external_id
                )

                if not player_id:
                    skipped += 1
                    continue

                team_id = self._get_mapped_entity_id(
                    cursor=cursor,
                    source_id=source_id,
                    entity_type="team",
                    external_id=team_external_id
                )

                competition_id = self._get_mapped_entity_id(
                    cursor=cursor,
                    source_id=source_id,
                    entity_type="competition",
                    external_id=competition_external_id
                )

                result = self._upsert_season_stat(
                    cursor=cursor,
                    source_id=source_id,
                    player_id=player_id,
                    team_id=team_id,
                    competition_id=competition_id,
                    season=season,
                    stat=stat
                )

                if result == "inserted":
                    inserted += 1
                else:
                    updated += 1

            self._finish_import_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=len(rows),
                records_inserted=inserted,
                records_updated=updated,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "max_rows": max_rows,
                "records_found": len(rows),
                "grouped_records": len(grouped),
                "records_inserted": inserted,
                "records_updated": updated,
                "records_skipped": skipped,
                "game_lookup_count": len(game_lookup),
                "message": "Transfermarkt appearances verileri sezon istatistiklerine aktarıldı."
            }

        except Exception as error:
            if connection:
                connection.rollback()

            try:
                if connection and log_id:
                    cursor = connection.cursor()

                    self._finish_import_log(
                        cursor=cursor,
                        log_id=log_id,
                        status="FAILED",
                        records_found=0,
                        records_inserted=0,
                        records_updated=0,
                        error_message=str(error)
                    )

                    connection.commit()
            except Exception:
                pass

            return {
                "ok": False,
                "message": str(error),
                "records_found": 0,
                "records_inserted": 0,
                "records_updated": 0
            }

        finally:
            if connection:
                connection.close()