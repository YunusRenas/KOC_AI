from datetime import datetime

from psycopg2.extras import Json

from db import get_connection
from external_api_client import ApiFootballClient
from external_api_config import ExternalApiConfig


class ExternalPlayerSquadSyncService:
    """
    Harici futbol API'sinden takım kadrosu verilerini çeker.

    Bu servis:
    - API'den takım kadrosunu alır
    - Oyuncuları external_players tablosuna kaydeder
    - Oyuncu-takım ilişkisini external_player_team_memberships tablosuna kaydeder
    - external_sync_jobs tablosuna işlem kaydı atar
    """

    def __init__(self):
        self.provider_name = ExternalApiConfig.PROVIDER_NAME
        self.client = ApiFootballClient()

    def _create_sync_job(self, cursor, team_id, season):
        cursor.execute(
            """
            INSERT INTO external_sync_jobs (
                provider_name,
                sync_type,
                sync_status,
                target_team_id,
                season,
                started_at
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id;
            """,
            (
                self.provider_name,
                "player_squads",
                "running",
                str(team_id) if team_id else None,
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

    def _resolve_team_id(self, cursor, team_id):
        """
        team_id verilmezse external_teams içinden en son güncellenen takımı seçer.
        Böylece test sırasında elle takım id yazmadan çalışabilir.
        """

        if team_id:
            return str(team_id)

        cursor.execute(
            """
            SELECT external_team_id
            FROM external_teams
            WHERE provider_name = %s
            ORDER BY updated_at DESC
            LIMIT 1;
            """,
            (self.provider_name,)
        )

        row = cursor.fetchone()

        if not row:
            return None

        return str(row[0])

    def _get_team_name_from_db(self, cursor, team_id):
        cursor.execute(
            """
            SELECT team_name
            FROM external_teams
            WHERE provider_name = %s
            AND external_team_id = %s
            LIMIT 1;
            """,
            (
                self.provider_name,
                str(team_id)
            )
        )

        row = cursor.fetchone()

        if not row:
            return None

        return row[0]

    def _normalize_player(self, player_item):
        external_player_id = player_item.get("id")
        player_name = player_item.get("name")

        if external_player_id is None or not player_name:
            return None

        return {
            "provider_name": self.provider_name,
            "external_player_id": str(external_player_id),
            "player_name": player_name,
            "firstname": None,
            "lastname": None,
            "age": player_item.get("age"),
            "birth_date": None,
            "nationality": None,
            "height": None,
            "weight": None,
            "photo_url": player_item.get("photo"),
            "primary_position": player_item.get("position"),
            "raw_data": player_item
        }

    def _upsert_player(self, cursor, normalized_player):
        cursor.execute(
            """
            INSERT INTO external_players (
                provider_name,
                external_player_id,
                player_name,
                firstname,
                lastname,
                age,
                birth_date,
                nationality,
                height,
                weight,
                photo_url,
                primary_position,
                raw_data,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (provider_name, external_player_id)
            DO UPDATE SET
                player_name = EXCLUDED.player_name,
                age = COALESCE(EXCLUDED.age, external_players.age),
                photo_url = COALESCE(EXCLUDED.photo_url, external_players.photo_url),
                primary_position = COALESCE(EXCLUDED.primary_position, external_players.primary_position),
                raw_data = EXCLUDED.raw_data,
                updated_at = CURRENT_TIMESTAMP
            RETURNING
                CASE
                    WHEN xmax = 0 THEN 'inserted'
                    ELSE 'updated'
                END;
            """,
            (
                normalized_player["provider_name"],
                normalized_player["external_player_id"],
                normalized_player["player_name"],
                normalized_player["firstname"],
                normalized_player["lastname"],
                normalized_player["age"],
                normalized_player["birth_date"],
                normalized_player["nationality"],
                normalized_player["height"],
                normalized_player["weight"],
                normalized_player["photo_url"],
                normalized_player["primary_position"],
                Json(normalized_player["raw_data"])
            )
        )

        return cursor.fetchone()[0]

    def _upsert_membership(self, cursor, player_item, team_id, team_name, season):
        external_player_id = player_item.get("id")
        player_name = player_item.get("name")

        if external_player_id is None or not player_name:
            return "skipped"

        cursor.execute(
            """
            INSERT INTO external_player_team_memberships (
                provider_name,
                external_team_id,
                external_player_id,
                player_name,
                team_name,
                season,
                squad_number,
                squad_position,
                raw_data,
                created_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (provider_name, external_team_id, external_player_id, season)
            DO UPDATE SET
                player_name = EXCLUDED.player_name,
                team_name = EXCLUDED.team_name,
                squad_number = EXCLUDED.squad_number,
                squad_position = EXCLUDED.squad_position,
                raw_data = EXCLUDED.raw_data,
                updated_at = CURRENT_TIMESTAMP
            RETURNING
                CASE
                    WHEN xmax = 0 THEN 'inserted'
                    ELSE 'updated'
                END;
            """,
            (
                self.provider_name,
                str(team_id),
                str(external_player_id),
                player_name,
                team_name,
                str(season) if season else None,
                player_item.get("number"),
                player_item.get("position"),
                Json(player_item)
            )
        )

        return cursor.fetchone()[0]

    def sync_team_squad(self, team_id=None, season=None):
        """
        Tek takımın kadrosunu çeker.

        Örnek:
        service.sync_team_squad(team_id="33", season="2024")
        """

        season = season or ExternalApiConfig.DEFAULT_SEASON

        connection = None
        job_id = None

        inserted_count = 0
        updated_count = 0

        try:
            connection = get_connection()
            cursor = connection.cursor()

            resolved_team_id = self._resolve_team_id(
                cursor=cursor,
                team_id=team_id
            )

            if not resolved_team_id:
                return {
                    "ok": False,
                    "error": "Takım bulunamadı. Önce 87. adımda takım senkronizasyonunu çalıştırmalısın."
                }

            team_name = self._get_team_name_from_db(
                cursor=cursor,
                team_id=resolved_team_id
            )

            job_id = self._create_sync_job(
                cursor=cursor,
                team_id=resolved_team_id,
                season=season
            )

            connection.commit()

            api_response = self.client.player_squads(
                team_id=resolved_team_id
            )

            response_items = api_response.get("response", [])

            squad_players = []

            for response_item in response_items:
                team_data = response_item.get("team", {})

                if not team_name:
                    team_name = team_data.get("name")

                players = response_item.get("players", [])

                for player_item in players:
                    squad_players.append(player_item)

                    normalized_player = self._normalize_player(player_item)

                    if normalized_player is None:
                        continue

                    player_result = self._upsert_player(
                        cursor=cursor,
                        normalized_player=normalized_player
                    )

                    membership_result = self._upsert_membership(
                        cursor=cursor,
                        player_item=player_item,
                        team_id=resolved_team_id,
                        team_name=team_name,
                        season=season
                    )

                    if player_result == "inserted":
                        inserted_count += 1
                    elif membership_result == "inserted":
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
                    "team_id": resolved_team_id,
                    "team_name": team_name,
                    "season": season,
                    "player_count": len(squad_players)
                }
            )

            connection.commit()

            return {
                "ok": True,
                "provider_name": self.provider_name,
                "team_id": resolved_team_id,
                "team_name": team_name,
                "season": season,
                "player_count": len(squad_players),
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
                "team_id": str(team_id) if team_id else None,
                "season": season,
                "inserted_count": inserted_count,
                "updated_count": updated_count,
                "error": str(error)
            }

        finally:
            if connection:
                connection.close()


if __name__ == "__main__":
    service = ExternalPlayerSquadSyncService()
    result = service.sync_team_squad()
    print(result)