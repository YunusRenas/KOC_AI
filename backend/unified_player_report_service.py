from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_player_compare_service import UnifiedPlayerCompareService


class UnifiedPlayerReportService:
    def _clean_value(self, value):
        if isinstance(value, Decimal):
            return float(value)

        if isinstance(value, (date, datetime)):
            return value.isoformat()

        return value

    def _rows_to_dicts(self, cursor, rows):
        columns = [description[0] for description in cursor.description]
        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                item[column] = self._clean_value(row[index])

            results.append(item)

        return results

    def _fetch_all(self, cursor, query, params=None):
        cursor.execute(query, params or ())
        rows = cursor.fetchall()
        return self._rows_to_dicts(cursor, rows)

    def _to_number(self, value, default=0):
        if value is None:
            return default

        try:
            return float(value)
        except Exception:
            return default

    def _calculate_report_scout_score(self, player):
        score = 0

        age = self._to_number(player.get("age"), None)
        market_value = self._to_number(player.get("latest_market_value"), None)
        data_quality_level = self._to_number(player.get("data_quality_level"), 1)
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))

        if has_transfermarkt_source:
            score += 15

        if has_performance_data:
            score += 20

        if age is not None:
            if 16 <= age <= 23:
                score += 20
            elif 24 <= age <= 27:
                score += 12
            elif 28 <= age <= 32:
                score += 6

        if market_value is not None:
            if market_value <= 5_000_000:
                score += 15
            elif market_value <= 15_000_000:
                score += 10
            else:
                score += 5

        if data_quality_level >= 3:
            score += 12
        elif data_quality_level == 2:
            score += 8
        else:
            score += 4

        if total_minutes >= 1800:
            score += 15
        elif total_minutes >= 900:
            score += 10
        elif total_minutes >= 300:
            score += 6

        if goal_contributions >= 20:
            score += 15
        elif goal_contributions >= 10:
            score += 10
        elif goal_contributions >= 5:
            score += 6

        if goal_contributions_per_90 >= 0.70:
            score += 10
        elif goal_contributions_per_90 >= 0.40:
            score += 6
        elif goal_contributions_per_90 >= 0.20:
            score += 3

        return score

    def search_players_for_report(self, keyword=None, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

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
                        OR LOWER(COALESCE(current_team.team_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(nationality_country.country_name, '')) LIKE LOWER(%s)
                """
                params.extend(
                    [
                        search_value,
                        search_value,
                        search_value,
                        search_value,
                        search_value,
                        search_value
                    ]
                )

            params.append(limit)

            query = f"""
                WITH player_base AS (
                    SELECT
                        p.*,
                        CASE
                            WHEN p.date_of_birth IS NULL THEN NULL
                            WHEN SUBSTRING(p.date_of_birth::text FROM 1 FOR 10) ~ '^\\d{{4}}-\\d{{2}}-\\d{{2}}$'
                                THEN SUBSTRING(p.date_of_birth::text FROM 1 FOR 10)::date
                            ELSE NULL
                        END AS safe_birth_date
                    FROM unified_players p
                )

                SELECT
                    p.id,
                    p.player_name,
                    p.display_name,
                    CASE
                        WHEN p.safe_birth_date IS NULL THEN NULL
                        ELSE EXTRACT(YEAR FROM AGE(CURRENT_DATE, p.safe_birth_date))::INT
                    END AS age,
                    nationality_country.country_name AS nationality_country,
                    p.primary_position,
                    p.detailed_position,
                    p.preferred_foot,
                    p.height,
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
                        WHEN COALESCE(source_info.source_codes, '') ILIKE '%%TRANSFERMARKT%%'
                            THEN TRUE
                        ELSE FALSE
                    END AS has_transfermarkt_source,

                    CASE
                        WHEN COALESCE(performance.total_minutes, 0) > 0
                            OR COALESCE(performance.total_appearances, 0) > 0
                            THEN TRUE
                        ELSE FALSE
                    END AS has_performance_data

                FROM player_base p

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

                {where_sql}

                ORDER BY
                    CASE
                        WHEN COALESCE(performance.total_minutes, 0) > 0
                            OR COALESCE(performance.total_appearances, 0) > 0
                            THEN 1
                        ELSE 0
                    END DESC,
                    CASE
                        WHEN COALESCE(source_info.source_codes, '') ILIKE '%%TRANSFERMARKT%%'
                            THEN 1
                        ELSE 0
                    END DESC,
                    performance.goal_contributions DESC NULLS LAST,
                    performance.total_minutes DESC NULLS LAST,
                    latest_value.market_value DESC NULLS LAST,
                    p.data_quality_level DESC,
                    p.player_name
                LIMIT %s;
            """

            data = self._fetch_all(
                cursor=cursor,
                query=query,
                params=tuple(params)
            )

            for player in data:
                player["scout_score"] = self._calculate_report_scout_score(player)

            data.sort(
                key=lambda item: (
                    1 if item.get("has_performance_data") else 0,
                    1 if item.get("has_transfermarkt_source") else 0,
                    item.get("scout_score") or 0,
                    item.get("goal_contributions") or 0,
                    item.get("total_minutes") or 0
                ),
                reverse=True
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Rapor için oyuncular getirildi. Performans ve Transfermarkt verisi olanlar öne çıkarıldı."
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

    def _get_player_season_stats(self, cursor, player_id):
        return self._fetch_all(
            cursor,
            """
            SELECT
                s.id,
                s.player_id,
                s.team_id,
                t.team_name,
                s.competition_id,
                c.competition_name,
                NULL::TEXT AS competition_country,
                s.season,
                s.appearances,
                s.starts,
                s.minutes_played,
                s.goals,
                s.assists,
                s.yellow_cards,
                s.red_cards,
                (
                    COALESCE(s.goals, 0)
                    + COALESCE(s.assists, 0)
                ) AS goal_contributions,
                CASE
                    WHEN COALESCE(s.minutes_played, 0) > 0
                        THEN ROUND((COALESCE(s.goals, 0)::NUMERIC * 90) / COALESCE(s.minutes_played, 0), 2)
                    ELSE NULL
                END AS goals_per_90,
                CASE
                    WHEN COALESCE(s.minutes_played, 0) > 0
                        THEN ROUND((COALESCE(s.assists, 0)::NUMERIC * 90) / COALESCE(s.minutes_played, 0), 2)
                    ELSE NULL
                END AS assists_per_90,
                CASE
                    WHEN COALESCE(s.minutes_played, 0) > 0
                        THEN ROUND(((COALESCE(s.goals, 0) + COALESCE(s.assists, 0))::NUMERIC * 90) / COALESCE(s.minutes_played, 0), 2)
                    ELSE NULL
                END AS goal_contributions_per_90
            FROM unified_player_season_stats s
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            WHERE s.player_id = %s
            ORDER BY
                s.season DESC NULLS LAST,
                s.minutes_played DESC NULLS LAST,
                s.goals DESC NULLS LAST
            LIMIT 50;
            """,
            (player_id,)
        )

    def _get_player_market_values(self, cursor, player_id):
        return self._fetch_all(
            cursor,
            """
            SELECT
                id,
                player_id,
                market_value,
                currency,
                market_value_date,
                raw_data
            FROM unified_player_market_values
            WHERE player_id = %s
            ORDER BY
                market_value_date DESC NULLS LAST,
                id DESC
            LIMIT 30;
            """,
            (player_id,)
        )

    def _get_player_transfers(self, cursor, player_id):
        return self._fetch_all(
            cursor,
            """
            SELECT
                tr.id,
                tr.player_id,
                tr.transfer_date,
                NULL::TEXT AS transfer_season,
                from_team.team_name AS from_team_name,
                to_team.team_name AS to_team_name,
                tr.transfer_fee,
                tr.currency,
                tr.transfer_type,
                tr.raw_data
            FROM unified_player_transfers tr
            LEFT JOIN unified_teams from_team
                ON from_team.id = tr.from_team_id
            LEFT JOIN unified_teams to_team
                ON to_team.id = tr.to_team_id
            WHERE tr.player_id = %s
            ORDER BY
                tr.transfer_date DESC NULLS LAST,
                tr.id DESC
            LIMIT 30;
            """,
            (player_id,)
        )

    def _get_player_sources(self, cursor, player_id):
        return self._fetch_all(
            cursor,
            """
            SELECT
                ds.source_code,
                ds.source_name,
                m.entity_type,
                m.external_id,
                m.created_at
            FROM unified_external_mappings m
            JOIN unified_data_sources ds
                ON ds.id = m.source_id
            WHERE m.entity_type = 'player'
            AND m.unified_entity_id = %s
            ORDER BY ds.source_code;
            """,
            (player_id,)
        )

    def _build_performance_summary(self, season_stats):
        total_appearances = 0
        total_starts = 0
        total_minutes = 0
        total_goals = 0
        total_assists = 0
        total_yellow_cards = 0
        total_red_cards = 0

        for item in season_stats:
            total_appearances += self._to_number(item.get("appearances"), 0)
            total_starts += self._to_number(item.get("starts"), 0)
            total_minutes += self._to_number(item.get("minutes_played"), 0)
            total_goals += self._to_number(item.get("goals"), 0)
            total_assists += self._to_number(item.get("assists"), 0)
            total_yellow_cards += self._to_number(item.get("yellow_cards"), 0)
            total_red_cards += self._to_number(item.get("red_cards"), 0)

        goal_contributions = total_goals + total_assists

        if total_minutes > 0:
            goals_per_90 = round((total_goals * 90) / total_minutes, 2)
            assists_per_90 = round((total_assists * 90) / total_minutes, 2)
            goal_contributions_per_90 = round((goal_contributions * 90) / total_minutes, 2)
        else:
            goals_per_90 = None
            assists_per_90 = None
            goal_contributions_per_90 = None

        return {
            "total_appearances": int(total_appearances),
            "total_starts": int(total_starts),
            "total_minutes": int(total_minutes),
            "total_goals": int(total_goals),
            "total_assists": int(total_assists),
            "total_yellow_cards": int(total_yellow_cards),
            "total_red_cards": int(total_red_cards),
            "goal_contributions": int(goal_contributions),
            "goals_per_90": goals_per_90,
            "assists_per_90": assists_per_90,
            "goal_contributions_per_90": goal_contributions_per_90,
            "season_count": len(season_stats)
        }

    def _build_strengths(self, profile, performance_summary, market_values, transfers):
        strengths = []

        scout_score = self._to_number(profile.get("scout_score"), 0)
        age = self._to_number(profile.get("age"), None)
        total_minutes = self._to_number(performance_summary.get("total_minutes"), 0)
        goal_contributions = self._to_number(performance_summary.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(performance_summary.get("goal_contributions_per_90"), 0)
        market_value = self._to_number(profile.get("latest_market_value"), None)

        if scout_score >= 70:
            strengths.append("Genel scout skoru güçlü görünüyor.")

        if age is not None and age <= 23:
            strengths.append("Yaş profili gelişim potansiyeli açısından avantajlı.")

        if total_minutes >= 1800:
            strengths.append("Oyun süresi yüksek; düzenli forma giyme sinyali veriyor.")
        elif total_minutes >= 900:
            strengths.append("Orta seviyede süre almış; takip edilmeye değer.")

        if goal_contributions >= 20:
            strengths.append("Gol + asist katkısı yüksek.")
        elif goal_contributions >= 10:
            strengths.append("Skor katkısı iyi seviyede.")

        if goal_contributions_per_90 >= 0.70:
            strengths.append("90 dakika başına skor katkısı çok güçlü.")
        elif goal_contributions_per_90 >= 0.40:
            strengths.append("90 dakika başına skor katkısı olumlu.")

        if market_value is not None and market_value <= 5_000_000:
            strengths.append("Piyasa değeri fırsat oyuncusu seviyesinde olabilir.")

        if profile.get("current_team_name"):
            strengths.append("Güncel takım bilgisi mevcut.")

        if market_values:
            strengths.append("Piyasa değeri geçmişi takip edilebilir durumda.")

        if transfers:
            strengths.append("Transfer geçmişi mevcut; kariyer hareketliliği analiz edilebilir.")

        if not strengths:
            strengths.append("Belirgin güçlü sinyal için daha fazla veri gerekiyor.")

        return strengths

    def _build_risks(self, profile, performance_summary, market_values, sources):
        risks = []

        age = self._to_number(profile.get("age"), None)
        data_quality_level = self._to_number(profile.get("data_quality_level"), 1)
        total_minutes = self._to_number(performance_summary.get("total_minutes"), 0)
        goal_contributions = self._to_number(performance_summary.get("goal_contributions"), 0)

        if age is None:
            risks.append("Doğum tarihi / yaş bilgisi eksik; yaş bazlı analiz sınırlı.")

        if data_quality_level <= 1:
            risks.append("Veri kalite seviyesi düşük; karar verirken dikkatli olunmalı.")

        if total_minutes == 0:
            risks.append("Performans dakikası bulunamadı; maç içi değerlendirme zayıf.")
        elif total_minutes < 300:
            risks.append("Oyun süresi düşük; istatistikler küçük örneklem olabilir.")

        if goal_contributions == 0:
            risks.append("Gol/asist katkısı görünmüyor veya veri eksik.")

        if not market_values:
            risks.append("Piyasa değeri geçmişi bulunamadı.")

        if len(sources) <= 1:
            risks.append("Oyuncu sınırlı kaynakla doğrulanmış; farklı veri kaynaklarıyla zenginleştirilmeli.")

        if not risks:
            risks.append("Belirgin büyük risk sinyali yok; yine de canlı veri ve güncel performansla doğrulanmalı.")

        return risks

    def _build_decision(self, profile, performance_summary, risks):
        scout_score = self._to_number(profile.get("scout_score"), 0)
        total_minutes = self._to_number(performance_summary.get("total_minutes"), 0)
        goal_contributions_per_90 = self._to_number(performance_summary.get("goal_contributions_per_90"), 0)
        risk_count = len(risks)

        if scout_score >= 75 and total_minutes >= 900 and risk_count <= 2:
            decision = "Güçlü aday"
            recommendation = "Scout listesine üst sıradan eklenebilir."
        elif scout_score >= 60 and total_minutes >= 300:
            decision = "Takip edilebilir"
            recommendation = "Daha fazla maç, güncel form ve canlı veri ile izlenmeli."
        elif goal_contributions_per_90 >= 0.70:
            decision = "Performans sinyali var"
            recommendation = "Dakika ve lig seviyesi kontrol edilerek detaylı izleme yapılmalı."
        else:
            decision = "Veri yetersiz / düşük öncelik"
            recommendation = "Şu an güçlü karar için veri yetersiz. Ek kaynak veya daha geniş import gerekebilir."

        return {
            "decision": decision,
            "recommendation": recommendation
        }

    def get_player_report(self, player_id):
        connection = None

        try:
            compare_service = UnifiedPlayerCompareService()
            profile = compare_service.get_player_compare_profile(player_id)

            if not profile:
                return {
                    "ok": False,
                    "player_id": player_id,
                    "profile": None,
                    "performance_summary": {},
                    "season_stats": [],
                    "market_values": [],
                    "transfers": [],
                    "sources": [],
                    "strengths": [],
                    "risks": [],
                    "decision": {},
                    "message": "Oyuncu bulunamadı."
                }

            connection = get_connection()
            cursor = connection.cursor()

            season_stats = self._get_player_season_stats(
                cursor=cursor,
                player_id=player_id
            )

            market_values = self._get_player_market_values(
                cursor=cursor,
                player_id=player_id
            )

            transfers = self._get_player_transfers(
                cursor=cursor,
                player_id=player_id
            )

            sources = self._get_player_sources(
                cursor=cursor,
                player_id=player_id
            )

            performance_summary = self._build_performance_summary(
                season_stats=season_stats
            )

            strengths = self._build_strengths(
                profile=profile,
                performance_summary=performance_summary,
                market_values=market_values,
                transfers=transfers
            )

            risks = self._build_risks(
                profile=profile,
                performance_summary=performance_summary,
                market_values=market_values,
                sources=sources
            )

            decision = self._build_decision(
                profile=profile,
                performance_summary=performance_summary,
                risks=risks
            )

            return {
                "ok": True,
                "player_id": player_id,
                "profile": profile,
                "performance_summary": performance_summary,
                "season_stats": season_stats,
                "market_values": market_values,
                "transfers": transfers,
                "sources": sources,
                "strengths": strengths,
                "risks": risks,
                "decision": decision,
                "message": "Oyuncu scout raporu oluşturuldu."
            }

        except Exception as error:
            return {
                "ok": False,
                "player_id": player_id,
                "profile": None,
                "performance_summary": {},
                "season_stats": [],
                "market_values": [],
                "transfers": [],
                "sources": [],
                "strengths": [],
                "risks": [],
                "decision": {},
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()