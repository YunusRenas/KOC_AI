from db import get_connection


class UnifiedScoutFilterService:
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

    def _safe_age_sql(self):
        return """
            CASE
                WHEN p.safe_birth_date IS NULL THEN NULL
                ELSE EXTRACT(YEAR FROM AGE(CURRENT_DATE, p.safe_birth_date))::INT
            END
        """

    def get_filter_options(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            positions = self._fetch_all(
                cursor,
                """
                SELECT
                    COALESCE(primary_position, 'Unknown') AS position,
                    COUNT(*) AS player_count
                FROM unified_players
                GROUP BY COALESCE(primary_position, 'Unknown')
                ORDER BY player_count DESC, position
                LIMIT 50;
                """
            )

            detailed_positions = self._fetch_all(
                cursor,
                """
                SELECT
                    COALESCE(detailed_position, 'Unknown') AS detailed_position,
                    COUNT(*) AS player_count
                FROM unified_players
                GROUP BY COALESCE(detailed_position, 'Unknown')
                ORDER BY player_count DESC, detailed_position
                LIMIT 80;
                """
            )

            nationalities = self._fetch_all(
                cursor,
                """
                SELECT
                    COALESCE(c.country_name, 'Unknown') AS country_name,
                    COUNT(*) AS player_count
                FROM unified_players p
                LEFT JOIN unified_countries c
                    ON c.id = p.nationality_country_id
                GROUP BY COALESCE(c.country_name, 'Unknown')
                ORDER BY player_count DESC, country_name
                LIMIT 80;
                """
            )

            teams = self._fetch_all(
                cursor,
                """
                SELECT
                    t.team_name,
                    COUNT(*) AS player_count
                FROM unified_player_team_history h
                JOIN unified_teams t
                    ON t.id = h.team_id
                GROUP BY t.team_name
                ORDER BY player_count DESC, t.team_name
                LIMIT 80;
                """
            )

            feet = self._fetch_all(
                cursor,
                """
                SELECT
                    COALESCE(preferred_foot, 'Unknown') AS preferred_foot,
                    COUNT(*) AS player_count
                FROM unified_players
                GROUP BY COALESCE(preferred_foot, 'Unknown')
                ORDER BY player_count DESC, preferred_foot;
                """
            )

            quality_levels = self._fetch_all(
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
                "positions": positions,
                "detailed_positions": detailed_positions,
                "nationalities": nationalities,
                "teams": teams,
                "feet": feet,
                "quality_levels": quality_levels,
                "message": "Scout filtre seçenekleri getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "positions": [],
                "detailed_positions": [],
                "nationalities": [],
                "teams": [],
                "feet": [],
                "quality_levels": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def search_scout_players(
        self,
        keyword=None,
        position=None,
        nationality=None,
        team=None,
        preferred_foot=None,
        min_age=None,
        max_age=None,
        min_market_value=None,
        max_market_value=None,
        min_quality=1,
        limit=100
    ):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            safe_age_sql = self._safe_age_sql()

            where_clauses = []
            params = []

            if keyword:
                search_value = f"%{keyword}%"
                where_clauses.append(
                    """
                    (
                        LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.firstname, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.lastname, '')) LIKE LOWER(%s)
                    )
                    """
                )
                params.extend([search_value, search_value, search_value, search_value])

            if position:
                position_value = f"%{position}%"
                where_clauses.append(
                    """
                    (
                        LOWER(COALESCE(p.primary_position, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.detailed_position, '')) LIKE LOWER(%s)
                    )
                    """
                )
                params.extend([position_value, position_value])

            if nationality:
                nationality_value = f"%{nationality}%"
                where_clauses.append(
                    "LOWER(COALESCE(nc.country_name, '')) LIKE LOWER(%s)"
                )
                params.append(nationality_value)

            if team:
                team_value = f"%{team}%"
                where_clauses.append(
                    "LOWER(COALESCE(current_team.team_name, '')) LIKE LOWER(%s)"
                )
                params.append(team_value)

            if preferred_foot:
                foot_value = f"%{preferred_foot}%"
                where_clauses.append(
                    "LOWER(COALESCE(p.preferred_foot, '')) LIKE LOWER(%s)"
                )
                params.append(foot_value)

            if min_age is not None:
                where_clauses.append(
                    f"""
                    ({safe_age_sql}) IS NOT NULL
                    AND ({safe_age_sql}) >= %s
                    """
                )
                params.append(min_age)

            if max_age is not None:
                where_clauses.append(
                    f"""
                    ({safe_age_sql}) IS NOT NULL
                    AND ({safe_age_sql}) <= %s
                    """
                )
                params.append(max_age)

            if min_market_value is not None:
                where_clauses.append(
                    "latest_value.market_value IS NOT NULL AND latest_value.market_value >= %s"
                )
                params.append(min_market_value)

            if max_market_value is not None:
                where_clauses.append(
                    "latest_value.market_value IS NOT NULL AND latest_value.market_value <= %s"
                )
                params.append(max_market_value)

            if min_quality is not None:
                where_clauses.append("p.data_quality_level >= %s")
                params.append(min_quality)

            where_sql = ""

            if where_clauses:
                where_sql = "WHERE " + " AND ".join(where_clauses)

            params.append(limit)

            query = f"""
                WITH player_base AS (
                    SELECT
                        p.*,
                        CASE
                            WHEN p.date_of_birth IS NULL THEN NULL
                            WHEN p.date_of_birth::text ~ '^\\d{{4}}-\\d{{2}}-\\d{{2}}$'
                                THEN p.date_of_birth::text::date
                            ELSE NULL
                        END AS safe_birth_date
                    FROM unified_players p
                )

                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    p.date_of_birth,
                    ({safe_age_sql}) AS age,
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

                    performance.total_appearances,
                    performance.total_minutes,
                    performance.total_goals,
                    performance.total_assists,
                    performance.total_yellow_cards,
                    performance.total_red_cards,
                    performance.goal_contributions,
                    performance.goals_per_90,
                    performance.assists_per_90,
                    performance.goal_contributions_per_90,

                    source_info.source_codes,
                    source_info.source_names,

                    CASE
                        WHEN ({safe_age_sql}) IS NOT NULL
                             AND ({safe_age_sql}) BETWEEN 16 AND 23
                            THEN 25
                        WHEN ({safe_age_sql}) IS NOT NULL
                             AND ({safe_age_sql}) BETWEEN 24 AND 27
                            THEN 12
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN latest_value.market_value IS NOT NULL
                             AND latest_value.market_value <= 5000000
                            THEN 20
                        WHEN latest_value.market_value IS NOT NULL
                             AND latest_value.market_value <= 15000000
                            THEN 12
                        WHEN latest_value.market_value IS NOT NULL
                            THEN 5
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN p.data_quality_level >= 3 THEN 20
                        WHEN p.data_quality_level = 2 THEN 10
                        ELSE 5
                    END
                    +
                    CASE
                        WHEN current_team.team_name IS NOT NULL THEN 10
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN source_info.source_codes IS NOT NULL THEN 5
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN performance.total_minutes >= 1800 THEN 15
                        WHEN performance.total_minutes >= 900 THEN 10
                        WHEN performance.total_minutes >= 300 THEN 5
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN performance.goal_contributions >= 20 THEN 15
                        WHEN performance.goal_contributions >= 10 THEN 10
                        WHEN performance.goal_contributions >= 5 THEN 5
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN performance.goal_contributions_per_90 >= 0.70 THEN 10
                        WHEN performance.goal_contributions_per_90 >= 0.40 THEN 6
                        WHEN performance.goal_contributions_per_90 >= 0.20 THEN 3
                        ELSE 0
                    END
                    AS scout_score

                FROM player_base p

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
                        COALESCE(SUM(s.appearances), 0)::INT AS total_appearances,
                        COALESCE(SUM(s.minutes_played), 0)::INT AS total_minutes,
                        COALESCE(SUM(s.goals), 0)::INT AS total_goals,
                        COALESCE(SUM(s.assists), 0)::INT AS total_assists,
                        COALESCE(SUM(s.yellow_cards), 0)::INT AS total_yellow_cards,
                        COALESCE(SUM(s.red_cards), 0)::INT AS total_red_cards,
                        (
                            COALESCE(SUM(s.goals), 0)
                            + COALESCE(SUM(s.assists), 0)
                        )::INT AS goal_contributions,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND((COALESCE(SUM(s.goals), 0)::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS goals_per_90,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND((COALESCE(SUM(s.assists), 0)::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS assists_per_90,
                        CASE
                            WHEN COALESCE(SUM(s.minutes_played), 0) > 0
                                THEN ROUND(((COALESCE(SUM(s.goals), 0) + COALESCE(SUM(s.assists), 0))::NUMERIC * 90) / COALESCE(SUM(s.minutes_played), 0), 2)
                            ELSE NULL
                        END AS goal_contributions_per_90
                    FROM unified_player_season_stats s
                    WHERE s.player_id = p.id
                ) performance ON TRUE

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

                {where_sql}

                ORDER BY
                    scout_score DESC,
                    performance.goal_contributions DESC NULLS LAST,
                    performance.total_minutes DESC NULLS LAST,
                    latest_value.market_value DESC NULLS LAST,
                    p.data_quality_level DESC,
                    p.player_name
                LIMIT %s;
            """

            data = self._fetch_all(
                cursor,
                query,
                tuple(params)
            )

            return {
                "ok": True,
                "count": len(data),
                "filters": {
                    "keyword": keyword,
                    "position": position,
                    "nationality": nationality,
                    "team": team,
                    "preferred_foot": preferred_foot,
                    "min_age": min_age,
                    "max_age": max_age,
                    "min_market_value": min_market_value,
                    "max_market_value": max_market_value,
                    "min_quality": min_quality,
                    "limit": limit
                },
                "data": data,
                "message": "Scout filtreli oyuncu arama sonucu getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "filters": {},
                "data": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_young_talent_candidates(
        self,
        max_age=23,
        max_market_value=10000000,
        min_quality=2,
        limit=50
    ):
        return self.search_scout_players(
            keyword=None,
            position=None,
            nationality=None,
            team=None,
            preferred_foot=None,
            min_age=16,
            max_age=max_age,
            min_market_value=None,
            max_market_value=max_market_value,
            min_quality=min_quality,
            limit=limit
        )

    def get_value_opportunity_players(
        self,
        min_age=18,
        max_age=27,
        max_market_value=5000000,
        min_quality=2,
        limit=50
    ):
        return self.search_scout_players(
            keyword=None,
            position=None,
            nationality=None,
            team=None,
            preferred_foot=None,
            min_age=min_age,
            max_age=max_age,
            min_market_value=None,
            max_market_value=max_market_value,
            min_quality=min_quality,
            limit=limit
        )

    def get_position_shortlist(
        self,
        position,
        max_age=26,
        max_market_value=None,
        min_quality=2,
        limit=50
    ):
        return self.search_scout_players(
            keyword=None,
            position=position,
            nationality=None,
            team=None,
            preferred_foot=None,
            min_age=None,
            max_age=max_age,
            min_market_value=None,
            max_market_value=max_market_value,
            min_quality=min_quality,
            limit=limit
        )