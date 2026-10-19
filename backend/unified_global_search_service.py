from psycopg2 import sql as pgsql
from db import get_connection


class UnifiedGlobalSearchService:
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

    def get_global_summary(self):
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
                "unified_player_team_history",
                "unified_player_market_values",
                "unified_player_transfers",
                "unified_matches",
                "unified_match_events",
                "unified_external_mappings"
            ]

            summary = {}

            for table_name in tables:
                cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(table_name)))
                summary[table_name] = cursor.fetchone()[0]

            source_coverage = self._fetch_all(
                cursor,
                """
                SELECT
                    ds.source_code,
                    ds.source_name,
                    ds.source_type,
                    m.entity_type,
                    COUNT(*) AS mapping_count
                FROM unified_external_mappings m
                JOIN unified_data_sources ds
                    ON ds.id = m.source_id
                GROUP BY
                    ds.source_code,
                    ds.source_name,
                    ds.source_type,
                    m.entity_type
                ORDER BY
                    ds.source_code,
                    m.entity_type;
                """
            )

            quality_distribution = self._fetch_all(
                cursor,
                """
                SELECT
                    data_quality_level,
                    COUNT(*) AS player_count
                FROM unified_players
                GROUP BY data_quality_level
                ORDER BY data_quality_level;
                """
            )

            return {
                "ok": True,
                "summary": summary,
                "source_coverage": source_coverage,
                "quality_distribution": quality_distribution,
                "message": "Unified global veri havuzu özeti getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "summary": {},
                "source_coverage": [],
                "quality_distribution": [],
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
                    p.date_of_birth,
                    nc.country_name AS nationality_country,
                    p.height,
                    p.weight,
                    p.preferred_foot,
                    p.primary_position,
                    p.detailed_position,
                    p.data_quality_level,
                    current_team.team_name AS current_team_name,
                    latest_value.market_value AS latest_market_value,
                    latest_value.currency AS latest_market_value_currency,
                    latest_value.market_value_date AS latest_market_value_date,
                    source_info.source_codes,
                    source_info.source_names
                FROM unified_players p
                LEFT JOIN unified_countries nc
                    ON nc.id = p.nationality_country_id

                LEFT JOIN LATERAL (
                    SELECT
                        t.team_name
                    FROM unified_player_team_history h
                    JOIN unified_teams t
                        ON t.id = h.team_id
                    WHERE h.player_id = p.id
                    ORDER BY h.is_current DESC, h.id DESC
                    LIMIT 1
                ) current_team ON TRUE

                LEFT JOIN LATERAL (
                    SELECT
                        mv.market_value,
                        mv.currency,
                        mv.market_value_date
                    FROM unified_player_market_values mv
                    WHERE mv.player_id = p.id
                    ORDER BY mv.id DESC
                    LIMIT 1
                ) latest_value ON TRUE

                LEFT JOIN LATERAL (
                    SELECT
                        STRING_AGG(DISTINCT ds.source_code, ', ') AS source_codes,
                        STRING_AGG(DISTINCT ds.source_name, ', ') AS source_names
                    FROM unified_external_mappings m
                    JOIN unified_data_sources ds
                        ON ds.id = m.source_id
                    WHERE m.entity_type = 'player'
                    AND m.unified_entity_id = p.id
                ) source_info ON TRUE

                WHERE
                    LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.firstname, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(p.lastname, '')) LIKE LOWER(%s)

                ORDER BY
                    p.data_quality_level DESC,
                    latest_value.market_value DESC NULLS LAST,
                    p.player_name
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
                "message": "Unified global oyuncu arama sonucu getirildi."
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

    def get_player_profile(self, player_id):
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
                    birth_country.country_name AS birth_country,
                    nationality_country.country_name AS nationality_country,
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
                LEFT JOIN unified_countries birth_country
                    ON birth_country.id = p.birth_country_id
                LEFT JOIN unified_countries nationality_country
                    ON nationality_country.id = p.nationality_country_id
                WHERE p.id = %s
                LIMIT 1;
                """,
                (player_id,)
            )

            if not player:
                return {
                    "ok": False,
                    "player": None,
                    "current_team": None,
                    "team_history": [],
                    "market_values": [],
                    "transfers": [],
                    "sources": [],
                    "message": "Oyuncu bulunamadı."
                }

            current_team = self._fetch_one(
                cursor,
                """
                SELECT
                    h.id,
                    t.id AS team_id,
                    t.team_name,
                    c.competition_name,
                    h.season,
                    h.start_date,
                    h.end_date,
                    h.jersey_number,
                    h.is_current,
                    ds.source_code,
                    ds.source_name
                FROM unified_player_team_history h
                LEFT JOIN unified_teams t
                    ON t.id = h.team_id
                LEFT JOIN unified_competitions c
                    ON c.id = h.competition_id
                LEFT JOIN unified_data_sources ds
                    ON ds.id = h.source_id
                WHERE h.player_id = %s
                ORDER BY h.is_current DESC, h.id DESC
                LIMIT 1;
                """,
                (player_id,)
            )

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
                ORDER BY h.is_current DESC, h.id DESC
                LIMIT 30;
                """,
                (player_id,)
            )

            market_values = self._fetch_all(
                cursor,
                """
                SELECT
                    mv.id,
                    mv.market_value,
                    mv.currency,
                    mv.market_value_date,
                    ds.source_code,
                    ds.source_name,
                    mv.created_at
                FROM unified_player_market_values mv
                LEFT JOIN unified_data_sources ds
                    ON ds.id = mv.source_id
                WHERE mv.player_id = %s
                ORDER BY mv.id DESC
                LIMIT 30;
                """,
                (player_id,)
            )

            transfers = self._fetch_all(
                cursor,
                """
                SELECT
                    tr.id,
                    from_team.team_name AS from_team_name,
                    to_team.team_name AS to_team_name,
                    tr.transfer_date,
                    tr.transfer_fee,
                    tr.currency,
                    tr.transfer_type,
                    ds.source_code,
                    ds.source_name,
                    tr.created_at
                FROM unified_player_transfers tr
                LEFT JOIN unified_teams from_team
                    ON from_team.id = tr.from_team_id
                LEFT JOIN unified_teams to_team
                    ON to_team.id = tr.to_team_id
                LEFT JOIN unified_data_sources ds
                    ON ds.id = tr.source_id
                WHERE tr.player_id = %s
                ORDER BY tr.transfer_date DESC NULLS LAST, tr.id DESC
                LIMIT 30;
                """,
                (player_id,)
            )

            sources = self._fetch_all(
                cursor,
                """
                SELECT
                    m.entity_type,
                    m.external_id,
                    m.external_name,
                    ds.source_code,
                    ds.source_name,
                    ds.source_type,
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
                "current_team": current_team,
                "team_history": team_history,
                "market_values": market_values,
                "transfers": transfers,
                "sources": sources,
                "message": "Unified global oyuncu profili getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "player": None,
                "current_team": None,
                "team_history": [],
                "market_values": [],
                "transfers": [],
                "sources": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_top_market_value_players(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            data = self._fetch_all(
                cursor,
                """
                SELECT
                    p.id AS player_id,
                    p.player_name,
                    p.date_of_birth,
                    nc.country_name AS nationality_country,
                    p.primary_position,
                    p.detailed_position,
                    p.data_quality_level,
                    mv.market_value,
                    mv.currency,
                    mv.market_value_date,
                    current_team.team_name AS current_team_name,
                    ds.source_code,
                    ds.source_name
                FROM unified_player_market_values mv
                JOIN unified_players p
                    ON p.id = mv.player_id
                LEFT JOIN unified_countries nc
                    ON nc.id = p.nationality_country_id
                LEFT JOIN unified_data_sources ds
                    ON ds.id = mv.source_id

                LEFT JOIN LATERAL (
                    SELECT
                        t.team_name
                    FROM unified_player_team_history h
                    JOIN unified_teams t
                        ON t.id = h.team_id
                    WHERE h.player_id = p.id
                    ORDER BY h.is_current DESC, h.id DESC
                    LIMIT 1
                ) current_team ON TRUE

                WHERE mv.market_value IS NOT NULL
                ORDER BY mv.market_value DESC NULLS LAST
                LIMIT %s;
                """,
                (limit,)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "En yüksek piyasa değerli oyuncular getirildi."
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

    def get_source_coverage(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            sources = self._fetch_all(
                cursor,
                """
                SELECT
                    ds.id,
                    ds.source_code,
                    ds.source_name,
                    ds.source_type,
                    ds.is_active,
                    ds.created_at,
                    ds.updated_at
                FROM unified_data_sources ds
                ORDER BY ds.source_code;
                """
            )

            mapping_counts = self._fetch_all(
                cursor,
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

            import_logs = self._fetch_all(
                cursor,
                """
                SELECT
                    ds.source_code,
                    l.import_type,
                    l.status,
                    l.records_found,
                    l.records_inserted,
                    l.records_updated,
                    l.started_at,
                    l.finished_at
                FROM unified_import_logs l
                LEFT JOIN unified_data_sources ds
                    ON ds.id = l.source_id
                ORDER BY l.started_at DESC
                LIMIT 30;
                """
            )

            return {
                "ok": True,
                "sources": sources,
                "mapping_counts": mapping_counts,
                "import_logs": import_logs,
                "message": "Unified veri kaynağı kapsamı getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "sources": [],
                "mapping_counts": [],
                "import_logs": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()