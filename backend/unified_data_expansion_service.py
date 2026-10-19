from psycopg2 import sql as pgsql
import time
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_transfermarkt_import_service import UnifiedTransfermarktImportService
from unified_transfermarkt_appearances_import_service import UnifiedTransfermarktAppearancesImportService


class UnifiedDataExpansionService:
    def _clean_value(self, value):
        if isinstance(value, Decimal):
            return float(value)

        if isinstance(value, (date, datetime)):
            return value.isoformat()

        return value

    def _fetch_one_dict(self, cursor):
        row = cursor.fetchone()

        if not row:
            return {}

        columns = [description[0] for description in cursor.description]
        result = {}

        for index, column in enumerate(columns):
            result[column] = self._clean_value(row[index])

        return result

    def _fetch_all_dicts(self, cursor):
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                item[column] = self._clean_value(row[index])

            results.append(item)

        return results

    def _get_table_count(self, cursor, table_name):
        cursor.execute(pgsql.SQL("SELECT COUNT(*) AS count FROM {};").format(pgsql.Identifier(table_name)))
        return cursor.fetchone()[0]

    def _get_table_columns(self, cursor, table_name):
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND table_name = %s
            ORDER BY ordinal_position;
            """,
            (table_name,)
        )

        rows = cursor.fetchall()
        return {row[0] for row in rows}

    def _first_existing_column(self, columns, candidates):
        for candidate in candidates:
            if candidate in columns:
                return candidate

        return None

    def _get_latest_import_logs(self, cursor):
        columns = self._get_table_columns(
            cursor=cursor,
            table_name="unified_import_logs"
        )

        if not columns:
            return []

        id_column = self._first_existing_column(
            columns,
            ["id", "log_id"]
        )

        source_file_column = self._first_existing_column(
            columns,
            [
                "source_file",
                "file_name",
                "filename",
                "file_path",
                "source_path",
                "csv_file",
                "dataset_file",
                "source_id"
            ]
        )

        import_type_column = self._first_existing_column(
            columns,
            [
                "import_type",
                "entity_type",
                "operation_type",
                "log_type"
            ]
        )

        status_column = self._first_existing_column(
            columns,
            [
                "status",
                "import_status",
                "result_status"
            ]
        )

        imported_rows_column = self._first_existing_column(
            columns,
            [
                "imported_rows",
                "inserted_rows",
                "processed_rows",
                "row_count",
                "success_count"
            ]
        )

        skipped_rows_column = self._first_existing_column(
            columns,
            [
                "skipped_rows",
                "ignored_rows",
                "failed_rows",
                "error_rows",
                "skip_count"
            ]
        )

        error_message_column = self._first_existing_column(
            columns,
            [
                "error_message",
                "error",
                "message",
                "details"
            ]
        )

        created_at_column = self._first_existing_column(
            columns,
            [
                "created_at",
                "started_at",
                "finished_at",
                "imported_at",
                "updated_at"
            ]
        )

        select_parts = []

        if id_column:
            select_parts.append(f"{id_column} AS id")
        else:
            select_parts.append("NULL::INT AS id")

        if source_file_column:
            select_parts.append(f"{source_file_column}::TEXT AS source_file")
        else:
            select_parts.append("NULL::TEXT AS source_file")

        if import_type_column:
            select_parts.append(f"{import_type_column}::TEXT AS import_type")
        else:
            select_parts.append("NULL::TEXT AS import_type")

        if status_column:
            select_parts.append(f"{status_column}::TEXT AS status")
        else:
            select_parts.append("NULL::TEXT AS status")

        if imported_rows_column:
            select_parts.append(f"{imported_rows_column} AS imported_rows")
        else:
            select_parts.append("0::INT AS imported_rows")

        if skipped_rows_column:
            select_parts.append(f"{skipped_rows_column} AS skipped_rows")
        else:
            select_parts.append("0::INT AS skipped_rows")

        if error_message_column:
            select_parts.append(f"{error_message_column}::TEXT AS error_message")
        else:
            select_parts.append("NULL::TEXT AS error_message")

        if created_at_column:
            select_parts.append(f"{created_at_column} AS created_at")
        else:
            select_parts.append("NULL::TIMESTAMP AS created_at")

        order_sql = ""

        if id_column:
            order_sql = f"ORDER BY {id_column} DESC"
        elif created_at_column:
            order_sql = f"ORDER BY {created_at_column} DESC"

        query = f"""
            SELECT
                {", ".join(select_parts)}
            FROM unified_import_logs
            {order_sql}
            LIMIT 20;
        """

        cursor.execute(query)
        return self._fetch_all_dicts(cursor)

    def get_expansion_profiles(self):
        return {
            "pilot": {
                "core_limit": 1000,
                "appearances_limit": 5000,
                "description": "Hızlı test için küçük veri genişletme."
            },
            "medium": {
                "core_limit": 10000,
                "appearances_limit": 50000,
                "description": "Güvenli orta seviye veri genişletme."
            },
            "large": {
                "core_limit": 50000,
                "appearances_limit": 200000,
                "description": "Daha geniş veri denemesi. Biraz uzun sürebilir."
            }
        }

    def get_summary(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            table_names = [
                "unified_data_sources",
                "unified_countries",
                "unified_competitions",
                "unified_teams",
                "unified_players",
                "unified_player_team_history",
                "unified_player_market_values",
                "unified_player_transfers",
                "unified_player_season_stats",
                "unified_external_mappings",
                "unified_import_logs"
            ]

            table_counts = {}

            for table_name in table_names:
                table_counts[table_name] = self._get_table_count(
                    cursor=cursor,
                    table_name=table_name
                )

            cursor.execute(
                """
                SELECT
                    COUNT(*) AS stat_rows,
                    COUNT(DISTINCT player_id) AS players_with_stats,
                    COUNT(DISTINCT team_id) AS teams_with_stats,
                    COUNT(DISTINCT competition_id) AS competitions_with_stats,
                    COALESCE(SUM(appearances), 0) AS total_appearances,
                    COALESCE(SUM(minutes_played), 0) AS total_minutes,
                    COALESCE(SUM(goals), 0) AS total_goals,
                    COALESCE(SUM(assists), 0) AS total_assists
                FROM unified_player_season_stats;
                """
            )
            performance_summary = self._fetch_one_dict(cursor)

            cursor.execute(
                """
                SELECT
                    ds.source_code,
                    m.entity_type,
                    COUNT(*) AS count
                FROM unified_external_mappings m
                JOIN unified_data_sources ds
                    ON ds.id = m.source_id
                GROUP BY ds.source_code, m.entity_type
                ORDER BY ds.source_code, m.entity_type;
                """
            )
            source_mapping_counts = self._fetch_all_dicts(cursor)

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
                    (
                        COALESCE(s.goals, 0)
                        + COALESCE(s.assists, 0)
                    ) AS goal_contributions
                FROM unified_player_season_stats s
                JOIN unified_players p
                    ON p.id = s.player_id
                LEFT JOIN unified_teams t
                    ON t.id = s.team_id
                LEFT JOIN unified_competitions c
                    ON c.id = s.competition_id
                ORDER BY
                    goal_contributions DESC,
                    s.goals DESC,
                    s.minutes_played DESC
                LIMIT 20;
                """
            )
            top_performance_samples = self._fetch_all_dicts(cursor)

            latest_import_logs = self._get_latest_import_logs(cursor)

            return {
                "ok": True,
                "profiles": self.get_expansion_profiles(),
                "table_counts": table_counts,
                "performance_summary": performance_summary,
                "source_mapping_counts": source_mapping_counts,
                "top_performance_samples": top_performance_samples,
                "latest_import_logs": latest_import_logs,
                "message": "Veri genişletme özeti getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "profiles": self.get_expansion_profiles(),
                "table_counts": {},
                "performance_summary": {},
                "source_mapping_counts": [],
                "top_performance_samples": [],
                "latest_import_logs": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def run_expansion(self, core_limit=1000, appearances_limit=5000):
        start_time = time.time()

        try:
            core_service = UnifiedTransfermarktImportService()
            appearances_service = UnifiedTransfermarktAppearancesImportService()

            core_result = core_service.import_transfermarkt_core(
                max_rows_per_file=core_limit
            )

            if not core_result.get("ok"):
                return {
                    "ok": False,
                    "core_limit": core_limit,
                    "appearances_limit": appearances_limit,
                    "core_result": core_result,
                    "appearances_result": None,
                    "summary": self.get_summary(),
                    "duration_seconds": round(time.time() - start_time, 2),
                    "message": "Core import başarısız oldu. Appearances import çalıştırılmadı."
                }

            appearances_result = appearances_service.import_appearances_to_season_stats(
                max_rows=appearances_limit
            )

            summary = self.get_summary()
            duration_seconds = round(time.time() - start_time, 2)

            return {
                "ok": core_result.get("ok") and appearances_result.get("ok"),
                "core_limit": core_limit,
                "appearances_limit": appearances_limit,
                "core_result": core_result,
                "appearances_result": appearances_result,
                "summary": summary,
                "duration_seconds": duration_seconds,
                "message": "Transfermarkt veri genişletme işlemi tamamlandı."
            }

        except Exception as error:
            return {
                "ok": False,
                "core_limit": core_limit,
                "appearances_limit": appearances_limit,
                "core_result": None,
                "appearances_result": None,
                "summary": self.get_summary(),
                "duration_seconds": round(time.time() - start_time, 2),
                "message": str(error)
            }

    def run_profile(self, profile_name):
        profiles = self.get_expansion_profiles()

        if profile_name not in profiles:
            return {
                "ok": False,
                "profile": profile_name,
                "available_profiles": list(profiles.keys()),
                "message": "Geçersiz veri genişletme profili."
            }

        profile = profiles[profile_name]

        result = self.run_expansion(
            core_limit=profile["core_limit"],
            appearances_limit=profile["appearances_limit"]
        )

        result["profile"] = profile_name
        result["profile_description"] = profile["description"]

        return result