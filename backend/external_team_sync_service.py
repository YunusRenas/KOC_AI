from datetime import datetime

from psycopg2.extras import Json

from db import get_connection
from external_api_client import ApiFootballClient
from external_api_config import ExternalApiConfig


class ExternalTeamSyncService:
    """
    Harici futbol API'sinden takım verilerini çeker
    ve external_teams tablosuna kaydeder.

    Bu servis:
    - API'den takım verisi çeker
    - Gelen veriyi normalize eder
    - PostgreSQL'e upsert eder
    - external_sync_jobs tablosuna işlem kaydı atar
    """

    def __init__(self):
        self.provider_name = ExternalApiConfig.PROVIDER_NAME
        self.client = ApiFootballClient()

    def _create_sync_job(self, cursor, league_id, season, country, search):
        cursor.execute(
            """
            INSERT INTO external_sync_jobs (
                provider_name,
                sync_type,
                sync_status,
                target_league_id,
                season,
                started_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id;
            """,
            (
                self.provider_name,
                "teams",
                "running",
                str(league_id) if league_id else None,
                str(season) if season else None,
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

    def _normalize_team(self, team_item):
        team = team_item.get("team", {})
        venue = team_item.get("venue", {})

        external_team_id = team.get("id")
        team_name = team.get("name")

        if external_team_id is None or not team_name:
            return None

        return {
            "provider_name": self.provider_name,
            "external_team_id": str(external_team_id),
            "team_name": team_name,
            "country": team.get("country"),
            "city": venue.get("city"),
            "founded_year": team.get("founded"),
            "venue_name": venue.get("name"),
            "logo_url": team.get("logo"),
            "raw_data": team_item
        }

    def _upsert_team(self, cursor, normalized_team):
        cursor.execute(
            """
            INSERT INTO external_teams (
                provider_name,
                external_team_id,
                team_name,
                country,
                city,
                founded_year,
                venue_name,
                logo_url,
                raw_data,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (provider_name, external_team_id)
            DO UPDATE SET
                team_name = EXCLUDED.team_name,
                country = EXCLUDED.country,
                city = EXCLUDED.city,
                founded_year = EXCLUDED.founded_year,
                venue_name = EXCLUDED.venue_name,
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
                normalized_team["provider_name"],
                normalized_team["external_team_id"],
                normalized_team["team_name"],
                normalized_team["country"],
                normalized_team["city"],
                normalized_team["founded_year"],
                normalized_team["venue_name"],
                normalized_team["logo_url"],
                Json(normalized_team["raw_data"])
            )
        )

        result = cursor.fetchone()[0]
        return result

    def sync_teams(self, league_id=None, season=None, country=None, search=None):
        """
        Takımları API'den çeker ve external_teams tablosuna kaydeder.

        Örnek:
        service.sync_teams(league_id="39", season="2024")
        """

        league_id = league_id or ExternalApiConfig.DEFAULT_LEAGUE_ID
        season = season or ExternalApiConfig.DEFAULT_SEASON

        connection = None
        job_id = None

        inserted_count = 0
        updated_count = 0

        try:
            connection = get_connection()
            cursor = connection.cursor()

            job_id = self._create_sync_job(
                cursor=cursor,
                league_id=league_id,
                season=season,
                country=country,
                search=search
            )

            connection.commit()

            api_response = self.client.teams(
                league_id=league_id,
                season=season,
                country=country,
                search=search
            )

            teams = api_response.get("response", [])

            for team_item in teams:
                normalized_team = self._normalize_team(team_item)

                if normalized_team is None:
                    continue

                result = self._upsert_team(
                    cursor=cursor,
                    normalized_team=normalized_team
                )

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
                    "league_id": league_id,
                    "season": season,
                    "country": country,
                    "search": search,
                    "result_count": len(teams)
                }
            )

            connection.commit()

            return {
                "ok": True,
                "provider_name": self.provider_name,
                "league_id": league_id,
                "season": season,
                "country": country,
                "search": search,
                "api_result_count": len(teams),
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
                "league_id": league_id,
                "season": season,
                "country": country,
                "search": search,
                "inserted_count": inserted_count,
                "updated_count": updated_count,
                "error": str(error)
            }

        finally:
            if connection:
                connection.close()


if __name__ == "__main__":
    service = ExternalTeamSyncService()

    result = service.sync_teams(
        league_id=ExternalApiConfig.DEFAULT_LEAGUE_ID,
        season=ExternalApiConfig.DEFAULT_SEASON
    )

    print(result)