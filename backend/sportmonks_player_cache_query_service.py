from db import get_connection


class SportmonksPlayerCacheQueryService:
    def get_player_cache_summary(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_players;")
            player_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_squads;")
            squad_count = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT COUNT(DISTINCT external_team_id)
                FROM sportmonks_cached_squads;
                """
            )
            team_count_with_squad = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT MAX(last_synced_at)
                FROM sportmonks_cached_players;
                """
            )
            last_player_sync = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT MAX(last_synced_at)
                FROM sportmonks_cached_squads;
                """
            )
            last_squad_sync = cursor.fetchone()[0]

            return {
                "ok": True,
                "summary": {
                    "player_count": player_count,
                    "squad_count": squad_count,
                    "team_count_with_squad": team_count_with_squad,
                    "last_player_sync": last_player_sync.isoformat() if last_player_sync else None,
                    "last_squad_sync": last_squad_sync.isoformat() if last_squad_sync else None
                },
                "message": "Sportmonks oyuncu/kadro cache özeti getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "summary": {},
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()

    def get_players(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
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
                    last_synced_at
                FROM sportmonks_cached_players
                ORDER BY player_name NULLS LAST, external_player_id
                LIMIT %s;
                """,
                (limit,)
            )

            rows = cursor.fetchall()

            players = []

            for row in rows:
                players.append({
                    "external_player_id": row[0],
                    "player_name": row[1],
                    "display_name": row[2],
                    "common_name": row[3],
                    "firstname": row[4],
                    "lastname": row[5],
                    "country_id": row[6],
                    "nationality_id": row[7],
                    "date_of_birth": row[8],
                    "gender": row[9],
                    "height": row[10],
                    "weight": row[11],
                    "image_url": row[12],
                    "position_id": row[13],
                    "detailed_position_id": row[14],
                    "last_synced_at": row[15].isoformat() if row[15] else None
                })

            return {
                "ok": True,
                "count": len(players),
                "data": players,
                "message": "Oyuncu cache verileri getirildi."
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

    def search_players(self, keyword, limit=30):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            cursor.execute(
                """
                SELECT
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
                    last_synced_at
                FROM sportmonks_cached_players
                WHERE
                    LOWER(COALESCE(player_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(display_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(common_name, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(firstname, '')) LIKE LOWER(%s)
                    OR LOWER(COALESCE(lastname, '')) LIKE LOWER(%s)
                ORDER BY player_name NULLS LAST, external_player_id
                LIMIT %s;
                """,
                (
                    search_value,
                    search_value,
                    search_value,
                    search_value,
                    search_value,
                    limit
                )
            )

            rows = cursor.fetchall()

            players = []

            for row in rows:
                players.append({
                    "external_player_id": row[0],
                    "player_name": row[1],
                    "display_name": row[2],
                    "common_name": row[3],
                    "firstname": row[4],
                    "lastname": row[5],
                    "country_id": row[6],
                    "nationality_id": row[7],
                    "date_of_birth": row[8],
                    "gender": row[9],
                    "height": row[10],
                    "weight": row[11],
                    "image_url": row[12],
                    "position_id": row[13],
                    "detailed_position_id": row[14],
                    "last_synced_at": row[15].isoformat() if row[15] else None
                })

            return {
                "ok": True,
                "count": len(players),
                "data": players,
                "message": "Oyuncu arama sonucu getirildi."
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

    def get_squads(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    s.external_squad_id,
                    s.external_team_id,
                    t.team_name,
                    s.external_player_id,
                    p.player_name,
                    p.display_name,
                    p.common_name,
                    s.position_id,
                    s.detailed_position_id,
                    s.jersey_number,
                    s.captain,
                    s.start_date,
                    s.end_date,
                    s.last_synced_at
                FROM sportmonks_cached_squads s
                LEFT JOIN sportmonks_cached_teams t
                    ON t.provider_name = s.provider_name
                    AND t.external_team_id = s.external_team_id
                LEFT JOIN sportmonks_cached_players p
                    ON p.provider_name = s.provider_name
                    AND p.external_player_id = s.external_player_id
                ORDER BY t.team_name NULLS LAST, p.player_name NULLS LAST
                LIMIT %s;
                """,
                (limit,)
            )

            rows = cursor.fetchall()

            squads = []

            for row in rows:
                squads.append({
                    "external_squad_id": row[0],
                    "external_team_id": row[1],
                    "team_name": row[2],
                    "external_player_id": row[3],
                    "player_name": row[4],
                    "display_name": row[5],
                    "common_name": row[6],
                    "position_id": row[7],
                    "detailed_position_id": row[8],
                    "jersey_number": row[9],
                    "captain": row[10],
                    "start_date": row[11],
                    "end_date": row[12],
                    "last_synced_at": row[13].isoformat() if row[13] else None
                })

            return {
                "ok": True,
                "count": len(squads),
                "data": squads,
                "message": "Kadro cache verileri getirildi."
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

    def get_team_squad_by_team_id(self, external_team_id, limit=100):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    s.external_squad_id,
                    s.external_team_id,
                    t.team_name,
                    s.external_player_id,
                    p.player_name,
                    p.display_name,
                    p.common_name,
                    s.position_id,
                    s.detailed_position_id,
                    s.jersey_number,
                    s.captain,
                    s.start_date,
                    s.end_date,
                    s.last_synced_at
                FROM sportmonks_cached_squads s
                LEFT JOIN sportmonks_cached_teams t
                    ON t.provider_name = s.provider_name
                    AND t.external_team_id = s.external_team_id
                LEFT JOIN sportmonks_cached_players p
                    ON p.provider_name = s.provider_name
                    AND p.external_player_id = s.external_player_id
                WHERE s.external_team_id = %s
                ORDER BY p.player_name NULLS LAST, s.jersey_number
                LIMIT %s;
                """,
                (
                    str(external_team_id),
                    limit
                )
            )

            rows = cursor.fetchall()

            squad = []

            for row in rows:
                squad.append({
                    "external_squad_id": row[0],
                    "external_team_id": row[1],
                    "team_name": row[2],
                    "external_player_id": row[3],
                    "player_name": row[4],
                    "display_name": row[5],
                    "common_name": row[6],
                    "position_id": row[7],
                    "detailed_position_id": row[8],
                    "jersey_number": row[9],
                    "captain": row[10],
                    "start_date": row[11],
                    "end_date": row[12],
                    "last_synced_at": row[13].isoformat() if row[13] else None
                })

            return {
                "ok": True,
                "count": len(squad),
                "data": squad,
                "message": "Takım kadrosu getirildi."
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

    def get_player_detail(self, external_player_id):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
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
                    last_synced_at
                FROM sportmonks_cached_players
                WHERE external_player_id = %s
                LIMIT 1;
                """,
                (str(external_player_id),)
            )

            player_row = cursor.fetchone()

            if not player_row:
                return {
                    "ok": False,
                    "player": None,
                    "squads": [],
                    "message": "Oyuncu bulunamadı."
                }

            player = {
                "external_player_id": player_row[0],
                "player_name": player_row[1],
                "display_name": player_row[2],
                "common_name": player_row[3],
                "firstname": player_row[4],
                "lastname": player_row[5],
                "country_id": player_row[6],
                "nationality_id": player_row[7],
                "date_of_birth": player_row[8],
                "gender": player_row[9],
                "height": player_row[10],
                "weight": player_row[11],
                "image_url": player_row[12],
                "position_id": player_row[13],
                "detailed_position_id": player_row[14],
                "last_synced_at": player_row[15].isoformat() if player_row[15] else None
            }

            cursor.execute(
                """
                SELECT
                    s.external_squad_id,
                    s.external_team_id,
                    t.team_name,
                    s.position_id,
                    s.detailed_position_id,
                    s.jersey_number,
                    s.captain,
                    s.start_date,
                    s.end_date
                FROM sportmonks_cached_squads s
                LEFT JOIN sportmonks_cached_teams t
                    ON t.provider_name = s.provider_name
                    AND t.external_team_id = s.external_team_id
                WHERE s.external_player_id = %s
                ORDER BY s.start_date DESC NULLS LAST;
                """,
                (str(external_player_id),)
            )

            squad_rows = cursor.fetchall()

            squads = []

            for row in squad_rows:
                squads.append({
                    "external_squad_id": row[0],
                    "external_team_id": row[1],
                    "team_name": row[2],
                    "position_id": row[3],
                    "detailed_position_id": row[4],
                    "jersey_number": row[5],
                    "captain": row[6],
                    "start_date": row[7],
                    "end_date": row[8]
                })

            return {
                "ok": True,
                "player": player,
                "squads": squads,
                "message": "Oyuncu detayı getirildi."
            }

        except Exception as error:
            return {
                "ok": False,
                "player": None,
                "squads": [],
                "message": str(error)
            }

        finally:
            if connection:
                connection.close()