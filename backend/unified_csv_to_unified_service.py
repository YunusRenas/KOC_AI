import json
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_schema_setup import setup_unified_football_schema
from unified_csv_import_schema_setup import setup_unified_csv_import_schema


class UnifiedCsvToUnifiedService:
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

        return final_value

    def _to_number(self, value):
        if value is None:
            return None

        try:
            clean_value = str(value).strip()
            clean_value = clean_value.replace("€", "")
            clean_value = clean_value.replace(",", "")
            clean_value = clean_value.replace(" ", "")

            if clean_value == "":
                return None

            return float(clean_value)
        except Exception:
            return None

    def _pick(self, row, possible_keys, default=None):
        for key in possible_keys:
            if key in row and row[key] is not None:
                value = self._to_str(row[key])

                if value is not None:
                    return value

        return default

    def _get_source_by_code(self, cursor, source_code):
        cursor.execute(
            """
            SELECT
                id,
                source_code,
                source_name
            FROM unified_data_sources
            WHERE source_code = %s
            LIMIT 1;
            """,
            (source_code,)
        )

        row = cursor.fetchone()

        if not row:
            return None

        return {
            "id": row[0],
            "source_code": row[1],
            "source_name": row[2]
        }

    def _start_import_log(self, cursor, source_id, import_type, file_name):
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
                import_type,
                "STARTED",
                file_name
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

    def _get_latest_raw_file(self, cursor, source_id):
        cursor.execute(
            """
            SELECT
                id,
                file_name,
                total_rows
            FROM unified_raw_import_files
            WHERE source_id = %s
            ORDER BY updated_at DESC
            LIMIT 1;
            """,
            (source_id,)
        )

        row = cursor.fetchone()

        if not row:
            return None

        return {
            "id": row[0],
            "file_name": row[1],
            "total_rows": row[2]
        }

    def _get_raw_rows(self, cursor, import_file_id, max_rows=None):
        if max_rows is None:
            cursor.execute(
                """
                SELECT
                    row_number,
                    raw_data
                FROM unified_raw_import_rows
                WHERE import_file_id = %s
                ORDER BY row_number;
                """,
                (import_file_id,)
            )
        else:
            cursor.execute(
                """
                SELECT
                    row_number,
                    raw_data
                FROM unified_raw_import_rows
                WHERE import_file_id = %s
                ORDER BY row_number
                LIMIT %s;
                """,
                (
                    import_file_id,
                    max_rows
                )
            )

        rows = cursor.fetchall()

        results = []

        for row in rows:
            row_number = row[0]
            raw_data = row[1]

            if isinstance(raw_data, str):
                try:
                    raw_data = json.loads(raw_data)
                except Exception:
                    raw_data = {"value": raw_data}

            results.append({
                "row_number": row_number,
                "raw_data": raw_data
            })

        return results

    def _get_or_create_country(self, cursor, country_name, country_code=None):
        country_name = self._to_str(country_name)

        if not country_name:
            country_name = "Unknown Country"

        cursor.execute(
            """
            INSERT INTO unified_countries (
                country_name,
                country_code,
                region_name,
                updated_at
            )
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (country_name)
            DO UPDATE SET
                country_code = COALESCE(EXCLUDED.country_code, unified_countries.country_code),
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                country_name,
                country_code,
                None
            )
        )

        return cursor.fetchone()[0]

    def _get_or_create_competition(self, cursor, competition_name, country_id):
        competition_name = self._to_str(competition_name)

        if not competition_name:
            competition_name = "Unknown Competition"

        cursor.execute(
            """
            SELECT id
            FROM unified_competitions
            WHERE competition_name = %s
            AND country_id IS NOT DISTINCT FROM %s
            LIMIT 1;
            """,
            (
                competition_name,
                country_id
            )
        )

        existing = cursor.fetchone()

        if existing:
            return existing[0], False

        cursor.execute(
            """
            INSERT INTO unified_competitions (
                competition_name,
                country_id,
                competition_type,
                tier_level,
                gender,
                season_format,
                is_active,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, TRUE, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                competition_name,
                country_id,
                "league",
                None,
                "male",
                None
            )
        )

        return cursor.fetchone()[0], True

    def _get_or_create_team(self, cursor, team_name, country_id):
        team_name = self._to_str(team_name)

        if not team_name:
            team_name = "Unknown Team"

        cursor.execute(
            """
            SELECT id
            FROM unified_teams
            WHERE team_name = %s
            AND country_id IS NOT DISTINCT FROM %s
            LIMIT 1;
            """,
            (
                team_name,
                country_id
            )
        )

        existing = cursor.fetchone()

        if existing:
            return existing[0], False

        cursor.execute(
            """
            INSERT INTO unified_teams (
                team_name,
                short_name,
                country_id,
                founded_year,
                team_type,
                logo_url,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                team_name,
                None,
                country_id,
                None,
                "club",
                None
            )
        )

        return cursor.fetchone()[0], True

    def _get_or_create_player(
        self,
        cursor,
        player_name,
        date_of_birth,
        nationality_country_id,
        position,
        height,
        raw_data
    ):
        player_name = self._to_str(player_name)

        if not player_name:
            player_name = "Unknown Player"

        date_of_birth = self._to_str(date_of_birth)
        position = self._to_str(position)
        height = self._to_str(height)

        data_quality_level = 1

        if date_of_birth:
            data_quality_level = max(data_quality_level, 2)

        if position:
            data_quality_level = max(data_quality_level, 2)

        if height:
            data_quality_level = max(data_quality_level, 2)

        cursor.execute(
            """
            SELECT id
            FROM unified_players
            WHERE player_name = %s
            AND COALESCE(date_of_birth, '') = COALESCE(%s, '')
            LIMIT 1;
            """,
            (
                player_name,
                date_of_birth
            )
        )

        existing = cursor.fetchone()

        if existing:
            player_id = existing[0]

            cursor.execute(
                """
                UPDATE unified_players
                SET
                    nationality_country_id = COALESCE(%s, nationality_country_id),
                    primary_position = COALESCE(%s, primary_position),
                    height = COALESCE(%s, height),
                    data_quality_level = GREATEST(data_quality_level, %s),
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    nationality_country_id,
                    position,
                    height,
                    data_quality_level,
                    player_id
                )
            )

            return player_id, False

        cursor.execute(
            """
            INSERT INTO unified_players (
                player_name,
                display_name,
                firstname,
                lastname,
                date_of_birth,
                birth_country_id,
                nationality_country_id,
                gender,
                height,
                weight,
                preferred_foot,
                primary_position,
                detailed_position,
                image_url,
                data_quality_level,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                player_name,
                player_name,
                None,
                None,
                date_of_birth,
                None,
                nationality_country_id,
                "male",
                height,
                None,
                None,
                position,
                position,
                None,
                data_quality_level
            )
        )

        return cursor.fetchone()[0], True

    def _upsert_external_mapping(
        self,
        cursor,
        source_id,
        entity_type,
        unified_entity_id,
        external_id,
        external_name,
        raw_data
    ):
        if external_id is None:
            external_id = f"{entity_type}_{unified_entity_id}"

        cursor.execute(
            """
            INSERT INTO unified_external_mappings (
                source_id,
                entity_type,
                unified_entity_id,
                external_id,
                external_name,
                raw_data,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP)
            ON CONFLICT (source_id, entity_type, external_id)
            DO UPDATE SET
                unified_entity_id = EXCLUDED.unified_entity_id,
                external_name = EXCLUDED.external_name,
                raw_data = EXCLUDED.raw_data,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (
                source_id,
                entity_type,
                unified_entity_id,
                str(external_id),
                external_name,
                self._safe_json(raw_data)
            )
        )

    def _upsert_player_team_history(
        self,
        cursor,
        player_id,
        team_id,
        competition_id,
        source_id,
        raw_data
    ):
        cursor.execute(
            """
            SELECT id
            FROM unified_player_team_history
            WHERE player_id = %s
            AND team_id = %s
            AND source_id = %s
            LIMIT 1;
            """,
            (
                player_id,
                team_id,
                source_id
            )
        )

        existing = cursor.fetchone()

        if existing:
            history_id = existing[0]

            cursor.execute(
                """
                UPDATE unified_player_team_history
                SET
                    competition_id = COALESCE(%s, competition_id),
                    is_current = TRUE,
                    raw_data = %s::jsonb,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    competition_id,
                    self._safe_json(raw_data),
                    history_id
                )
            )

            return False, True

        cursor.execute(
            """
            INSERT INTO unified_player_team_history (
                player_id,
                team_id,
                competition_id,
                season,
                start_date,
                end_date,
                jersey_number,
                is_current,
                source_id,
                raw_data,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE, %s, %s::jsonb, CURRENT_TIMESTAMP);
            """,
            (
                player_id,
                team_id,
                competition_id,
                None,
                None,
                None,
                None,
                source_id,
                self._safe_json(raw_data)
            )
        )

        return True, False

    def _upsert_market_value(
        self,
        cursor,
        player_id,
        source_id,
        market_value,
        raw_data
    ):
        market_value = self._to_number(market_value)

        if market_value is None:
            return False, False

        market_value_date = "CSV_IMPORT"

        cursor.execute(
            """
            SELECT id
            FROM unified_player_market_values
            WHERE player_id = %s
            AND source_id = %s
            AND market_value_date = %s
            LIMIT 1;
            """,
            (
                player_id,
                source_id,
                market_value_date
            )
        )

        existing = cursor.fetchone()

        if existing:
            market_value_id = existing[0]

            cursor.execute(
                """
                UPDATE unified_player_market_values
                SET
                    market_value = %s,
                    currency = %s,
                    raw_data = %s::jsonb,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    market_value,
                    "EUR",
                    self._safe_json(raw_data),
                    market_value_id
                )
            )

            return False, True

        cursor.execute(
            """
            INSERT INTO unified_player_market_values (
                player_id,
                market_value,
                currency,
                market_value_date,
                source_id,
                raw_data,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP);
            """,
            (
                player_id,
                market_value,
                "EUR",
                market_value_date,
                source_id,
                self._safe_json(raw_data)
            )
        )

        return True, False

    def transform_raw_csv_to_unified(
        self,
        source_code,
        max_rows=None
    ):
        setup_unified_football_schema()
        setup_unified_csv_import_schema()

        connection = None
        log_id = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            source = self._get_source_by_code(
                cursor=cursor,
                source_code=source_code
            )

            if not source:
                return {
                    "ok": False,
                    "message": f"Kaynak bulunamadı: {source_code}",
                    "records_found": 0,
                    "records_inserted": 0,
                    "records_updated": 0
                }

            source_id = source["id"]

            raw_file = self._get_latest_raw_file(
                cursor=cursor,
                source_id=source_id
            )

            if not raw_file:
                return {
                    "ok": False,
                    "message": f"Raw import dosyası bulunamadı: {source_code}",
                    "records_found": 0,
                    "records_inserted": 0,
                    "records_updated": 0
                }

            log_id = self._start_import_log(
                cursor=cursor,
                source_id=source_id,
                import_type="RAW_CSV_TO_UNIFIED",
                file_name=raw_file["file_name"]
            )

            raw_rows = self._get_raw_rows(
                cursor=cursor,
                import_file_id=raw_file["id"],
                max_rows=max_rows
            )

            records_found = len(raw_rows)
            inserted = 0
            updated = 0
            skipped = 0

            print("Raw CSV → unified dönüşümü başladı...")
            print("Kaynak:", source_code)
            print("Dosya:", raw_file["file_name"])
            print("Satır:", records_found)

            for raw_row in raw_rows:
                row_number = raw_row["row_number"]
                row = raw_row["raw_data"]

                player_name = self._pick(
                    row,
                    ["player_name", "Player", "player", "name", "Name"]
                )

                team_name = self._pick(
                    row,
                    ["team_name", "Team", "team", "club", "Club", "squad"]
                )

                competition_name = self._pick(
                    row,
                    ["competition_name", "Competition", "league", "League", "competition"]
                )

                country_name = self._pick(
                    row,
                    ["country_name", "Country", "country"]
                )

                nationality = self._pick(
                    row,
                    ["nationality", "Nationality", "nation", "Nation"]
                )

                position = self._pick(
                    row,
                    ["position", "Position", "pos", "Pos"]
                )

                date_of_birth_value = self._pick(
                    row,
                    ["date_of_birth", "birth_date", "Date of Birth", "dob"]
                )

                height = self._pick(
                    row,
                    ["height", "Height"]
                )

                market_value = self._pick(
                    row,
                    ["market_value_eur", "market_value", "value", "Market Value"]
                )

                if not player_name:
                    skipped += 1
                    continue

                country_id = self._get_or_create_country(
                    cursor=cursor,
                    country_name=country_name
                )

                nationality_country_id = self._get_or_create_country(
                    cursor=cursor,
                    country_name=nationality
                )

                competition_id, competition_inserted = self._get_or_create_competition(
                    cursor=cursor,
                    competition_name=competition_name,
                    country_id=country_id
                )

                if competition_inserted:
                    inserted += 1
                else:
                    updated += 1

                team_id, team_inserted = self._get_or_create_team(
                    cursor=cursor,
                    team_name=team_name,
                    country_id=country_id
                )

                if team_inserted:
                    inserted += 1
                else:
                    updated += 1

                player_id, player_inserted = self._get_or_create_player(
                    cursor=cursor,
                    player_name=player_name,
                    date_of_birth=date_of_birth_value,
                    nationality_country_id=nationality_country_id,
                    position=position,
                    height=height,
                    raw_data=row
                )

                if player_inserted:
                    inserted += 1
                else:
                    updated += 1

                self._upsert_external_mapping(
                    cursor=cursor,
                    source_id=source_id,
                    entity_type="player",
                    unified_entity_id=player_id,
                    external_id=f"{source_code}_ROW_{row_number}",
                    external_name=player_name,
                    raw_data=row
                )

                history_inserted, history_updated = self._upsert_player_team_history(
                    cursor=cursor,
                    player_id=player_id,
                    team_id=team_id,
                    competition_id=competition_id,
                    source_id=source_id,
                    raw_data=row
                )

                if history_inserted:
                    inserted += 1

                if history_updated:
                    updated += 1

                market_inserted, market_updated = self._upsert_market_value(
                    cursor=cursor,
                    player_id=player_id,
                    source_id=source_id,
                    market_value=market_value,
                    raw_data=row
                )

                if market_inserted:
                    inserted += 1

                if market_updated:
                    updated += 1

            self._finish_import_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=records_found,
                records_inserted=inserted,
                records_updated=updated,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "source_code": source_code,
                "file_name": raw_file["file_name"],
                "records_found": records_found,
                "records_inserted": inserted,
                "records_updated": updated,
                "records_skipped": skipped,
                "message": "Raw CSV verisi unified tablolara dönüştürüldü."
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
                "records_updated": 0,
                "records_skipped": 0
            }

        finally:
            if connection:
                connection.close()