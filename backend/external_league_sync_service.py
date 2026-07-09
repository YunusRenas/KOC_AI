from datetime import datetime

from psycopg2.extras import Json

from db import get_connection
from external_api_client import ApiFootballClient
from external_api_config import ExternalApiConfig


class ExternalLeagueSyncService:
    """
    Harici futbol API'sinden lig verilerini çeker
    ve external_leagues tablosuna kaydeder.

    Bu servis:
    - API'den lig verisi çeker
    - Gelen veriyi normalize eder
    - PostgreSQL'e upsert eder
    - external_sync_jobs tablosuna işlem kaydı atar
    """

    def __init__(self):
        self.provider_name = ExternalApiConfig.PROVIDER_NAME
        self.client = ApiFootballClient()

    def _create_sync_job(self, cursor, country, season):
        cursor.execute(
            """
            INSERT INTO external_sync_jobs (
                provider_name,
                sync_type,
                sync_status,
                season,
                started_at
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
            """,
            (
                self.provider_name,
                "leagues",
                "running",
                str(season),
                datetime.now()
            )
        )

        return cursor.fetchone()[0]

    def _finish_sync_job(
        self,
        cursor,
        job_id,
        status,
        inserted_count=0,
        updated_count=0,
        error_message=None,
        raw_response=None
    ):
        cursor.execute(
            """
            UPDATE external_sync_jobs
            SET
                sync_status = %s,
                finished_at = %s,
                inserted_count = %s,
                updated_count = %s,
                error_message = %s,
                raw_response = %s
            WHERE id = %s;
            """,
            (
                status,
                datetime.now(),
                inserted_count,
                updated_count,
                error_message,
                Json(raw_response) if raw_response is not None else None,
                job_id
            )
        )

    def _extract_season_value(self, league_item, requested_season):
        if requested_season:
            return str(requested_season)

        seasons = league_item.get("seasons", [])

        if seasons:
            year = seasons[0].get("year")
            if year:
                return str(year)

        return ExternalApiConfig.DEFAULT_SEASON

    def _normalize_league(self, league_item, requested_season):
        league = league_item.get("league", {})
        country = league_item.get("country", {})

        external_league_id = league.get("id")
        league_name = league.get("name")
        league_type = league.get("type")
        logo_url = league.get("logo")

        country_name = country.get("name")

        season_value = self._extract_season_value(league_item, requested_season)

        if external_league_id is None or not league_name:
            return None

        return {
            "provider_name": self.provider_name,
            "external_league_id": str(external_league_id),
            "league_name": league_name,
            "country": country_name,
            "season": season_value,
            "league_type": league_type,
            "logo_url": logo_url,
            "raw_data": league_item
        }

    def _upsert_league(self, cursor, normalized_league):
        cursor.execute(
            """
            INSERT INTO external_leagues (
                provider_name,
                external_league_id,
                league_name,
                country,
                season,
                league_type,
                logo_url,
                raw_data,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (provider_name, external_league_id, season)
            DO UPDATE SET
                league_name = EXCLUDED.league_name,
                country = EXCLUDED.country,
                league_type = EXCLUDED.league_type,
                logo_url = EXCLUDED.logo_url,
                raw_data = EXCLUDED.raw_data,
                updated_at = CURRENT_TIMESTAMP
            RETURNING
                CASE
                    WHEN xmax = 0 THEN 'inserted'
                    ELSE 'updated'
                END;
            """,
            (
                normalized_league["provider_name"],
                normalized_league["external_league_id"],
                normalized_league["league_name"],
                normalized_league["country"],
                normalized_league["season"],
                normalized_league["league_type"],
                normalized_league["logo_url"],
                Json(normalized_league["raw_data"])
            )
        )

        result = cursor.fetchone()[0]
        return result

    def sync_leagues(self, country=None, season=None):
        """
        Ligleri API'den çeker ve external_leagues tablosuna kaydeder.

        Örnek:
        service.sync_leagues(country="England", season="2024")
        """

        country = country or ExternalApiConfig.DEFAULT_COUNTRY
        season = season or ExternalApiConfig.DEFAULT_SEASON

        connection = None
        job_id = None

        inserted_count = 0
        updated_count = 0

        try:
            connection = get_connection()
            cursor = connection.cursor()

            job_id = self._create_sync_job(cursor, country, season)
            connection.commit()

            api_response = self.client.leagues(
                country=country,
                season=season
            )

            leagues = api_response.get("response", [])

            for league_item in leagues:
                normalized_league = self._normalize_league(
                    league_item=league_item,
                    requested_season=season
                )

                if normalized_league is None:
                    continue

                result = self._upsert_league(cursor, normalized_league)

                if result == "inserted":
                    inserted_count += 1
                else:
                    updated_count += 1

            self._finish_sync_job(
                cursor=cursor,
                job_id=job_id,
                status="success",
                inserted_count=inserted_count,
                updated_count=updated_count,
                raw_response={
                    "country": country,
                    "season": season,
                    "result_count": len(leagues)
                }
            )

            connection.commit()

            return {
                "ok": True,
                "provider_name": self.provider_name,
                "country": country,
                "season": season,
                "api_result_count": len(leagues),
                "inserted_count": inserted_count,
                "updated_count": updated_count
            }

        except Exception as error:
            if connection:
                connection.rollback()

            if connection and job_id:
                cursor = connection.cursor()
                self._finish_sync_job(
                    cursor=cursor,
                    job_id=job_id,
                    status="failed",
                    inserted_count=inserted_count,
                    updated_count=updated_count,
                    error_message=str(error)
                )
                connection.commit()

            return {
                "ok": False,
                "provider_name": self.provider_name,
                "country": country,
                "season": season,
                "inserted_count": inserted_count,
                "updated_count": updated_count,
                "error": str(error)
            }

        finally:
            if connection:
                connection.close()


if __name__ == "__main__":
    service = ExternalLeagueSyncService()

    result = service.sync_leagues(
        country=ExternalApiConfig.DEFAULT_COUNTRY,
        season=ExternalApiConfig.DEFAULT_SEASON
    )

    print(result)