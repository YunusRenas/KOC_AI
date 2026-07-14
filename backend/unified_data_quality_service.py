import json
import re
from datetime import date, datetime

from db import get_connection


class UnifiedDataQualityService:
    def _to_str(self, value):
        if value is None:
            return None

        if isinstance(value, (date, datetime)):
            return value.isoformat()[:10]

        text = str(value).strip()

        if text == "":
            return None

        if text.lower() in ["nan", "none", "null"]:
            return None

        return text

    def _safe_json_to_dict(self, value):
        if value is None:
            return {}

        if isinstance(value, dict):
            return value

        if isinstance(value, str):
            try:
                parsed = json.loads(value)

                if isinstance(parsed, dict):
                    return parsed

                return {}
            except Exception:
                return {}

        return {}

    def _normalize_date(self, value):
        text = self._to_str(value)

        if text is None:
            return None

        text = text.strip()

        # 1998-05-12 veya 1998-05-12 00:00:00
        match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)

        if match:
            year = int(match.group(1))
            month = int(match.group(2))
            day = int(match.group(3))

            if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        # 1998/05/12
        match = re.search(r"(\d{4})/(\d{2})/(\d{2})", text)

        if match:
            year = int(match.group(1))
            month = int(match.group(2))
            day = int(match.group(3))

            if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        # 12.05.1998
        match = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", text)

        if match:
            day = int(match.group(1))
            month = int(match.group(2))
            year = int(match.group(3))

            if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        # 12/05/1998
        match = re.search(r"(\d{2})/(\d{2})/(\d{4})", text)

        if match:
            day = int(match.group(1))
            month = int(match.group(2))
            year = int(match.group(3))

            if 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        return None

    def _extract_birth_date_from_raw_data(self, raw_data):
        data = self._safe_json_to_dict(raw_data)

        possible_keys = [
            "date_of_birth",
            "birth_date",
            "birthDate",
            "dob",
            "dateOfBirth"
        ]

        for key in possible_keys:
            if key in data:
                normalized = self._normalize_date(data.get(key))

                if normalized:
                    return normalized

        return None

    def get_player_birth_date_quality_report(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM unified_players;
                """
            )
            total_players = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM unified_players
                WHERE date_of_birth IS NULL
                OR TRIM(date_of_birth::text) = '';
                """
            )
            missing_birth_date = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM unified_players
                WHERE SUBSTRING(date_of_birth::text FROM 1 FOR 10) ~ '^\\d{4}-\\d{2}-\\d{2}$';
                """
            )
            valid_birth_date = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM unified_players
                WHERE date_of_birth IS NOT NULL
                AND TRIM(date_of_birth::text) <> ''
                AND NOT (SUBSTRING(date_of_birth::text FROM 1 FOR 10) ~ '^\\d{4}-\\d{2}-\\d{2}$');
                """
            )
            invalid_birth_date = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT
                    p.id,
                    p.player_name,
                    p.date_of_birth
                FROM unified_players p
                WHERE p.date_of_birth IS NULL
                OR TRIM(p.date_of_birth::text) = ''
                OR NOT (SUBSTRING(p.date_of_birth::text FROM 1 FOR 10) ~ '^\\d{4}-\\d{2}-\\d{2}$')
                ORDER BY p.id
                LIMIT 20;
                """
            )
            sample_problem_rows = cursor.fetchall()

            samples = []

            for row in sample_problem_rows:
                samples.append(
                    {
                        "player_id": row[0],
                        "player_name": row[1],
                        "date_of_birth": str(row[2]) if row[2] is not None else None
                    }
                )

            return {
                "ok": True,
                "total_players": total_players,
                "missing_birth_date": missing_birth_date,
                "valid_birth_date": valid_birth_date,
                "invalid_birth_date": invalid_birth_date,
                "sample_problem_rows": samples,
                "message": "Oyuncu doğum tarihi kalite raporu oluşturuldu."
            }

        except Exception as error:
            return {
                "ok": False,
                "total_players": 0,
                "missing_birth_date": 0,
                "valid_birth_date": 0,
                "invalid_birth_date": 0,
                "sample_problem_rows": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def repair_player_birth_dates_from_mappings(self, source_code="TRANSFERMARKT_KAGGLE", limit=None):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            limit_sql = ""

            if limit is not None:
                limit_sql = "LIMIT %s"

            params = [source_code]

            if limit is not None:
                params.append(limit)

            cursor.execute(
                f"""
                SELECT
                    p.id,
                    p.player_name,
                    p.date_of_birth,
                    m.raw_data
                FROM unified_players p
                JOIN unified_external_mappings m
                    ON m.unified_entity_id = p.id
                    AND m.entity_type = 'player'
                JOIN unified_data_sources ds
                    ON ds.id = m.source_id
                WHERE ds.source_code = %s
                ORDER BY p.id
                {limit_sql};
                """,
                tuple(params)
            )

            rows = cursor.fetchall()

            checked = 0
            updated = 0
            skipped = 0
            sample_updates = []

            for row in rows:
                player_id = row[0]
                player_name = row[1]
                current_birth_date = row[2]
                raw_data = row[3]

                checked += 1

                normalized_current = self._normalize_date(current_birth_date)
                normalized_from_raw = self._extract_birth_date_from_raw_data(raw_data)

                final_birth_date = normalized_current or normalized_from_raw

                if not final_birth_date:
                    skipped += 1
                    continue

                current_text = self._to_str(current_birth_date)

                if current_text == final_birth_date:
                    skipped += 1
                    continue

                cursor.execute(
                    """
                    UPDATE unified_players
                    SET
                        date_of_birth = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        final_birth_date,
                        player_id
                    )
                )

                updated += 1

                if len(sample_updates) < 20:
                    sample_updates.append(
                        {
                            "player_id": player_id,
                            "player_name": player_name,
                            "old_date_of_birth": current_text,
                            "new_date_of_birth": final_birth_date
                        }
                    )

            connection.commit()

            return {
                "ok": True,
                "source_code": source_code,
                "limit": limit,
                "checked": checked,
                "updated": updated,
                "skipped": skipped,
                "sample_updates": sample_updates,
                "message": "Oyuncu doğum tarihi düzeltme işlemi tamamlandı."
            }

        except Exception as error:
            if connection:
                connection.rollback()

            return {
                "ok": False,
                "source_code": source_code,
                "limit": limit,
                "checked": 0,
                "updated": 0,
                "skipped": 0,
                "sample_updates": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_age_coverage_report(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                WITH player_age AS (
                    SELECT
                        id,
                        player_name,
                        CASE
                            WHEN SUBSTRING(date_of_birth::text FROM 1 FOR 10) ~ '^\\d{4}-\\d{2}-\\d{2}$'
                                THEN EXTRACT(YEAR FROM AGE(CURRENT_DATE, SUBSTRING(date_of_birth::text FROM 1 FOR 10)::date))::INT
                            ELSE NULL
                        END AS age
                    FROM unified_players
                )
                SELECT
                    COUNT(*) AS total_players,
                    COUNT(age) AS players_with_age,
                    COUNT(*) - COUNT(age) AS players_without_age,
                    MIN(age) AS min_age,
                    MAX(age) AS max_age
                FROM player_age;
                """
            )

            row = cursor.fetchone()

            cursor.execute(
                """
                WITH player_age AS (
                    SELECT
                        CASE
                            WHEN SUBSTRING(date_of_birth::text FROM 1 FOR 10) ~ '^\\d{4}-\\d{2}-\\d{2}$'
                                THEN EXTRACT(YEAR FROM AGE(CURRENT_DATE, SUBSTRING(date_of_birth::text FROM 1 FOR 10)::date))::INT
                            ELSE NULL
                        END AS age
                    FROM unified_players
                )
                SELECT
                    CASE
                        WHEN age IS NULL THEN 'Unknown'
                        WHEN age < 18 THEN '<18'
                        WHEN age BETWEEN 18 AND 23 THEN '18-23'
                        WHEN age BETWEEN 24 AND 29 THEN '24-29'
                        WHEN age BETWEEN 30 AND 35 THEN '30-35'
                        ELSE '36+'
                    END AS age_group,
                    COUNT(*) AS player_count
                FROM player_age
                GROUP BY age_group
                ORDER BY age_group;
                """
            )

            age_distribution_rows = cursor.fetchall()

            age_distribution = []

            for age_row in age_distribution_rows:
                age_distribution.append(
                    {
                        "age_group": age_row[0],
                        "player_count": age_row[1]
                    }
                )

            return {
                "ok": True,
                "total_players": row[0],
                "players_with_age": row[1],
                "players_without_age": row[2],
                "min_age": row[3],
                "max_age": row[4],
                "age_distribution": age_distribution,
                "message": "Yaş kapsam raporu oluşturuldu."
            }

        except Exception as error:
            return {
                "ok": False,
                "total_players": 0,
                "players_with_age": 0,
                "players_without_age": 0,
                "min_age": None,
                "max_age": None,
                "age_distribution": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()