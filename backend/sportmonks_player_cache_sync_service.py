import json
from datetime import datetime

from db import get_connection
from providers.sportmonks_provider import SportmonksFootballProvider


class SportmonksPlayerCacheSyncService:
    def __init__(self):
        self.provider = SportmonksFootballProvider()

    def _safe_json(self, value):
        return json.dumps(value, ensure_ascii=False)

    def _to_str(self, value):
        if value is None:
            return None

        return str(value)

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

    def get_cached_teams(self, cursor, limit=5):
        cursor.execute(
            """
            SELECT
                external_team_id,
                team_name
            FROM sportmonks_cached_teams
            ORDER BY team_name
            LIMIT %s;
            """,
            (limit,)
        )

        rows = cursor.fetchall()

        teams = []

        for row in rows:
            teams.append({
                "external_team_id": row[0],
                "team_name": row[1]
            })

        return teams

    def _extract_player_data(self, squad_item):
        player = squad_item.get("player")

        if isinstance(player, dict):
            return player

        player_id = squad_item.get("player_id")

        if player_id is None:
            return None

        return {
            "id": player_id,
            "position_id": squad_item.get("position_id"),
            "detailed_position_id": squad_item.get("detailed_position_id")
        }

    def _save_player(self, cursor, squad_item):
        player = self._extract_player_data(squad_item)

        if not player:
            return False

        external_player_id = player.get("id")

        if external_player_id is None:
            return False

        player_name = (
            player.get("name")
            or player.get("display_name")
            or player.get("common_name")
        )

        display_name = player.get("display_name")
        common_name = player.get("common_name")
        firstname = player.get("firstname")
        lastname = player.get("lastname")

        country_id = player.get("country_id")
        nationality_id = player.get("nationality_id")
        date_of_birth = player.get("date_of_birth")
        gender = player.get("gender")
        height = player.get("height")
        weight = player.get("weight")
        image_url = player.get("image_path")

        position_id = player.get("position_id") or squad_item.get("position_id")
        detailed_position_id = player.get("detailed_position_id") or squad_item.get("detailed_position_id")

        cursor.execute(
            """
            INSERT INTO sportmonks_cached_players (
                provider_name,
                external_player_id,
                player_name,
                display_name,
                common_name,
                firstname,
                lastname,
                country_id,
                nationality_id,
                date_of_birth,
                gender,
                height,
                weight,
                image_url,
                position_id,
                detailed_position_id,
                raw_data,
                last_synced_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
            ON CONFLICT (provider_name, external_player_id)
            DO UPDATE SET
                player_name = EXCLUDED.player_name,
                display_name = EXCLUDED.display_name,
                common_name = EXCLUDED.common_name,
                firstname = EXCLUDED.firstname,
                lastname = EXCLUDED.lastname,
                country_id = EXCLUDED.country_id,
                nationality_id = EXCLUDED.nationality_id,
                date_of_birth = EXCLUDED.date_of_birth,
                gender = EXCLUDED.gender,
                height = EXCLUDED.height,
                weight = EXCLUDED.weight,
                image_url = EXCLUDED.image_url,
                position_id = EXCLUDED.position_id,
                detailed_position_id = EXCLUDED.detailed_position_id,
                raw_data = EXCLUDED.raw_data,
                last_synced_at = EXCLUDED.last_synced_at,
                updated_at = EXCLUDED.updated_at;
            """,
            (
                "SPORTMONKS",
                self._to_str(external_player_id),
                player_name,
                display_name,
                common_name,
                firstname,
                lastname,
                self._to_str(country_id),
                self._to_str(nationality_id),
                self._to_str(date_of_birth),
                self._to_str(gender),
                self._to_str(height),
                self._to_str(weight),
                image_url,
                self._to_str(position_id),
                self._to_str(detailed_position_id),
                self._safe_json(player),
                datetime.now(),
                datetime.now()
            )
        )

        return True

    def _save_squad(self, cursor, squad_item):
        external_squad_id = squad_item.get("id")
        external_team_id = squad_item.get("team_id")
        external_player_id = squad_item.get("player_id")

        if external_squad_id is None:
            return False

        if external_team_id is None:
            return False

        if external_player_id is None:
            return False

        transfer_id = squad_item.get("transfer_id")
        position_id = squad_item.get("position_id")
        detailed_position_id = squad_item.get("detailed_position_id")
        start_date = squad_item.get("start")
        end_date = squad_item.get("end")
        captain = squad_item.get("captain")
        jersey_number = squad_item.get("jersey_number")

        cursor.execute(
            """
            INSERT INTO sportmonks_cached_squads (
                provider_name,
                external_squad_id,
                external_team_id,
                external_player_id,
                transfer_id,
                position_id,
                detailed_position_id,
                start_date,
                end_date,
                captain,
                jersey_number,
                raw_data,
                last_synced_at,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
            ON CONFLICT (provider_name, external_squad_id)
            DO UPDATE SET
                external_team_id = EXCLUDED.external_team_id,
                external_player_id = EXCLUDED.external_player_id,
                transfer_id = EXCLUDED.transfer_id,
                position_id = EXCLUDED.position_id,
                detailed_position_id = EXCLUDED.detailed_position_id,
                start_date = EXCLUDED.start_date,
                end_date = EXCLUDED.end_date,
                captain = EXCLUDED.captain,
                jersey_number = EXCLUDED.jersey_number,
                raw_data = EXCLUDED.raw_data,
                last_synced_at = EXCLUDED.last_synced_at,
                updated_at = EXCLUDED.updated_at;
            """,
            (
                "SPORTMONKS",
                self._to_str(external_squad_id),
                self._to_str(external_team_id),
                self._to_str(external_player_id),
                self._to_str(transfer_id),
                self._to_str(position_id),
                self._to_str(detailed_position_id),
                self._to_str(start_date),
                self._to_str(end_date),
                captain,
                self._to_str(jersey_number),
                self._safe_json(squad_item),
                datetime.now(),
                datetime.now()
            )
        )

        return True

    def sync_cached_teams_squads(self, team_limit=5):
        connection = None
        log_id = None

        try:
            if not self.provider.is_configured():
                return {
                    "ok": False,
                    "teams_checked": 0,
                    "squads_saved": 0,
                    "players_saved": 0,
                    "message": "Sportmonks token yok."
                }

            connection = get_connection()
            cursor = connection.cursor()

            log_id = self._start_log(cursor, "SPORTMONKS_SQUADS_PLAYERS")
            connection.commit()

            teams = self.get_cached_teams(cursor, limit=team_limit)

            if not teams:
                self._finish_log(
                    cursor=cursor,
                    log_id=log_id,
                    status="FAILED",
                    records_found=0,
                    records_inserted_or_updated=0,
                    error_message="Cache içinde takım bulunamadı."
                )
                connection.commit()

                return {
                    "ok": False,
                    "teams_checked": 0,
                    "squads_saved": 0,
                    "players_saved": 0,
                    "message": "Cache içinde takım bulunamadı. Önce takım cache sync çalıştır."
                }

            total_records_found = 0
            squads_saved = 0
            players_saved = 0
            errors = []

            for team in teams:
                team_id = team["external_team_id"]
                team_name = team["team_name"]

                print(f"Takım kadrosu çekiliyor: {team_name} / {team_id}")

                result = self.provider.get_raw(
                    endpoint=f"/squads/teams/{team_id}",
                    params={
                        "include": "player"
                    }
                )

                if not result["ok"]:
                    errors.append(f"{team_name}: {result['error']}")
                    continue

                squad_records = result["data"]
                total_records_found += len(squad_records)

                for squad_item in squad_records:
                    squad_saved = self._save_squad(cursor, squad_item)

                    if squad_saved:
                        squads_saved += 1

                    player_saved = self._save_player(cursor, squad_item)

                    if player_saved:
                        players_saved += 1

            status = "SUCCESS"

            if errors and (squads_saved > 0 or players_saved > 0):
                status = "PARTIAL_SUCCESS"

            if errors and squads_saved == 0 and players_saved == 0:
                status = "FAILED"

            error_message = None

            if errors:
                error_message = " | ".join(errors[:5])

            self._finish_log(
                cursor=cursor,
                log_id=log_id,
                status=status,
                records_found=total_records_found,
                records_inserted_or_updated=squads_saved + players_saved,
                error_message=error_message
            )

            connection.commit()

            return {
                "ok": status in ["SUCCESS", "PARTIAL_SUCCESS"],
                "teams_checked": len(teams),
                "records_found": total_records_found,
                "squads_saved": squads_saved,
                "players_saved": players_saved,
                "errors": errors,
                "message": "Sportmonks oyuncu/kadro verisi cache sistemine yazıldı."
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
                "teams_checked": 0,
                "squads_saved": 0,
                "players_saved": 0,
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()