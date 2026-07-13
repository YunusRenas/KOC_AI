import json
from datetime import date, datetime
from decimal import Decimal

from db import get_connection
from unified_schema_setup import setup_unified_football_schema


class UnifiedSportmonksBridgeService:
    def __init__(self):
        self.source_code = "SPORTMONKS"
        self.source_name = "Sportmonks Football API"

    def _json_default(self, value):
        if isinstance(value, (datetime, date)):
            return value.isoformat()

        if isinstance(value, Decimal):
            return float(value)

        return str(value)

    def _safe_json(self, value):
        if value is None:
            return json.dumps({}, ensure_ascii=False)

        if isinstance(value, str):
            try:
                json.loads(value)
                return value
            except Exception:
                return json.dumps(
                    {"value": value},
                    ensure_ascii=False,
                    default=self._json_default
                )

        return json.dumps(
            value,
            ensure_ascii=False,
            default=self._json_default
        )

    def _to_str(self, value):
        if value is None:
            return None

        return str(value)

    def _to_int(self, value):
        if value is None:
            return None

        try:
            return int(value)
        except Exception:
            return None

    def _pick(self, row, keys, default=None):
        for key in keys:
            if key in row and row[key] is not None:
                return row[key]

        return default

    def _fetch_dicts(self, cursor, query, params=None):
        cursor.execute(query, params or ())

        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchall()

        results = []

        for row in rows:
            item = {}

            for index, column in enumerate(columns):
                item[column] = row[index]

            results.append(item)

        return results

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
                "LIVE_API_CACHE",
                "Sportmonks API'den çekilip PostgreSQL cache'e yazılan futbol verileri."
            )
        )

        return cursor.fetchone()[0]

    def _start_import_log(self, cursor, source_id, import_type):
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
                "SPORTMONKS_CACHE"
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
                str(external_id)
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
                str(external_id),
                external_name,
                self._safe_json(raw_data)
            )
        )

    def _get_or_create_country(
        self,
        cursor,
        source_id,
        country_name,
        country_code=None,
        external_country_id=None,
        raw_data=None
    ):
        if external_country_id is not None:
            mapped_id = self._get_mapped_entity_id(
                cursor=cursor,
                source_id=source_id,
                entity_type="country",
                external_id=external_country_id
            )

            if mapped_id:
                return mapped_id

        final_country_name = country_name

        if not final_country_name:
            if external_country_id is not None:
                final_country_name = f"Sportmonks Country {external_country_id}"
            else:
                final_country_name = "Unknown Country"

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
                region_name = COALESCE(EXCLUDED.region_name, unified_countries.region_name),
                updated_at = CURRENT_TIMESTAMP
            RETURNING id;
            """,
            (
                final_country_name,
                country_code,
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
                external_name=final_country_name,
                raw_data=raw_data or {}
            )

        return country_id

    def _get_or_create_competition(self, cursor, source_id, league_row):
        external_league_id = self._pick(
            league_row,
            ["external_league_id", "league_id", "id"]
        )

        mapped_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="competition",
            external_id=external_league_id
        )

        if mapped_id:
            return mapped_id, False

        league_name = self._pick(
            league_row,
            ["league_name", "name"],
            default=f"Sportmonks League {external_league_id}"
        )

        country_id_value = self._pick(league_row, ["country_id"])
        country_name = self._pick(league_row, ["country_name"])

        country_id = self._get_or_create_country(
            cursor=cursor,
            source_id=source_id,
            country_name=country_name,
            external_country_id=country_id_value,
            raw_data=league_row
        )

        competition_type = self._pick(
            league_row,
            ["league_type", "type"],
            default="league"
        )

        cursor.execute(
            """
            SELECT id
            FROM unified_competitions
            WHERE competition_name = %s
            AND country_id IS NOT DISTINCT FROM %s
            LIMIT 1;
            """,
            (
                league_name,
                country_id
            )
        )

        existing = cursor.fetchone()

        if existing:
            competition_id = existing[0]
            inserted = False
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
                    league_name,
                    country_id,
                    competition_type,
                    None,
                    self._pick(league_row, ["gender"]),
                    None
                )
            )

            competition_id = cursor.fetchone()[0]
            inserted = True

        self._upsert_mapping(
            cursor=cursor,
            source_id=source_id,
            entity_type="competition",
            unified_entity_id=competition_id,
            external_id=external_league_id,
            external_name=league_name,
            raw_data=league_row
        )

        return competition_id, inserted

    def _get_or_create_team(self, cursor, source_id, team_row):
        external_team_id = self._pick(
            team_row,
            ["external_team_id", "team_id", "id"]
        )

        mapped_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="team",
            external_id=external_team_id
        )

        if mapped_id:
            return mapped_id, False

        team_name = self._pick(
            team_row,
            ["team_name", "name"],
            default=f"Sportmonks Team {external_team_id}"
        )

        country_id_value = self._pick(team_row, ["country_id"])
        country_name = self._pick(team_row, ["country_name"])

        country_id = self._get_or_create_country(
            cursor=cursor,
            source_id=source_id,
            country_name=country_name,
            external_country_id=country_id_value,
            raw_data=team_row
        )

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
            team_id = existing[0]
            inserted = False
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
                    team_name,
                    self._pick(team_row, ["short_code", "short_name"]),
                    country_id,
                    self._to_int(self._pick(team_row, ["founded_year", "founded"])),
                    self._pick(team_row, ["team_type", "type"]),
                    self._pick(team_row, ["image_url", "image_path", "logo_url"])
                )
            )

            team_id = cursor.fetchone()[0]
            inserted = True

        self._upsert_mapping(
            cursor=cursor,
            source_id=source_id,
            entity_type="team",
            unified_entity_id=team_id,
            external_id=external_team_id,
            external_name=team_name,
            raw_data=team_row
        )

        return team_id, inserted

    def _calculate_player_quality_level(self, player_row):
        quality = 1

        if self._pick(player_row, ["date_of_birth"]):
            quality = max(quality, 2)

        if self._pick(player_row, ["height"]) or self._pick(player_row, ["weight"]):
            quality = max(quality, 2)

        if self._pick(player_row, ["position_id"]) or self._pick(player_row, ["detailed_position_id"]):
            quality = max(quality, 2)

        return quality

    def _get_or_create_player(self, cursor, source_id, player_row):
        external_player_id = self._pick(
            player_row,
            ["external_player_id", "player_id", "id"]
        )

        mapped_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="player",
            external_id=external_player_id
        )

        if mapped_id:
            return mapped_id, False

        player_name = self._pick(
            player_row,
            ["player_name", "display_name", "common_name", "name"],
            default=f"Sportmonks Player {external_player_id}"
        )

        display_name = self._pick(player_row, ["display_name"])
        firstname = self._pick(player_row, ["firstname", "first_name"])
        lastname = self._pick(player_row, ["lastname", "last_name"])
        date_of_birth_value = self._pick(player_row, ["date_of_birth"])
        gender = self._pick(player_row, ["gender"])
        height = self._pick(player_row, ["height"])
        weight = self._pick(player_row, ["weight"])
        image_url = self._pick(player_row, ["image_url", "image_path"])

        country_id_value = self._pick(player_row, ["country_id"])
        nationality_id_value = self._pick(player_row, ["nationality_id"])

        birth_country_id = None
        nationality_country_id = None

        if country_id_value is not None:
            birth_country_id = self._get_or_create_country(
                cursor=cursor,
                source_id=source_id,
                country_name=None,
                external_country_id=country_id_value,
                raw_data=player_row
            )

        if nationality_id_value is not None:
            nationality_country_id = self._get_or_create_country(
                cursor=cursor,
                source_id=source_id,
                country_name=None,
                external_country_id=nationality_id_value,
                raw_data=player_row
            )

        position_id = self._pick(player_row, ["position_id"])
        detailed_position_id = self._pick(player_row, ["detailed_position_id"])

        primary_position = None
        detailed_position = None

        if position_id:
            primary_position = f"SPORTMONKS_POSITION_{position_id}"

        if detailed_position_id:
            detailed_position = f"SPORTMONKS_DETAILED_POSITION_{detailed_position_id}"

        data_quality_level = self._calculate_player_quality_level(player_row)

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
                self._to_str(date_of_birth_value)
            )
        )

        existing = cursor.fetchone()

        if existing:
            player_id = existing[0]
            inserted = False

            cursor.execute(
                """
                UPDATE unified_players
                SET
                    display_name = COALESCE(%s, display_name),
                    firstname = COALESCE(%s, firstname),
                    lastname = COALESCE(%s, lastname),
                    birth_country_id = COALESCE(%s, birth_country_id),
                    nationality_country_id = COALESCE(%s, nationality_country_id),
                    gender = COALESCE(%s, gender),
                    height = COALESCE(%s, height),
                    weight = COALESCE(%s, weight),
                    primary_position = COALESCE(%s, primary_position),
                    detailed_position = COALESCE(%s, detailed_position),
                    image_url = COALESCE(%s, image_url),
                    data_quality_level = GREATEST(data_quality_level, %s),
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    display_name,
                    firstname,
                    lastname,
                    birth_country_id,
                    nationality_country_id,
                    self._to_str(gender),
                    self._to_str(height),
                    self._to_str(weight),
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
                    display_name,
                    firstname,
                    lastname,
                    self._to_str(date_of_birth_value),
                    birth_country_id,
                    nationality_country_id,
                    self._to_str(gender),
                    self._to_str(height),
                    self._to_str(weight),
                    None,
                    primary_position,
                    detailed_position,
                    image_url,
                    data_quality_level
                )
            )

            player_id = cursor.fetchone()[0]
            inserted = True

        self._upsert_mapping(
            cursor=cursor,
            source_id=source_id,
            entity_type="player",
            unified_entity_id=player_id,
            external_id=external_player_id,
            external_name=player_name,
            raw_data=player_row
        )

        return player_id, inserted

    def _is_current_squad_record(self, end_date):
        if not end_date:
            return True

        try:
            parsed_date = date.fromisoformat(str(end_date))
            return parsed_date >= date.today()
        except Exception:
            return False

    def _upsert_player_team_history(self, cursor, source_id, squad_row):
        external_player_id = self._pick(
            squad_row,
            ["external_player_id", "player_id"]
        )

        external_team_id = self._pick(
            squad_row,
            ["external_team_id", "team_id"]
        )

        player_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="player",
            external_id=external_player_id
        )

        team_id = self._get_mapped_entity_id(
            cursor=cursor,
            source_id=source_id,
            entity_type="team",
            external_id=external_team_id
        )

        if not player_id or not team_id:
            return False, False

        start_date_value = self._pick(squad_row, ["start_date", "start"])
        end_date_value = self._pick(squad_row, ["end_date", "end"])
        jersey_number = self._pick(squad_row, ["jersey_number"])

        cursor.execute(
            """
            SELECT id
            FROM unified_player_team_history
            WHERE player_id = %s
            AND team_id = %s
            AND source_id = %s
            AND COALESCE(start_date, '') = COALESCE(%s, '')
            AND COALESCE(end_date, '') = COALESCE(%s, '')
            LIMIT 1;
            """,
            (
                player_id,
                team_id,
                source_id,
                self._to_str(start_date_value),
                self._to_str(end_date_value)
            )
        )

        existing = cursor.fetchone()

        if existing:
            history_id = existing[0]

            cursor.execute(
                """
                UPDATE unified_player_team_history
                SET
                    jersey_number = COALESCE(%s, jersey_number),
                    is_current = %s,
                    raw_data = %s::jsonb,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s;
                """,
                (
                    self._to_str(jersey_number),
                    self._is_current_squad_record(end_date_value),
                    self._safe_json(squad_row),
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
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP);
            """,
            (
                player_id,
                team_id,
                None,
                None,
                self._to_str(start_date_value),
                self._to_str(end_date_value),
                self._to_str(jersey_number),
                self._is_current_squad_record(end_date_value),
                source_id,
                self._safe_json(squad_row)
            )
        )

        return True, False

    def import_sportmonks_cache_to_unified(self):
        setup_unified_football_schema()

        connection = None
        log_id = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            source_id = self._get_or_create_source(cursor)

            log_id = self._start_import_log(
                cursor=cursor,
                source_id=source_id,
                import_type="SPORTMONKS_CACHE_TO_UNIFIED"
            )

            connection.commit()

            leagues = self._fetch_dicts(
                cursor,
                "SELECT * FROM sportmonks_cached_leagues;"
            )

            teams = self._fetch_dicts(
                cursor,
                "SELECT * FROM sportmonks_cached_teams;"
            )

            players = self._fetch_dicts(
                cursor,
                "SELECT * FROM sportmonks_cached_players;"
            )

            squads = self._fetch_dicts(
                cursor,
                "SELECT * FROM sportmonks_cached_squads;"
            )

            records_found = len(leagues) + len(teams) + len(players) + len(squads)
            inserted = 0
            updated = 0

            print("Sportmonks cache → unified aktarımı başladı...")
            print("Lig:", len(leagues))
            print("Takım:", len(teams))
            print("Oyuncu:", len(players))
            print("Kadro:", len(squads))

            for league in leagues:
                _, was_inserted = self._get_or_create_competition(
                    cursor=cursor,
                    source_id=source_id,
                    league_row=league
                )

                if was_inserted:
                    inserted += 1
                else:
                    updated += 1

            for team in teams:
                _, was_inserted = self._get_or_create_team(
                    cursor=cursor,
                    source_id=source_id,
                    team_row=team
                )

                if was_inserted:
                    inserted += 1
                else:
                    updated += 1

            for player in players:
                _, was_inserted = self._get_or_create_player(
                    cursor=cursor,
                    source_id=source_id,
                    player_row=player
                )

                if was_inserted:
                    inserted += 1
                else:
                    updated += 1

            for squad in squads:
                was_inserted, was_updated = self._upsert_player_team_history(
                    cursor=cursor,
                    source_id=source_id,
                    squad_row=squad
                )

                if was_inserted:
                    inserted += 1

                if was_updated:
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
                "source_id": source_id,
                "records_found": records_found,
                "records_inserted": inserted,
                "records_updated": updated,
                "league_count": len(leagues),
                "team_count": len(teams),
                "player_count": len(players),
                "squad_count": len(squads),
                "message": "Sportmonks cache verisi unified tablolara aktarıldı."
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
                "records_found": 0,
                "records_inserted": 0,
                "records_updated": 0,
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()