import json
from datetime import datetime

from db import get_connection
from providers.sportmonks_provider import SportmonksFootballProvider


class SportmonksCacheSyncService:
    def __init__(self):
        self.provider = SportmonksFootballProvider()

    def _start_log(self, cursor, sync_type):
        cursor.execute(
            """
            INSERT INTO sportmonks_cache_sync_logs (
                sync_type,
                provider_name,
                status,
                started_at
            )
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            RETURNING id;
            """,
            (
                sync_type,
                "SPORTMONKS",
                "STARTED"
            )
        )

        return cursor.fetchone()[0]

    def _finish_log(
        self,
        cursor,
        log_id,
        status,
        records_found=0,
        records_inserted_or_updated=0,
        error_message=None
    ):
        cursor.execute(
            """
            UPDATE sportmonks_cache_sync_logs
            SET
                status = %s,
                records_found = %s,
                records_inserted_or_updated = %s,
                error_message = %s,
                finished_at = CURRENT_TIMESTAMP
            WHERE id = %s;
            """,
            (
                status,
                records_found,
                records_inserted_or_updated,
                error_message,
                log_id
            )
        )

    def _safe_json(self, value):
        return json.dumps(value, ensure_ascii=False)

    def _extract_country_id(self, item):
        country_id = item.get("country_id")

        if country_id:
            return str(country_id)

        country = item.get("country")

        if isinstance(country, dict):
            value = country.get("id")
            if value:
                return str(value)

        return None

    def _extract_country_name(self, item):
        country = item.get("country")

        if isinstance(country, dict):
            name = country.get("name")
            if name:
                return name

        country_name = item.get("country_name")

        if country_name:
            return country_name

        return None

    def sync_leagues(self):
        connection = None
        log_id = None

        try:
            if not self.provider.is_configured():
                print("⚠️ Sportmonks token yok. Lig sync yapılmadı.")
                return {
                    "ok": False,
                    "records": 0,
                    "message": "Sportmonks token yok."
                }

            connection = get_connection()
            cursor = connection.cursor()

            log_id = self._start_log(cursor, "SPORTMONKS_LEAGUES")
            connection.commit()

            result = self.provider.get_leagues()

            if not result.ok:
                self._finish_log(
                    cursor=cursor,
                    log_id=log_id,
                    status="FAILED",
                    records_found=0,
                    records_inserted_or_updated=0,
                    error_message=result.error
                )
                connection.commit()

                return {
                    "ok": False,
                    "records": 0,
                    "message": result.error
                }

            records = result.data
            saved_count = 0

            for item in records:
                external_league_id = item.get("id")

                if external_league_id is None:
                    continue

                league_name = item.get("name")
                league_type = item.get("type")
                country_id = self._extract_country_id(item)
                country_name = self._extract_country_name(item)
                logo_url = item.get("image_path")

                cursor.execute(
                    """
                    INSERT INTO sportmonks_cached_leagues (
                        provider_name,
                        external_league_id,
                        league_name,
                        league_type,
                        country_id,
                        country_name,
                        logo_url,
                        raw_data,
                        last_synced_at,
                        updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                    ON CONFLICT (provider_name, external_league_id)
                    DO UPDATE SET
                        league_name = EXCLUDED.league_name,
                        league_type = EXCLUDED.league_type,
                        country_id = EXCLUDED.country_id,
                        country_name = EXCLUDED.country_name,
                        logo_url = EXCLUDED.logo_url,
                        raw_data = EXCLUDED.raw_data,
                        last_synced_at = EXCLUDED.last_synced_at,
                        updated_at = EXCLUDED.updated_at;
                    """,
                    (
                        "SPORTMONKS",
                        str(external_league_id),
                        league_name,
                        league_type,
                        country_id,
                        country_name,
                        logo_url,
                        self._safe_json(item),
                        datetime.now(),
                        datetime.now()
                    )
                )

                saved_count += 1

            self._finish_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=len(records),
                records_inserted_or_updated=saved_count,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "records": saved_count,
                "message": "Lig verileri cache tablosuna kaydedildi."
            }

        except Exception as error:
            if connection:
                connection.rollback()

            try:
                if connection and log_id:
                    cursor = connection.cursor()
                    self._finish_log(
                        cursor=cursor,
                        log_id=log_id,
                        status="FAILED",
                        records_found=0,
                        records_inserted_or_updated=0,
                        error_message=str(error)
                    )
                    connection.commit()
            except Exception:
                pass

            return {
                "ok": False,
                "records": 0,
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def sync_teams(self):
        connection = None
        log_id = None

        try:
            if not self.provider.is_configured():
                print("⚠️ Sportmonks token yok. Takım sync yapılmadı.")
                return {
                    "ok": False,
                    "records": 0,
                    "message": "Sportmonks token yok."
                }

            connection = get_connection()
            cursor = connection.cursor()

            log_id = self._start_log(cursor, "SPORTMONKS_TEAMS")
            connection.commit()

            result = self.provider.get_teams()

            if not result.ok:
                self._finish_log(
                    cursor=cursor,
                    log_id=log_id,
                    status="FAILED",
                    records_found=0,
                    records_inserted_or_updated=0,
                    error_message=result.error
                )
                connection.commit()

                return {
                    "ok": False,
                    "records": 0,
                    "message": result.error
                }

            records = result.data
            saved_count = 0

            for item in records:
                external_team_id = item.get("id")

                if external_team_id is None:
                    continue

                team_name = item.get("name")
                short_code = item.get("short_code")
                country_id = self._extract_country_id(item)
                country_name = self._extract_country_name(item)
                founded_year = item.get("founded")
                logo_url = item.get("image_path")
                venue_id = item.get("venue_id")

                if founded_year is not None:
                    try:
                        founded_year = int(founded_year)
                    except Exception:
                        founded_year = None

                cursor.execute(
                    """
                    INSERT INTO sportmonks_cached_teams (
                        provider_name,
                        external_team_id,
                        team_name,
                        short_code,
                        country_id,
                        country_name,
                        founded_year,
                        logo_url,
                        venue_id,
                        raw_data,
                        last_synced_at,
                        updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                    ON CONFLICT (provider_name, external_team_id)
                    DO UPDATE SET
                        team_name = EXCLUDED.team_name,
                        short_code = EXCLUDED.short_code,
                        country_id = EXCLUDED.country_id,
                        country_name = EXCLUDED.country_name,
                        founded_year = EXCLUDED.founded_year,
                        logo_url = EXCLUDED.logo_url,
                        venue_id = EXCLUDED.venue_id,
                        raw_data = EXCLUDED.raw_data,
                        last_synced_at = EXCLUDED.last_synced_at,
                        updated_at = EXCLUDED.updated_at;
                    """,
                    (
                        "SPORTMONKS",
                        str(external_team_id),
                        team_name,
                        short_code,
                        country_id,
                        country_name,
                        founded_year,
                        logo_url,
                        str(venue_id) if venue_id is not None else None,
                        self._safe_json(item),
                        datetime.now(),
                        datetime.now()
                    )
                )

                saved_count += 1

            self._finish_log(
                cursor=cursor,
                log_id=log_id,
                status="SUCCESS",
                records_found=len(records),
                records_inserted_or_updated=saved_count,
                error_message=None
            )

            connection.commit()

            return {
                "ok": True,
                "records": saved_count,
                "message": "Takım verileri cache tablosuna kaydedildi."
            }

        except Exception as error:
            if connection:
                connection.rollback()

            try:
                if connection and log_id:
                    cursor = connection.cursor()
                    self._finish_log(
                        cursor=cursor,
                        log_id=log_id,
                        status="FAILED",
                        records_found=0,
                        records_inserted_or_updated=0,
                        error_message=str(error)
                    )
                    connection.commit()
            except Exception:
                pass

            return {
                "ok": False,
                "records": 0,
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def sync_all(self):
        league_result = self.sync_leagues()
        team_result = self.sync_teams()

        return {
            "ok": league_result["ok"] and team_result["ok"],
            "leagues": league_result,
            "teams": team_result
        }