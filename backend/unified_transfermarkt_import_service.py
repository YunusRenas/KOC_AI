from psycopg2 import sql as pgsql
import csv
import json
import os
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_schema_setup import setup_unified_football_schema


class UnifiedTransfermarktImportService:
    def __init__(self):
        self.source_code = "TRANSFERMARKT_KAGGLE"
        self.source_name = "Transfermarkt Kaggle Dataset"
        self.backend_dir = os.path.dirname(os.path.abspath(__file__))
        self.kaggle_dir = os.path.join(self.backend_dir, "data_sources", "kaggle")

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

        if final_value.lower() in ["nan", "none", "null"]:
            return None

        return final_value

    def _to_int(self, value):
        value = self._to_str(value)

        if value is None:
            return None

        try:
            return int(float(value))
        except Exception:
            return None

    def _to_number(self, value):
        value = self._to_str(value)

        if value is None:
            return None

        try:
            clean_value = value
            clean_value = clean_value.replace("€", "")
            clean_value = clean_value.replace(",", "")
            clean_value = clean_value.replace(" ", "")

            if clean_value.lower() in ["free", "free_transfer", "-", "?"]:
                return None

            return float(clean_value)
        except Exception:
            return None

    def _pick(self, row, keys, default=None):
        for key in keys:
            if key in row:
                value = self._to_str(row.get(key))

                if value is not None:
                    return value

        return default

    def _csv_path(self, file_name):
        return os.path.join(self.kaggle_dir, file_name)

    def _file_exists(self, file_name):
        return os.path.exists(self._csv_path(file_name))

    def _read_csv(self, file_name, max_rows=None):
        file_path = self._csv_path(file_name)

        if not os.path.exists(file_path):
            return []

        rows = []

        with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            for index, row in enumerate(reader):
                if max_rows is not None and index >= max_rows:
                    break

                rows.append(row)

        return rows

    def _ensure_optional_columns(self, cursor):
        optional_columns = [
            ("unified_player_market_values", "updated_at"),
            ("unified_player_transfers", "updated_at"),
            ("unified_matches", "updated_at"),
            ("unified_match_events", "updated_at")
        ]

        for table_name, column_name in optional_columns:
            cursor.execute(
                pgsql.SQL(
                    "ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} TIMESTAMP DEFAULT CURRENT_TIMESTAMP;"
                ).format(pgsql.Identifier(table_name), pgsql.Identifier(column_name))
            )

    def _get_or_create_source(self, cursor):
        cursor.execute(
            """
            INSERT INTO unified_data_sources (
                source_code,
                source_name,
                source_type,
                description,
                is_active,
                updated_at
            )
            VALUES (%s, %s, %s, %s, TRUE, CURRENT_TIMESTAMP)
            ON CONFLICT (source_code)
            DO UPDATE SET
                source_name = EXCLUDED.source_name,
                source_type = EXCLUDED.source_type,
                description = EXCLUDED.description,
                is_active = TRUE,
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                self.source_code,
                self.source_name,
                "KAGGLE_DATASET",
                "Kaggle üzerindeki Transfermarkt futbol veri setinden içe aktarılan veriler."
            )
        )

        return cursor.fetchone()[0]

    def _start_import_log(self, cursor, source_id):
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
                "TRANSFERMARKT_KAGGLE_IMPORT",
                "STARTED",
                "data_sources/kaggle"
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

    def _get_mapped_entity_id(self, cursor, source_id, entity_type, external_id):
        external_id = self._to_str(external_id)

        if external_id is None:
            return None

        cursor.execute(
            """
            SELECT unified_entity_id
            FROM unified_external_mappings
            WHERE source_id = %s
            AND entity_type = %s
            AND external_id = %s
            LIMIT 1;
            """,
            (
                source_id,
                entity_type,
                external_id
            )
        )

        row = cursor.fetchone()

        if not row:
            return None

        return row[0]

    def _upsert_mapping(
        self,
        cursor,
        source_id,
        entity_type,
        unified_entity_id,
        external_id,
        external_name,
        raw_data
    ):
        external_id = self._to_str(external_id)

        if external_id is None:
            return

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
                external_id,
                external_name,
                self._safe_json(raw_data)
            )
        )

    def _get_or_create_country(self, cursor, source_id, country_name, external_country_id=None, raw_data=None):
        country_name = self._to_str(country_name)

        if country_name is None:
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
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                country_name,
                None,
                None
            )
        )

        country_id = cursor.fetchone()[0]

        if external_country_id is not None:
            self._upsert_mapping(
                cursor=cursor,
                source_id=source_id,
                entity_type="country",
                unified_entity_id=country_id,
                external_id=external_country_id,
                external_name=country_name,
                raw_data=raw_data or {}
            )

        return country_id

    def _import_competitions(self, cursor, source_id, max_rows=None):
        rows = self._read_csv("competitions.csv", max_rows=max_rows)

        inserted = 0
        updated = 0

        for row in rows:
            external_id = self._pick(row, ["competition_id"])
            name = self._pick(row, ["name", "competition_name"])
            country_name = self._pick(row, ["country_name"])
            country_id_external = self._pick(row, ["country_id"])
            competition_type = self._pick(row, ["type"])
            sub_type = self._pick(row, ["sub_type"])

            if name is None:
                continue

            country_id = self._get_or_create_country(
                cursor=cursor,
                source_id=source_id,
                country_name=country_name,
                external_country_id=country_id_external,
                raw_data=row
            )

            mapped_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="competition",
                external_id=external_id
            )

            if mapped_id:
                competition_id = mapped_id
                updated += 1

                cursor.execute(
                    """
                    UPDATE unified_competitions
                    SET
                        competition_name = %s,
                        country_id = %s,
                        competition_type = %s,
                        season_format = %s,
                        is_active = TRUE,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        name,
                        country_id,
                        competition_type,
                        sub_type,
                        competition_id
                    )
                )
            else:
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
                        name,
                        country_id,
                        competition_type,
                        None,
                        "male",
                        sub_type
                    )
                )

                competition_id = cursor.fetchone()[0]
                inserted += 1

            self._upsert_mapping(
                cursor=cursor,
                source_id=source_id,
                entity_type="competition",
                unified_entity_id=competition_id,
                external_id=external_id,
                external_name=name,
                raw_data=row
            )

        return {
            "records_found": len(rows),
            "inserted": inserted,
            "updated": updated
        }

    def _get_competition_country_id(self, cursor, source_id, competition_external_id):
        competition_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="competition",
            external_id=competition_external_id
        )

        if not competition_id:
            return None

        cursor.execute(
            """
            SELECT country_id
            FROM unified_competitions
            WHERE id = %s
            LIMIT 1;
            """,
            (competition_id,)
        )

        row = cursor.fetchone()

        if not row:
            return None

        return row[0]

    def _import_clubs(self, cursor, source_id, max_rows=None):
        rows = self._read_csv("clubs.csv", max_rows=max_rows)

        inserted = 0
        updated = 0

        for row in rows:
            external_id = self._pick(row, ["club_id"])
            name = self._pick(row, ["name", "club_name"])
            domestic_competition_id = self._pick(row, ["domestic_competition_id"])
            founded_year = self._to_int(self._pick(row, ["founded"]))
            logo_url = self._pick(row, ["image_url", "url"])

            if name is None:
                continue

            country_id = self._get_competition_country_id(
                cursor=cursor,
                source_id=source_id,
                competition_external_id=domestic_competition_id
            )

            mapped_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="team",
                external_id=external_id
            )

            if mapped_id:
                team_id = mapped_id
                updated += 1

                cursor.execute(
                    """
                    UPDATE unified_teams
                    SET
                        team_name = %s,
                        country_id = COALESCE(%s, country_id),
                        founded_year = COALESCE(%s, founded_year),
                        team_type = %s,
                        logo_url = COALESCE(%s, logo_url),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        name,
                        country_id,
                        founded_year,
                        "club",
                        logo_url,
                        team_id
                    )
                )
            else:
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
                        name,
                        None,
                        country_id,
                        founded_year,
                        "club",
                        logo_url
                    )
                )

                team_id = cursor.fetchone()[0]
                inserted += 1

            self._upsert_mapping(
                cursor=cursor,
                source_id=source_id,
                entity_type="team",
                unified_entity_id=team_id,
                external_id=external_id,
                external_name=name,
                raw_data=row
            )

        return {
            "records_found": len(rows),
            "inserted": inserted,
            "updated": updated
        }

    def _calculate_player_quality_level(self, row):
        quality = 1

        if self._pick(row, ["date_of_birth"]):
            quality = max(quality, 2)

        if self._pick(row, ["position", "sub_position"]):
            quality = max(quality, 2)

        if self._pick(row, ["height_in_cm"]):
            quality = max(quality, 2)

        if self._pick(row, ["market_value_in_eur"]):
            quality = max(quality, 3)

        return quality

    def _import_players(self, cursor, source_id, max_rows=None):
        rows = self._read_csv("players.csv", max_rows=max_rows)

        inserted = 0
        updated = 0
        history_inserted = 0
        market_inserted = 0

        for row in rows:
            external_id = self._pick(row, ["player_id"])
            player_name = self._pick(row, ["name"])
            first_name = self._pick(row, ["first_name"])
            last_name = self._pick(row, ["last_name"])
            date_of_birth = self._pick(row, ["date_of_birth"])
            birth_country_name = self._pick(row, ["country_of_birth"])
            nationality_name = self._pick(row, ["country_of_citizenship"])
            height = self._pick(row, ["height_in_cm"])
            preferred_foot = self._pick(row, ["foot"])
            primary_position = self._pick(row, ["position"])
            detailed_position = self._pick(row, ["sub_position"])
            image_url = self._pick(row, ["image_url"])
            current_club_id = self._pick(row, ["current_club_id"])
            market_value = self._to_number(self._pick(row, ["market_value_in_eur"]))

            if player_name is None:
                continue

            birth_country_id = self._get_or_create_country(
                cursor=cursor,
                source_id=source_id,
                country_name=birth_country_name
            )

            nationality_country_id = self._get_or_create_country(
                cursor=cursor,
                source_id=source_id,
                country_name=nationality_name
            )

            data_quality_level = self._calculate_player_quality_level(row)

            mapped_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="player",
                external_id=external_id
            )

            if mapped_id:
                player_id = mapped_id
                updated += 1

                cursor.execute(
                    """
                    UPDATE unified_players
                    SET
                        player_name = %s,
                        display_name = %s,
                        firstname = COALESCE(%s, firstname),
                        lastname = COALESCE(%s, lastname),
                        date_of_birth = COALESCE(%s, date_of_birth),
                        birth_country_id = COALESCE(%s, birth_country_id),
                        nationality_country_id = COALESCE(%s, nationality_country_id),
                        gender = COALESCE(gender, 'male'),
                        height = COALESCE(%s, height),
                        preferred_foot = COALESCE(%s, preferred_foot),
                        primary_position = COALESCE(%s, primary_position),
                        detailed_position = COALESCE(%s, detailed_position),
                        image_url = COALESCE(%s, image_url),
                        data_quality_level = GREATEST(data_quality_level, %s),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        player_name,
                        player_name,
                        first_name,
                        last_name,
                        date_of_birth,
                        birth_country_id,
                        nationality_country_id,
                        height,
                        preferred_foot,
                        primary_position,
                        detailed_position,
                        image_url,
                        data_quality_level,
                        player_id
                    )
                )
            else:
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
                        first_name,
                        last_name,
                        date_of_birth,
                        birth_country_id,
                        nationality_country_id,
                        "male",
                        height,
                        None,
                        preferred_foot,
                        primary_position,
                        detailed_position,
                        image_url,
                        data_quality_level
                    )
                )

                player_id = cursor.fetchone()[0]
                inserted += 1

            self._upsert_mapping(
                cursor=cursor,
                source_id=source_id,
                entity_type="player",
                unified_entity_id=player_id,
                external_id=external_id,
                external_name=player_name,
                raw_data=row
            )

            team_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="team",
                external_id=current_club_id
            )

            if team_id:
                cursor.execute(
                    """
                    SELECT id
                    FROM unified_player_team_history
                    WHERE player_id = %s
                    AND team_id = %s
                    AND source_id = %s
                    AND is_current = TRUE
                    LIMIT 1;
                    """,
                    (
                        player_id,
                        team_id,
                        source_id
                    )
                )

                existing_history = cursor.fetchone()

                if not existing_history:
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
                            None,
                            self._pick(row, ["last_season"]),
                            None,
                            self._pick(row, ["contract_expiration_date"]),
                            None,
                            source_id,
                            self._safe_json(row)
                        )
                    )

                    history_inserted += 1

            if market_value is not None:
                self._upsert_market_value(
                    cursor=cursor,
                    player_id=player_id,
                    source_id=source_id,
                    market_value=market_value,
                    market_value_date="LATEST_FROM_PLAYERS_CSV",
                    raw_data=row
                )

                market_inserted += 1

        return {
            "records_found": len(rows),
            "inserted": inserted,
            "updated": updated,
            "history_inserted": history_inserted,
            "market_inserted": market_inserted
        }

    def _upsert_market_value(
        self,
        cursor,
        player_id,
        source_id,
        market_value,
        market_value_date,
        raw_data
    ):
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
                    existing[0]
                )
            )
        else:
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

    def _import_player_valuations(self, cursor, source_id, max_rows=None):
        rows = self._read_csv("player_valuations.csv", max_rows=max_rows)

        inserted_or_updated = 0
        skipped = 0

        for row in rows:
            player_external_id = self._pick(row, ["player_id"])
            player_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="player",
                external_id=player_external_id
            )

            if not player_id:
                skipped += 1
                continue

            market_value = self._to_number(self._pick(row, ["market_value_in_eur", "market_value"]))
            market_value_date = self._pick(row, ["date"])

            if market_value is None or market_value_date is None:
                skipped += 1
                continue

            self._upsert_market_value(
                cursor=cursor,
                player_id=player_id,
                source_id=source_id,
                market_value=market_value,
                market_value_date=market_value_date,
                raw_data=row
            )

            inserted_or_updated += 1

        return {
            "records_found": len(rows),
            "inserted_or_updated": inserted_or_updated,
            "skipped": skipped
        }

    def _import_transfers(self, cursor, source_id, max_rows=None):
        rows = self._read_csv("transfers.csv", max_rows=max_rows)

        inserted = 0
        skipped = 0

        for row in rows:
            player_external_id = self._pick(row, ["player_id"])
            player_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="player",
                external_id=player_external_id
            )

            if not player_id:
                skipped += 1
                continue

            from_team_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="team",
                external_id=self._pick(row, ["from_club_id"])
            )

            to_team_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="team",
                external_id=self._pick(row, ["to_club_id"])
            )

            transfer_date = self._pick(row, ["transfer_date", "date"])
            transfer_fee = self._to_number(self._pick(row, ["transfer_fee"]))
            market_value = self._to_number(self._pick(row, ["market_value_in_eur"]))

            cursor.execute(
                """
                SELECT id
                FROM unified_player_transfers
                WHERE player_id = %s
                AND source_id = %s
                AND COALESCE(transfer_date, '') = COALESCE(%s, '')
                AND from_team_id IS NOT DISTINCT FROM %s
                AND to_team_id IS NOT DISTINCT FROM %s
                LIMIT 1;
                """,
                (
                    player_id,
                    source_id,
                    transfer_date,
                    from_team_id,
                    to_team_id
                )
            )

            existing = cursor.fetchone()

            if existing:
                cursor.execute(
                    """
                    UPDATE unified_player_transfers
                    SET
                        transfer_fee = COALESCE(%s, transfer_fee),
                        currency = %s,
                        transfer_type = COALESCE(%s, transfer_type),
                        raw_data = %s::jsonb,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        transfer_fee,
                        "EUR",
                        self._pick(row, ["transfer_type"]),
                        self._safe_json(row),
                        existing[0]
                    )
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO unified_player_transfers (
                        player_id,
                        from_team_id,
                        to_team_id,
                        transfer_date,
                        transfer_fee,
                        currency,
                        transfer_type,
                        source_id,
                        raw_data,
                        updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP);
                    """,
                    (
                        player_id,
                        from_team_id,
                        to_team_id,
                        transfer_date,
                        transfer_fee,
                        "EUR",
                        self._pick(row, ["transfer_type"]),
                        source_id,
                        self._safe_json(row)
                    )
                )

                inserted += 1

            if market_value is not None:
                self._upsert_market_value(
                    cursor=cursor,
                    player_id=player_id,
                    source_id=source_id,
                    market_value=market_value,
                    market_value_date=f"TRANSFER_{transfer_date}",
                    raw_data=row
                )

        return {
            "records_found": len(rows),
            "inserted": inserted,
            "skipped": skipped
        }

    def import_transfermarkt_core(self, max_rows_per_file=None):
        setup_unified_football_schema()

        connection = None
        log_id = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            self._ensure_optional_columns(cursor)

            source_id = self._get_or_create_source(cursor)
            log_id = self._start_import_log(cursor, source_id)

            required_files = [
                "competitions.csv",
                "clubs.csv",
                "players.csv",
                "player_valuations.csv",
                "transfers.csv"
            ]

            missing_files = []

            for file_name in required_files:
                if not self._file_exists(file_name):
                    missing_files.append(file_name)

            if missing_files:
                return {
                    "ok": False,
                    "message": "Eksik Kaggle CSV dosyaları var.",
                    "missing_files": missing_files
                }

            print("Transfermarkt Kaggle import başladı...")
            print("Klasör:", self.kaggle_dir)
            print("Limit:", max_rows_per_file)

            competitions_result = self._import_competitions(
                cursor=cursor,
                source_id=source_id,
                max_rows=max_rows_per_file
            )

            clubs_result = self._import_clubs(
                cursor=cursor,
                source_id=source_id,
                max_rows=max_rows_per_file
            )

            players_result = self._import_players(
                cursor=cursor,
                source_id=source_id,
                max_rows=max_rows_per_file
            )

            valuations_result = self._import_player_valuations(
                cursor=cursor,
                source_id=source_id,
                max_rows=max_rows_per_file
            )

            transfers_result = self._import_transfers(
                cursor=cursor,
                source_id=source_id,
                max_rows=max_rows_per_file
            )

            total_found = (
                competitions_result["records_found"]
                + clubs_result["records_found"]
                + players_result["records_found"]
                + valuations_result["records_found"]
                + transfers_result["records_found"]
            )

            total_inserted = (
                competitions_result.get("inserted", 0)
                + clubs_result.get("inserted", 0)
                + players_result.get("inserted", 0)
                + players_result.get("history_inserted", 0)
                + players_result.get("market_inserted", 0)
                + valuations_result.get("inserted_or_updated", 0)
                + transfers_result.get("inserted", 0)
            )

            total_updated = (
                competitions_result.get("updated", 0)
                + clubs_result.get("updated", 0)
                + players_result.get("updated", 0)
            )

            self._finish_import_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=total_found,
                records_inserted=total_inserted,
                records_updated=total_updated,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "source_id": source_id,
                "max_rows_per_file": max_rows_per_file,
                "competitions": competitions_result,
                "clubs": clubs_result,
                "players": players_result,
                "player_valuations": valuations_result,
                "transfers": transfers_result,
                "records_found": total_found,
                "records_inserted": total_inserted,
                "records_updated": total_updated,
                "message": "Transfermarkt Kaggle core verileri unified tablolara aktarıldı."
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
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()