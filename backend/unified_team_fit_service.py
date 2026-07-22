from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_scout_score_service import UnifiedScoutScoreService


class UnifiedTeamFitService:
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

    def _to_text(self, value):
        if value is None:
            return ""

        return str(value).strip()

    def _normalize(self, value):
        return self._to_text(value).lower()

    def _get_position_aliases(self):
        return {
            "forvet": [
                "forvet",
                "attack",
                "attacker",
                "forward",
                "striker",
                "centre-forward",
                "center-forward",
                "st",
                "cf",
                "ss"
            ],
            "striker": [
                "forvet",
                "attack",
                "attacker",
                "forward",
                "striker",
                "centre-forward",
                "center-forward",
                "st",
                "cf",
                "ss"
            ],
            "kanat": [
                "kanat",
                "wing",
                "winger",
                "left-winger",
                "right-winger",
                "left winger",
                "right winger",
                "lw",
                "rw",
                "attack",
                "attacker"
            ],
            "winger": [
                "kanat",
                "wing",
                "winger",
                "left-winger",
                "right-winger",
                "left winger",
                "right winger",
                "lw",
                "rw",
                "attack",
                "attacker"
            ],
            "orta saha": [
                "orta saha",
                "midfield",
                "midfielder",
                "central midfield",
                "defensive midfield",
                "attacking midfield",
                "cm",
                "am",
                "dm",
                "cam",
                "cdm"
            ],
            "midfield": [
                "orta saha",
                "midfield",
                "midfielder",
                "central midfield",
                "defensive midfield",
                "attacking midfield",
                "cm",
                "am",
                "dm",
                "cam",
                "cdm"
            ],
            "10 numara": [
                "10 numara",
                "attacking midfield",
                "am",
                "cam",
                "midfield",
                "midfielder"
            ],
            "ön libero": [
                "ön libero",
                "defensive midfield",
                "dm",
                "cdm",
                "midfield",
                "midfielder"
            ],
            "stoper": [
                "stoper",
                "centre-back",
                "center-back",
                "central defender",
                "cb",
                "defender",
                "defence",
                "defense"
            ],
            "defender": [
                "stoper",
                "centre-back",
                "center-back",
                "central defender",
                "cb",
                "defender",
                "defence",
                "defense",
                "left-back",
                "right-back",
                "lb",
                "rb",
                "back"
            ],
            "bek": [
                "bek",
                "left-back",
                "right-back",
                "left back",
                "right back",
                "lb",
                "rb",
                "back",
                "defender"
            ],
            "kaleci": [
                "kaleci",
                "goalkeeper",
                "keeper",
                "gk"
            ],
            "goalkeeper": [
                "kaleci",
                "goalkeeper",
                "keeper",
                "gk"
            ]
        }

    def _get_position_search_terms(self, position_need):
        if not position_need:
            return []

        normalized_need = self._normalize(position_need)
        terms = set()

        terms.add(normalized_need)

        aliases = self._get_position_aliases()

        for key, values in aliases.items():
            if key in normalized_need:
                for value in values:
                    terms.add(value)

        for key, values in aliases.items():
            if normalized_need in values:
                terms.add(key)
                for value in values:
                    terms.add(value)

        cleaned_terms = []

        for term in terms:
            clean_term = self._normalize(term)

            if clean_term and clean_term not in cleaned_terms:
                cleaned_terms.append(clean_term)

        return cleaned_terms

    def _position_matches_need(self, player, position_need):
        if not position_need:
            return True

        primary_position = self._normalize(player.get("primary_position"))
        detailed_position = self._normalize(player.get("detailed_position"))

        joined_position = f"{primary_position} {detailed_position}"
        search_terms = self._get_position_search_terms(position_need)

        if not search_terms:
            return True

        for term in search_terms:
            if term in joined_position:
                return True

        return False

    def _market_value_fit_score(self, player, max_market_value=None):
        market_value = self._to_number(player.get("latest_market_value"), None)

        if market_value is None:
            return {
                "score": 5,
                "message": "Piyasa değeri bilgisi eksik."
            }

        if max_market_value is not None:
            max_value = self._to_number(max_market_value, None)

            if max_value is not None and market_value > max_value:
                return {
                    "score": 0,
                    "message": "Oyuncu belirlenen maksimum piyasa değerinin üzerinde."
                }

        if market_value <= 1_000_000:
            return {
                "score": 20,
                "message": "Düşük maliyetli fırsat profili."
            }

        if market_value <= 5_000_000:
            return {
                "score": 17,
                "message": "Maliyet/fırsat dengesi güçlü."
            }

        if market_value <= 15_000_000:
            return {
                "score": 12,
                "message": "Orta seviye piyasa değeri."
            }

        if market_value <= 40_000_000:
            return {
                "score": 7,
                "message": "Piyasa değeri yüksek."
            }

        return {
            "score": 3,
            "message": "Piyasa değeri çok yüksek."
        }

    def _age_fit_score(self, player, preferred_age_max=None):
        age = self._to_number(player.get("age"), None)

        if age is None:
            return {
                "score": 4,
                "message": "Yaş bilgisi eksik."
            }

        if preferred_age_max is not None:
            max_age = self._to_number(preferred_age_max, None)

            if max_age is not None and age > max_age:
                return {
                    "score": 2,
                    "message": "Oyuncu tercih edilen yaş sınırının üzerinde."
                }

        if 16 <= age <= 21:
            return {
                "score": 20,
                "message": "Çok genç ve gelişim potansiyeli yüksek."
            }

        if 22 <= age <= 24:
            return {
                "score": 18,
                "message": "Genç ve gelişime açık."
            }

        if 25 <= age <= 28:
            return {
                "score": 14,
                "message": "Olgun performans yaşında."
            }

        if 29 <= age <= 32:
            return {
                "score": 9,
                "message": "Tecrübeli ama gelişim potansiyeli sınırlı."
            }

        return {
            "score": 4,
            "message": "Yaş profili riskli."
        }

    def _performance_fit_score(self, player):
        total_minutes = self._to_number(player.get("total_minutes"), 0)
        goal_contributions = self._to_number(player.get("goal_contributions"), 0)
        goal_contributions_per_90 = self._to_number(player.get("goal_contributions_per_90"), 0)

        score = 0
        messages = []

        if total_minutes >= 1800:
            score += 15
            messages.append("Düzenli süre almış.")
        elif total_minutes >= 900:
            score += 11
            messages.append("Orta-yüksek süre almış.")
        elif total_minutes >= 300:
            score += 7
            messages.append("Sınırlı ama anlamlı süre almış.")
        else:
            score += 2
            messages.append("Dakika verisi düşük.")

        if goal_contributions >= 15:
            score += 10
            messages.append("Gol/asist katkısı güçlü.")
        elif goal_contributions >= 8:
            score += 7
            messages.append("Skor katkısı iyi.")
        elif goal_contributions >= 3:
            score += 4
            messages.append("Skor katkısı sınırlı.")
        else:
            messages.append("Skor katkısı düşük veya veri eksik.")

        if goal_contributions_per_90 >= 0.50:
            score += 5
            messages.append("90 dakika başına katkı iyi.")
        elif goal_contributions_per_90 >= 0.25:
            score += 3
            messages.append("90 dakika başına katkı orta.")

        return {
            "score": min(score, 30),
            "message": " ".join(messages)
        }

    def _source_fit_score(self, player):
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))
        data_quality_level = self._to_number(player.get("data_quality_level"), 1)

        score = 0
        messages = []

        if has_transfermarkt_source:
            score += 8
            messages.append("Transfermarkt kaynağı var.")
        else:
            messages.append("Transfermarkt kaynağı yok.")

        if has_performance_data:
            score += 8
            messages.append("Performans verisi var.")
        else:
            messages.append("Performans verisi yok.")

        if data_quality_level >= 3:
            score += 4
            messages.append("Veri kalitesi iyi.")
        elif data_quality_level == 2:
            score += 2
            messages.append("Veri kalitesi orta.")
        else:
            messages.append("Veri kalitesi düşük.")

        return {
            "score": min(score, 20),
            "message": " ".join(messages)
        }

    def _position_fit_score(self, player, position_need):
        if not position_need:
            return {
                "score": 10,
                "message": "Pozisyon ihtiyacı belirtilmediği için nötr pozisyon puanı verildi."
            }

        if self._position_matches_need(player, position_need):
            return {
                "score": 20,
                "message": "Oyuncu pozisyon ihtiyacıyla eşleşiyor."
            }

        return {
            "score": 3,
            "message": "Oyuncu pozisyon ihtiyacıyla doğrudan eşleşmiyor. Bu yüzden düşük pozisyon uyumu verildi fakat aday havuzundan çıkarılmadı."
        }

    def _build_team_fit_decision(self, final_score, confidence_level, position_match=True):
        if not position_match and final_score >= 70:
            return {
                "decision": "Güçlü ama pozisyon dışı aday",
                "recommendation": "Oyuncu genel olarak güçlü görünüyor fakat istenen pozisyonla doğrudan eşleşmediği için ikinci öncelikli alternatif olarak izlenmeli."
            }

        if final_score >= 80 and confidence_level == "High":
            return {
                "decision": "Takıma güçlü uyum",
                "recommendation": "Kısa listeye üst sıradan eklenebilir."
            }

        if final_score >= 70:
            return {
                "decision": "Takıma uygun aday",
                "recommendation": "Detaylı izleme listesine alınmalı."
            }

        if final_score >= 55:
            return {
                "decision": "Takip edilebilir aday",
                "recommendation": "Ek veri ve maç takibiyle değerlendirilmeli."
            }

        if final_score >= 40:
            return {
                "decision": "Sınırlı uyum",
                "recommendation": "Ana hedef değil; sadece alternatif havuzda tutulabilir."
            }

        return {
            "decision": "Zayıf uyum",
            "recommendation": "Bu ihtiyaç için düşük öncelikli."
        }

    def _confidence_level(self, player):
        has_transfermarkt_source = bool(player.get("has_transfermarkt_source"))
        has_performance_data = bool(player.get("has_performance_data"))
        total_minutes = self._to_number(player.get("total_minutes"), 0)

        if has_transfermarkt_source and has_performance_data and total_minutes >= 900:
            return "High"

        if has_transfermarkt_source or has_performance_data or total_minutes >= 300:
            return "Medium"

        return "Low"

    def _calculate_team_fit_score(
        self,
        player,
        team_name=None,
        position_need=None,
        max_market_value=None,
        preferred_age_max=None
    ):
        position_match = self._position_matches_need(
            player=player,
            position_need=position_need
        )

        position_fit = self._position_fit_score(
            player=player,
            position_need=position_need
        )

        age_fit = self._age_fit_score(
            player=player,
            preferred_age_max=preferred_age_max
        )

        market_value_fit = self._market_value_fit_score(
            player=player,
            max_market_value=max_market_value
        )

        performance_fit = self._performance_fit_score(
            player=player
        )

        source_fit = self._source_fit_score(
            player=player
        )

        raw_score = (
            position_fit["score"]
            + age_fit["score"]
            + market_value_fit["score"]
            + performance_fit["score"]
            + source_fit["score"]
        )

        final_score = max(0, min(100, round(raw_score, 2)))
        confidence_level = self._confidence_level(player)

        decision = self._build_team_fit_decision(
            final_score=final_score,
            confidence_level=confidence_level,
            position_match=position_match
        )

        player_name = player.get("player_name") or "Oyuncu"
        target_team = team_name or "seçilen takım"
        target_position = position_need or "genel ihtiyaç"

        position_match_label = (
            "Pozisyon ihtiyacıyla eşleşiyor"
            if position_match
            else "Pozisyon ihtiyacıyla doğrudan eşleşmiyor"
        )

        summary = (
            f"{player_name} için {target_team} takımına uyum skoru {final_score} olarak hesaplandı. "
            f"Pozisyon ihtiyacı: {target_position}. "
            f"Pozisyon durumu: {position_match_label}. "
            f"Güven seviyesi: {confidence_level}."
        )

        return {
            "team_fit_score": final_score,
            "confidence_level": confidence_level,
            "position_match": position_match,
            "position_match_label": position_match_label,
            "decision": decision,
            "summary": summary,
            "breakdown": [
                {
                    "label": "Pozisyon uyumu",
                    "score": position_fit["score"],
                    "max_score": 20,
                    "message": position_fit["message"]
                },
                {
                    "label": "Yaş uyumu",
                    "score": age_fit["score"],
                    "max_score": 20,
                    "message": age_fit["message"]
                },
                {
                    "label": "Piyasa değeri uyumu",
                    "score": market_value_fit["score"],
                    "max_score": 20,
                    "message": market_value_fit["message"]
                },
                {
                    "label": "Performans uyumu",
                    "score": performance_fit["score"],
                    "max_score": 30,
                    "message": performance_fit["message"]
                },
                {
                    "label": "Veri güvenilirliği",
                    "score": source_fit["score"],
                    "max_score": 20,
                    "message": source_fit["message"]
                }
            ]
        }

    def search_teams(self, keyword=None, limit=20):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            params = []
            where_sql = ""

            if keyword:
                where_sql = """
                    WHERE LOWER(COALESCE(t.team_name, '')) LIKE LOWER(%s)
                """
                params.append(f"%{keyword}%")

            params.append(limit)

            query = f"""
                SELECT
                    t.id,
                    t.team_name,
                    c.country_name,
                    ds.source_code,
                    t.data_quality_level
                FROM unified_teams t
                LEFT JOIN unified_countries c
                    ON c.id = t.country_id
                LEFT JOIN unified_data_sources ds
                    ON ds.id = t.source_id
                {where_sql}
                ORDER BY
                    t.data_quality_level DESC NULLS LAST,
                    t.team_name
                LIMIT %s;
            """

            data = self._fetch_all(
                cursor=cursor,
                query=query,
                params=tuple(params)
            )

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "message": "Takımlar getirildi."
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

    def search_candidate_players(
        self,
        keyword=None,
        position_need=None,
        limit=50
    ):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            params = []
            where_parts = []

            if keyword:
                search_value = f"%{keyword}%"
                where_parts.append(
                    """
                    (
                        LOWER(COALESCE(p.player_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(p.display_name, '')) LIKE LOWER(%s)
                        OR LOWER(COALESCE(current_team.team_name, '')) LIKE LOWER(%s)
                    )
                    """
                )
                params.extend([search_value, search_value, search_value])

            where_sql = ""

            if where_parts:
                where_sql = "WHERE " + " AND ".join(where_parts)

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
                    p.primary_position,
                    p.detailed_position,
                    p.preferred_foot,
                    p.height,
                    p.data_quality_level,

                    nationality_country.country_name AS nationality_country,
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
                    latest_value.market_value ASC NULLS LAST,
                    p.player_name
                LIMIT %s;
            """

            data = self._fetch_all(
                cursor=cursor,
                query=query,
                params=tuple(params)
            )

            position_terms = self._get_position_search_terms(position_need)

            return {
                "ok": True,
                "count": len(data),
                "data": data,
                "position_terms": position_terms,
                "message": "Takım uyumu için geniş aday havuzu getirildi. Pozisyon filtresi SQL tarafında eleme yapmadan skor tarafında değerlendirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "position_terms": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def analyze_team_fit(
        self,
        team_name=None,
        position_need=None,
        keyword=None,
        max_market_value=None,
        preferred_age_max=None,
        limit=30
    ):
        candidate_result = self.search_candidate_players(
            keyword=keyword,
            position_need=position_need,
            limit=max(limit, 200)
        )

        if not candidate_result.get("ok"):
            return candidate_result

        players = candidate_result.get("data", [])
        score_service = UnifiedScoutScoreService()

        analyzed_players = []

        for player in players:
            scout_score = score_service.calculate_score(player)

            fit_result = self._calculate_team_fit_score(
                player=player,
                team_name=team_name,
                position_need=position_need,
                max_market_value=max_market_value,
                preferred_age_max=preferred_age_max
            )

            enriched_player = dict(player)
            enriched_player["scout_score_v2"] = scout_score.get("score")
            enriched_player["scout_grade_v2"] = scout_score.get("grade")
            enriched_player["score_level_v2"] = scout_score.get("score_level")
            enriched_player["confidence_level_v2"] = scout_score.get("confidence_level")
            enriched_player["position_match"] = fit_result.get("position_match")
            enriched_player["position_match_label"] = fit_result.get("position_match_label")
            enriched_player["team_fit_score"] = fit_result.get("team_fit_score")
            enriched_player["team_fit_confidence"] = fit_result.get("confidence_level")
            enriched_player["team_fit_decision"] = fit_result.get("decision")
            enriched_player["team_fit_summary"] = fit_result.get("summary")
            enriched_player["team_fit_breakdown"] = fit_result.get("breakdown")

            analyzed_players.append(enriched_player)

        analyzed_players.sort(
            key=lambda item: (
                1 if item.get("position_match") else 0,
                item.get("team_fit_score") or 0,
                item.get("scout_score_v2") or 0,
                item.get("goal_contributions") or 0,
                item.get("total_minutes") or 0
            ),
            reverse=True
        )

        analyzed_players = analyzed_players[:limit]

        return {
            "ok": True,
            "count": len(analyzed_players),
            "team_name": team_name,
            "position_need": position_need,
            "position_terms": candidate_result.get("position_terms", []),
            "keyword": keyword,
            "max_market_value": max_market_value,
            "preferred_age_max": preferred_age_max,
            "data": analyzed_players,
            "message": "Takım uyumu analizi tamamlandı. Pozisyon eşleşmeyen oyuncular silinmedi, düşük öncelikli olarak skorlandı."
        }