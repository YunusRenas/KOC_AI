import time

from db import get_connection
from unified_transfermarkt_import_service import UnifiedTransfermarktImportService
from unified_transfermarkt_appearances_import_service import UnifiedTransfermarktAppearancesImportService


class UnifiedDataExpansionService:
    def _fetch_one_dict(self, cursor):
        row = cursor.fetchone()

        if not row:
            return {}

        columns = [description[0] for description in cursor.description]
        result = {}

        for index, column in enumerate(columns):
            result[column] = row[index]

        return result

    def _fetch_all_dicts(self, cursor):
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                item[column] = row[index]

            results.append(item)

        return results

    def _get_table_count(self, cursor, table_name):
        cursor.execute(f"SELECT COUNT(*) AS count FROM {table_name};")
        return cursor.fetchone()[0]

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

            cursor.execute(
                """
                SELECT
                    id,
                    source_file,
                    import_type,
                    status,
                    imported_rows,
                    skipped_rows,
                    error_message,
                    created_at
                FROM unified_import_logs
                ORDER BY id DESC
                LIMIT 20;
                """
            )
            latest_import_logs = self._fetch_all_dicts(cursor)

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