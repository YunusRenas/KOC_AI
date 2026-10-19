from psycopg2 import sql as pgsql
from db import get_connection


class UnifiedQueryService:
    def _to_iso(self, value):
        if value is None:
            return None

        try:
            return value.isoformat()
        except Exception:
            return str(value)

    def _rows_to_dicts(self, cursor, rows):
        columns = [description[0] for description in cursor.description]

        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                value = row[index]

                if column.endswith("_at"):
                    value = self._to_iso(value)

                item[column] = value

            results.append(item)

        return results

    def _fetch_all(self, cursor, query, params=None):
        cursor.execute(query, params or ())
        rows = cursor.fetchall()
        return self._rows_to_dicts(cursor, rows)

    def _fetch_one(self, cursor, query, params=None):
        cursor.execute(query, params or ())
        row = cursor.fetchone()

        if not row:
            return None

        return self._rows_to_dicts(cursor, [row])[0]

    def get_unified_summary(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            tables = [
                "unified_data_sources",
                "unified_countries",
                "unified_competitions",
                "unified_teams",
                "unified_players",
                "unified_external_mappings",
                "unified_player_team_history",
                "unified_player_season_stats",
                "unified_player_market_values",
                "unified_player_transfers",
                "unified_matches",
                "unified_match_events",
                "unified_import_logs"
            ]

            summary = {}

            for table_name in tables:
                cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(table_name)))
                summary[table_name] = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT MAX(finished_at)
                FROM unified_import_logs
                WHERE status = 'SUCCESS';
                """
            )

            last_successful_import = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT
                    source_code,
                    source_name,
                    source_type,
                    is_active
                FROM unified_data_sources
                ORDER BY source_code;
                """
            )

            data_sources = self._rows_to_dicts(cursor, cursor.fetchall())

            return {
                "ok": True,
                "summary": summary,
                "data_sources": data_sources,
                "last_successful_import": self._to_iso(last_successful_import),
                "message": "Unified Football Data özeti getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "summary": {},
                "data_sources": [],
                "last_successful_import": None,
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_data_sources(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    id,
                    source_code,
                    source_name,
                    source_type,
                    description,
                    is_active,
                    created_at,
                    updated_at
                FROM unified_data_sources
                ORDER BY source_code
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified veri kaynakları getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_competitions(self, limit=100):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    c.id,
                    c.competition_name,
                    co.country_name,
                    c.competition_type,
                    c.tier_level,
                    c.gender,
                    c.season_format,
                    c.is_active,
                    c.created_at,
                    c.updated_at
                FROM unified_competitions c
                LEFT JOIN unified_countries co
                    ON co.id = c.country_id
                ORDER BY c.competition_name
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified lig/organizasyon verileri getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_teams(self, limit=100):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    t.id,
                    t.team_name,
                    t.short_name,
                    co.country_name,
                    t.founded_year,
                    t.team_type,
                    t.logo_url,
                    t.created_at,
                    t.updated_at
                FROM unified_teams t
                LEFT JOIN unified_countries co
                    ON co.id = t.country_id
                ORDER BY t.team_name
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified takım verileri getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def search_teams(self, keyword, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    t.id,
                    t.team_name,
                    t.short_name,
                    co.country_name,
                    t.founded_year,
                    t.team_type,
                    t.logo_url,
                    t.created_at,
                    t.updated_at
                FROM unified_teams t
                LEFT JOIN unified_countries co
                    ON co.id = t.country_id
                WHERE
                    LOWER(COALESCE(t.team_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(t.short_name, '')) LIKE LOWER(%s)
                ORDER BY t.team_name
                LIMIT %s;
                """,
                (
                    search_value,
                    search_value,
                    limit
                )
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified takım arama sonucu getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_players(self, limit=100):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    p.firstname,
                    p.lastname,
                    p.date_of_birth,
                    bc.country_name AS birth_country,
                    nc.country_name AS nationality_country,
                    p.gender,
                    p.height,
                    p.weight,
                    p.preferred_foot,
                    p.primary_position,
                    p.detailed_position,
                    p.image_url,
                    p.data_quality_level,
                    p.created_at,
                    p.updated_at
                FROM unified_players p
                LEFT JOIN unified_countries bc
                    ON bc.id = p.birth_country_id
                LEFT JOIN unified_countries nc
                    ON nc.id = p.nationality_country_id
                ORDER BY p.player_name
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified oyuncu verileri getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def search_players(self, keyword, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    p.firstname,
                    p.lastname,
                    p.date_of_birth,
                    bc.country_name AS birth_country,
                    nc.country_name AS nationality_country,
                    p.gender,
                    p.height,
                    p.weight,
                    p.preferred_foot,
                    p.primary_position,
                    p.detailed_position,
                    p.image_url,
                    p.data_quality_level,
                    p.created_at,
                    p.updated_at
                FROM unified_players p
                LEFT JOIN unified_countries bc
                    ON bc.id = p.birth_country_id
                LEFT JOIN unified_countries nc
                    ON nc.id = p.nationality_country_id
                WHERE
                    LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.firstname, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.lastname, '')) LIKE LOWER(%s)
                ORDER BY p.player_name
                LIMIT %s;
                """,
                (
                    search_value,
                    search_value,
                    search_value,
                    search_value,
                    limit
                )
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified oyuncu arama sonucu getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_player_detail(self, player_id):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            player = self._fetch_one(
                cursor,
                """
                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    p.firstname,
                    p.lastname,
                    p.date_of_birth,
                    bc.country_name AS birth_country,
                    nc.country_name AS nationality_country,
                    p.gender,
                    p.height,
                    p.weight,
                    p.preferred_foot,
                    p.primary_position,
                    p.detailed_position,
                    p.image_url,
                    p.data_quality_level,
                    p.created_at,
                    p.updated_at
                FROM unified_players p
                LEFT JOIN unified_countries bc
                    ON bc.id = p.birth_country_id
                LEFT JOIN unified_countries nc
                    ON nc.id = p.nationality_country_id
                WHERE p.id = %s
                LIMIT 1;
                """,
                (player_id,)
            )

            if not player:
                return {
                    "ok": False,
                    "player": None,
                    "team_history": [],
                    "external_mappings": [],
                    "message": "Oyuncu bulunamadı."
                }

            team_history = self._fetch_all(
                cursor,
                """
                SELECT
                    h.id,
                    t.team_name,
                    c.competition_name,
                    h.season,
                    h.start_date,
                    h.end_date,
                    h.jersey_number,
                    h.is_current,
                    ds.source_code,
                    ds.source_name,
                    h.created_at,
                    h.updated_at
                FROM unified_player_team_history h
                LEFT JOIN unified_teams t
                    ON t.id = h.team_id
                LEFT JOIN unified_competitions c
                    ON c.id = h.competition_id
                LEFT JOIN unified_data_sources ds
                    ON ds.id = h.source_id
                WHERE h.player_id = %s
                ORDER BY h.is_current DESC, h.start_date DESC NULLS LAST;
                """,
                (player_id,)
            )

            external_mappings = self._fetch_all(
                cursor,
                """
                SELECT
                    m.entity_type,
                    m.external_id,
                    m.external_name,
                    ds.source_code,
                    ds.source_name,
                    m.created_at,
                    m.updated_at
                FROM unified_external_mappings m
                JOIN unified_data_sources ds
                    ON ds.id = m.source_id
                WHERE m.entity_type = 'player'
                AND m.unified_entity_id = %s
                ORDER BY ds.source_code;
                """,
                (player_id,)
            )

            return {
                "ok": True,
                "player": player,
                "team_history": team_history,
                "external_mappings": external_mappings,
                "message": "Unified oyuncu detayı getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "player": None,
                "team_history": [],
                "external_mappings": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_team_players(self, team_id, only_current=True, limit=200):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            if only_current:
                query = """
                    SELECT
                        p.id AS player_id,
                        p.player_name,
                        p.display_name,
                        p.date_of_birth,
                        p.height,
                        p.weight,
                        p.primary_position,
                        p.detailed_position,
                        p.data_quality_level,
                        h.jersey_number,
                        h.start_date,
                        h.end_date,
                        h.is_current,
                        t.team_name,
                        ds.source_code
                    FROM unified_player_team_history h
                    JOIN unified_players p
                        ON p.id = h.player_id
                    JOIN unified_teams t
                        ON t.id = h.team_id
                    LEFT JOIN unified_data_sources ds
                        ON ds.id = h.source_id
                    WHERE h.team_id = %s
                    AND h.is_current = TRUE
                    ORDER BY p.player_name
                    LIMIT %s;
                """
            else:
                query = """
                    SELECT
                        p.id AS player_id,
                        p.player_name,
                        p.display_name,
                        p.date_of_birth,
                        p.height,
                        p.weight,
                        p.primary_position,
                        p.detailed_position,
                        p.data_quality_level,
                        h.jersey_number,
                        h.start_date,
                        h.end_date,
                        h.is_current,
                        t.team_name,
                        ds.source_code
                    FROM unified_player_team_history h
                    JOIN unified_players p
                        ON p.id = h.player_id
                    JOIN unified_teams t
                        ON t.id = h.team_id
                    LEFT JOIN unified_data_sources ds
                        ON ds.id = h.source_id
                    WHERE h.team_id = %s
                    ORDER BY h.is_current DESC, p.player_name
                    LIMIT %s;
                """

            data = self._fetch_all(
                cursor,
                query,
                (
                    team_id,
                    limit
                )
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified takım oyuncuları getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_import_logs(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    l.id,
                    ds.source_code,
                    ds.source_name,
                    l.import_type,
                    l.status,
                    l.file_name,
                    l.records_found,
                    l.records_inserted,
                    l.records_updated,
                    l.error_message,
                    l.started_at,
                    l.finished_at
                FROM unified_import_logs l
                LEFT JOIN unified_data_sources ds
                    ON ds.id = l.source_id
                ORDER BY l.started_at DESC
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Unified import logları getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()