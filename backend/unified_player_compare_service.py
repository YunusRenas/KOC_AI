from decimal import Decimal

from db import get_connection


class UnifiedPlayerCompareService:
    def _to_iso(self, value):
        if value is None:
            return None

        try:
            return value.isoformat()
        except Exception:
            return str(value)

    def _clean_value(self, value):
        if isinstance(value, Decimal):
            return float(value)

        return value

    def _rows_to_dicts(self, cursor, rows):
        columns = [description[0] for description in cursor.description]
        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                value = row[index]

                if column.endswith("_at"):
                    value = self._to_iso(value)
                else:
                    value = self._clean_value(value)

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

    def _to_number(self, value, default=0):
        if value is None:
            return default

        try:
            return float(value)
        except Exception:
            return default

    def _calculate_scout_score(self, player):
        score = 0

        age = self._to_number(player.get("age"), None)
        market_value = self._to_number(player.get("latest_market_value"), None)
        data_quality_level = self._to_number(player.get("data_quality_level"), 1)
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        if age is not None:
            if 16 <= age <= 23:
                score += 25
            elif 24 <= age <= 27:
                score += 12

        if market_value is not None:
            if market_value <= 5_000_000:
                score += 20
            elif market_value <= 15_000_000:
                score += 12
            else:
                score += 5

        if data_quality_level >= 3:
            score += 20
        elif data_quality_level == 2:
            score += 10
        else:
            score += 5

        if player.get("current_team_name"):
            score += 10

        if player.get("source_codes"):
            score += 5

        if total_minutes >= 1800:
            score += 15
        elif total_minutes >= 900:
            score += 10
        elif total_minutes >= 300:
            score += 5

        if goal_contributions >= 20:
            score += 15
        elif goal_contributions >= 10:
            score += 10
        elif goal_contributions >= 5:
            score += 5

        if goal_contributions_per_90 >= 0.70:
            score += 10
        elif goal_contributions_per_90 >= 0.40:
            score += 6
        elif goal_contributions_per_90 >= 0.20:
            score += 3

        return score

    def _player_query(self):
        return """
            WITH player_base AS (
                SELECT
                    p.*,
                    CASE
                        WHEN p.date_of_birth IS NULL THEN NULL
                        WHEN p.date_of_birth::text ~ '^\\d{4}-\\d{2}-\\d{2}$'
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
                CASE
                    WHEN p.safe_birth_date IS NULL THEN NULL
                    ELSE EXTRACT(YEAR FROM AGE(CURRENT_DATE, p.safe_birth_date))::INT
                END AS age,
                birth_country.country_name AS birth_country,
                nationality_country.country_name AS nationality_country,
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
                source_info.source_names

            FROM player_base p

            LEFT JOIN unified_countries birth_country
                ON birth_country.id = p.birth_country_id

            LEFT JOIN unified_countries nationality_country
                ON nationality_country.id = p.nationality_country_id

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
        """

    def search_players_for_compare(self, keyword=None, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            base_query = self._player_query()

            params = []
            where_sql = ""

            if keyword:
                search_value = f"%{keyword}%"
                where_sql = """
                    WHERE
                        LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.firstname, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.lastname, '')) LIKE LOWER(%s)
                """
                params.extend([search_value, search_value, search_value, search_value])

            params.append(limit)

            query = f"""
                {base_query}
                {where_sql}
                ORDER BY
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

            for player in data:
                player["scout_score"] = self._calculate_scout_score(player)

            data.sort(
                key=lambda item: (
                    item.get("scout_score") or 0,
                    item.get("goal_contributions") or 0,
                    item.get("total_minutes") or 0,
                    item.get("latest_market_value") or 0
                ),
                reverse=True
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Karşılaştırma için oyuncu adayları getirildi."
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

    def get_player_compare_profile(self, player_id):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            base_query = self._player_query()

            player = self._fetch_one(
                cursor,
                f"""
                {base_query}
                WHERE p.id = %s
                LIMIT 1;
                """,
                (player_id,)
            )

            if not player:
                return None

            player["scout_score"] = self._calculate_scout_score(player)

            return player

        finally:
            if connection:
                connection.close()

    def _difference(self, player_1, player_2, field):
        return self._to_number(player_1.get(field), 0) - self._to_number(player_2.get(field), 0)

    def _higher_player(self, player_1, player_2, field):
        value_1 = self._to_number(player_1.get(field), 0)
        value_2 = self._to_number(player_2.get(field), 0)

        if value_1 > value_2:
            return player_1["player_name"]

        if value_2 > value_1:
            return player_2["player_name"]

        return "Berabere"

    def _younger_player(self, player_1, player_2):
        age_1 = self._to_number(player_1.get("age"), None)
        age_2 = self._to_number(player_2.get("age"), None)

        if age_1 is None and age_2 is None:
            return "Bilinmiyor"

        if age_1 is None:
            return player_2["player_name"]

        if age_2 is None:
            return player_1["player_name"]

        if age_1 < age_2:
            return player_1["player_name"]

        if age_2 < age_1:
            return player_2["player_name"]

        return "Berabere"

    def _build_comparison_notes(self, player_1, player_2):
        notes = []

        younger = self._younger_player(player_1, player_2)
        higher_score = self._higher_player(player_1, player_2, "scout_score")
        higher_market = self._higher_player(player_1, player_2, "latest_market_value")
        higher_minutes = self._higher_player(player_1, player_2, "total_minutes")
        higher_goal_contribution = self._higher_player(player_1, player_2, "goal_contributions")
        higher_per_90 = self._higher_player(player_1, player_2, "goal_contributions_per_90")

        notes.append(f"Daha genç oyuncu: {younger}")
        notes.append(f"Daha yüksek scout skoru: {higher_score}")
        notes.append(f"Daha yüksek piyasa değeri: {higher_market}")
        notes.append(f"Daha fazla süre alan oyuncu: {higher_minutes}")
        notes.append(f"Daha fazla gol+asist katkısı: {higher_goal_contribution}")
        notes.append(f"90 dakika başına daha yüksek skor katkısı: {higher_per_90}")

        if higher_score != "Berabere":
            notes.append(f"Genel tercih sinyali şu an {higher_score} tarafında görünüyor.")
        else:
            notes.append("Genel scout skoru açısından iki oyuncu birbirine yakın görünüyor.")

        return notes

    def compare_players(self, player_1_id, player_2_id):
        try:
            player_1 = self.get_player_compare_profile(player_1_id)
            player_2 = self.get_player_compare_profile(player_2_id)

            if not player_1 or not player_2:
                return {
                    "ok": False,
                    "player_1": player_1,
                    "player_2": player_2,
                    "comparison": {},
                    "notes": [],
                    "message": "Karşılaştırma için oyunculardan biri bulunamadı."
                }

            comparison = {
                "age_difference": self._difference(player_1, player_2, "age"),
                "market_value_difference": self._difference(player_1, player_2, "latest_market_value"),
                "total_appearances_difference": self._difference(player_1, player_2, "total_appearances"),
                "total_minutes_difference": self._difference(player_1, player_2, "total_minutes"),
                "total_goals_difference": self._difference(player_1, player_2, "total_goals"),
                "total_assists_difference": self._difference(player_1, player_2, "total_assists"),
                "goal_contributions_difference": self._difference(player_1, player_2, "goal_contributions"),
                "goal_contributions_per_90_difference": self._difference(player_1, player_2, "goal_contributions_per_90"),
                "scout_score_difference": self._difference(player_1, player_2, "scout_score")
            }

            notes = self._build_comparison_notes(player_1, player_2)

            return {
                "ok": True,
                "player_1": player_1,
                "player_2": player_2,
                "comparison": comparison,
                "notes": notes,
                "message": "Oyuncu karşılaştırması oluşturuldu."
            }

        except Exception as error:
            return {
                "ok": False,
                "player_1": None,
                "player_2": None,
                "comparison": {},
                "notes": [],
                "message": str(error)
            }