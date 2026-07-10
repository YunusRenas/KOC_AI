from db import get_connection


class SportmonksCacheQueryService:
    def get_leagues(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    external_league_id,
                    league_name,
                    league_type,
                    country_id,
                    country_name,
                    logo_url,
                    last_synced_at
                FROM sportmonks_cached_leagues
                ORDER BY league_name
                LIMIT %s;
                """,
                (limit,)
            )

            rows = cursor.fetchall()

            leagues = []

            for row in rows:
                leagues.append({
                    "external_league_id": row[0],
                    "league_name": row[1],
                    "league_type": row[2],
                    "country_id": row[3],
                    "country_name": row[4],
                    "logo_url": row[5],
                    "last_synced_at": row[6].isoformat() if row[6] else None
                })

            return {
                "ok": True,
                "count": len(leagues),
                "data": leagues,
                "message": "Lig cache verileri getirildi."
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

    def get_teams(self, limit=50):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    external_team_id,
                    team_name,
                    short_code,
                    country_id,
                    country_name,
                    founded_year,
                    logo_url,
                    venue_id,
                    last_synced_at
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
                    "team_name": row[1],
                    "short_code": row[2],
                    "country_id": row[3],
                    "country_name": row[4],
                    "founded_year": row[5],
                    "logo_url": row[6],
                    "venue_id": row[7],
                    "last_synced_at": row[8].isoformat() if row[8] else None
                })

            return {
                "ok": True,
                "count": len(teams),
                "data": teams,
                "message": "Takım cache verileri getirildi."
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

    def search_teams(self, keyword, limit=20):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            search_value = f"%{keyword}%"

            cursor.execute(
                """
                SELECT
                    external_team_id,
                    team_name,
                    short_code,
                    country_id,
                    country_name,
                    founded_year,
                    logo_url,
                    venue_id,
                    last_synced_at
                FROM sportmonks_cached_teams
                WHERE LOWER(team_name) LIKE LOWER(%s)
                ORDER BY team_name
                LIMIT %s;
                """,
                (search_value, limit)
            )

            rows = cursor.fetchall()

            teams = []

            for row in rows:
                teams.append({
                    "external_team_id": row[0],
                    "team_name": row[1],
                    "short_code": row[2],
                    "country_id": row[3],
                    "country_name": row[4],
                    "founded_year": row[5],
                    "logo_url": row[6],
                    "venue_id": row[7],
                    "last_synced_at": row[8].isoformat() if row[8] else None
                })

            return {
                "ok": True,
                "count": len(teams),
                "data": teams,
                "message": "Takım arama sonucu getirildi."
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

    def get_sync_logs(self, limit=20):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    sync_type,
                    provider_name,
                    status,
                    records_found,
                    records_inserted_or_updated,
                    error_message,
                    started_at,
                    finished_at
                FROM sportmonks_cache_sync_logs
                ORDER BY id DESC
                LIMIT %s;
                """,
                (limit,)
            )

            rows = cursor.fetchall()

            logs = []

            for row in rows:
                logs.append({
                    "sync_type": row[0],
                    "provider_name": row[1],
                    "status": row[2],
                    "records_found": row[3],
                    "records_inserted_or_updated": row[4],
                    "error_message": row[5],
                    "started_at": row[6].isoformat() if row[6] else None,
                    "finished_at": row[7].isoformat() if row[7] else None
                })

            return {
                "ok": True,
                "count": len(logs),
                "data": logs,
                "message": "Sync logları getirildi."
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

    def get_cache_summary(self):
        connection = None

        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_leagues;")
            league_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM sportmonks_cached_teams;")
            team_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM sportmonks_cache_sync_logs;")
            log_count = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT MAX(last_synced_at)
                FROM sportmonks_cached_leagues;
                """
            )
            last_league_sync = cursor.fetchone()[0]

            cursor.execute(
                """
                SELECT MAX(last_synced_at)
                FROM sportmonks_cached_teams;
                """
            )
            last_team_sync = cursor.fetchone()[0]

            return {
                "ok": True,
                "summary": {
                    "league_count": league_count,
                    "team_count": team_count,
                    "sync_log_count": log_count,
                    "last_league_sync": last_league_sync.isoformat() if last_league_sync else None,
                    "last_team_sync": last_team_sync.isoformat() if last_team_sync else None
                },
                "message": "Sportmonks cache özeti getirildi."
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