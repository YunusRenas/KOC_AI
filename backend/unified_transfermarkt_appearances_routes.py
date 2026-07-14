from fastapi import APIRouter, Query

from db import get_connection
from unified_transfermarkt_appearances_import_service import UnifiedTransfermarktAppearancesImportService


router = APIRouter(
    prefix="/api/v1/unified/transfermarkt/appearances",
    tags=["Unified Transfermarkt Appearances"]
)


def _to_iso(value):
    if value is None:
        return None

    try:
        return value.isoformat()
    except Exception:
        return str(value)


def _rows_to_dicts(cursor, rows):
    columns = [description[0] for description in cursor.description]
    results = []

    for row in rows:
        item = {}

        for index, column in enumerate(columns):
            value = row[index]

            if column.endswith("_at"):
                value = _to_iso(value)

            item[column] = value

        results.append(item)

    return results


def _get_transfermarkt_source_id(cursor):
    cursor.execute(
        """
        SELECT id
        FROM unified_data_sources
        WHERE source_code = 'TRANSFERMARKT_KAGGLE'
        LIMIT 1;
        """
    )

    row = cursor.fetchone()

    if not row:
        return None

    return row[0]


@router.get("/health")
def transfermarkt_appearances_health():
    return {
        "ok": True,
        "module": "Transfermarkt Appearances API",
        "message": "Transfermarkt appearances performans endpointleri aktif."
    }


@router.post("/import")
def import_transfermarkt_appearances(
    max_rows: int | None = Query(default=5000, ge=1, le=1000000),
    full_import: bool = Query(default=False)
):
    service = UnifiedTransfermarktAppearancesImportService()

    final_limit = max_rows

    if full_import:
        final_limit = None

    result = service.import_appearances_to_season_stats(
        max_rows=final_limit
    )

    return {
        "ok": result["ok"],
        "message": "Transfermarkt appearances import çalıştırıldı.",
        "used_limit": final_limit,
        "full_import": full_import,
        "result": result
    }


@router.get("/summary")
def get_transfermarkt_appearances_summary():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source_id = _get_transfermarkt_source_id(cursor)

        if not source_id:
            return {
                "ok": True,
                "source_exists": False,
                "summary": {},
                "season_distribution": [],
                "competition_distribution": [],
                "latest_logs": [],
                "message": "Transfermarkt kaynağı henüz yok. Önce core import çalıştırılmalı."
            }

        cursor.execute(
            """
            SELECT
                COUNT(*) AS stat_rows,
                COUNT(DISTINCT player_id) AS player_count,
                COUNT(DISTINCT team_id) AS team_count,
                COUNT(DISTINCT competition_id) AS competition_count,
                COALESCE(SUM(appearances), 0) AS total_appearances,
                COALESCE(SUM(minutes_played), 0) AS total_minutes,
                COALESCE(SUM(goals), 0) AS total_goals,
                COALESCE(SUM(assists), 0) AS total_assists,
                COALESCE(SUM(yellow_cards), 0) AS total_yellow_cards,
                COALESCE(SUM(red_cards), 0) AS total_red_cards
            FROM unified_player_season_stats
            WHERE source_id = %s;
            """,
            (source_id,)
        )

        summary = _rows_to_dicts(cursor, [cursor.fetchone()])[0]

        cursor.execute(
            """
            SELECT
                season,
                COUNT(*) AS stat_rows,
                COUNT(DISTINCT player_id) AS player_count,
                COALESCE(SUM(appearances), 0) AS total_appearances,
                COALESCE(SUM(minutes_played), 0) AS total_minutes,
                COALESCE(SUM(goals), 0) AS total_goals,
                COALESCE(SUM(assists), 0) AS total_assists
            FROM unified_player_season_stats
            WHERE source_id = %s
            GROUP BY season
            ORDER BY season DESC
            LIMIT 20;
            """,
            (source_id,)
        )

        season_distribution = _rows_to_dicts(cursor, cursor.fetchall())

        cursor.execute(
            """
            SELECT
                c.competition_name,
                COUNT(*) AS stat_rows,
                COUNT(DISTINCT s.player_id) AS player_count,
                COALESCE(SUM(s.appearances), 0) AS total_appearances,
                COALESCE(SUM(s.minutes_played), 0) AS total_minutes,
                COALESCE(SUM(s.goals), 0) AS total_goals,
                COALESCE(SUM(s.assists), 0) AS total_assists
            FROM unified_player_season_stats s
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            WHERE s.source_id = %s
            GROUP BY c.competition_name
            ORDER BY total_goals DESC, total_minutes DESC
            LIMIT 20;
            """,
            (source_id,)
        )

        competition_distribution = _rows_to_dicts(cursor, cursor.fetchall())

        cursor.execute(
            """
            SELECT
                id,
                import_type,
                status,
                file_name,
                records_found,
                records_inserted,
                records_updated,
                error_message,
                started_at,
                finished_at
            FROM unified_import_logs
            WHERE source_id = %s
            AND import_type = 'TRANSFERMARKT_APPEARANCES_IMPORT'
            ORDER BY started_at DESC
            LIMIT 10;
            """,
            (source_id,)
        )

        latest_logs = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "source_exists": True,
            "summary": summary,
            "season_distribution": season_distribution,
            "competition_distribution": competition_distribution,
            "latest_logs": latest_logs,
            "message": "Transfermarkt appearances performans özeti getirildi."
        }

    except Exception as error:
        return {
            "ok": False,
            "source_exists": False,
            "summary": {},
            "season_distribution": [],
            "competition_distribution": [],
            "latest_logs": [],
            "message": str(error)
        }

    finally:
        if connection:
            connection.close()


@router.get("/top-goals")
def get_top_goal_players(
    limit: int = Query(default=50, ge=1, le=500),
    season: str | None = Query(default=None)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source_id = _get_transfermarkt_source_id(cursor)

        if not source_id:
            return {
                "ok": True,
                "count": 0,
                "data": [],
                "message": "Transfermarkt kaynağı bulunamadı."
            }

        params = [source_id]
        season_filter = ""

        if season:
            season_filter = "AND s.season = %s"
            params.append(season)

        params.append(limit)

        cursor.execute(
            f"""
            SELECT
                p.id AS player_id,
                p.player_name,
                t.team_name,
                c.competition_name,
                s.season,
                s.appearances,
                s.minutes_played,
                s.goals,
                s.assists,
                s.yellow_cards,
                s.red_cards,
                ds.source_code
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            WHERE s.source_id = %s
            {season_filter}
            ORDER BY
                s.goals DESC,
                s.assists DESC,
                s.minutes_played DESC
            LIMIT %s;
            """,
            tuple(params)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "En çok gol atan oyuncular getirildi."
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


@router.get("/top-assists")
def get_top_assist_players(
    limit: int = Query(default=50, ge=1, le=500),
    season: str | None = Query(default=None)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source_id = _get_transfermarkt_source_id(cursor)

        if not source_id:
            return {
                "ok": True,
                "count": 0,
                "data": [],
                "message": "Transfermarkt kaynağı bulunamadı."
            }

        params = [source_id]
        season_filter = ""

        if season:
            season_filter = "AND s.season = %s"
            params.append(season)

        params.append(limit)

        cursor.execute(
            f"""
            SELECT
                p.id AS player_id,
                p.player_name,
                t.team_name,
                c.competition_name,
                s.season,
                s.appearances,
                s.minutes_played,
                s.goals,
                s.assists,
                s.yellow_cards,
                s.red_cards,
                ds.source_code
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            WHERE s.source_id = %s
            {season_filter}
            ORDER BY
                s.assists DESC,
                s.goals DESC,
                s.minutes_played DESC
            LIMIT %s;
            """,
            tuple(params)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "En çok asist yapan oyuncular getirildi."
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


@router.get("/top-minutes")
def get_top_minutes_players(
    limit: int = Query(default=50, ge=1, le=500),
    season: str | None = Query(default=None)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source_id = _get_transfermarkt_source_id(cursor)

        if not source_id:
            return {
                "ok": True,
                "count": 0,
                "data": [],
                "message": "Transfermarkt kaynağı bulunamadı."
            }

        params = [source_id]
        season_filter = ""

        if season:
            season_filter = "AND s.season = %s"
            params.append(season)

        params.append(limit)

        cursor.execute(
            f"""
            SELECT
                p.id AS player_id,
                p.player_name,
                t.team_name,
                c.competition_name,
                s.season,
                s.appearances,
                s.minutes_played,
                s.goals,
                s.assists,
                s.yellow_cards,
                s.red_cards,
                ds.source_code
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            WHERE s.source_id = %s
            {season_filter}
            ORDER BY
                s.minutes_played DESC,
                s.appearances DESC,
                s.goals DESC
            LIMIT %s;
            """,
            tuple(params)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "En çok dakika alan oyuncular getirildi."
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


@router.get("/player/{player_id}")
def get_player_season_stats(
    player_id: int,
    limit: int = Query(default=30, ge=1, le=200)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source_id = _get_transfermarkt_source_id(cursor)

        if not source_id:
            return {
                "ok": True,
                "player_id": player_id,
                "count": 0,
                "data": [],
                "message": "Transfermarkt kaynağı bulunamadı."
            }

        cursor.execute(
            """
            SELECT
                p.id AS player_id,
                p.player_name,
                t.team_name,
                c.competition_name,
                s.season,
                s.appearances,
                s.starts,
                s.minutes_played,
                s.goals,
                s.assists,
                s.yellow_cards,
                s.red_cards,
                ds.source_code,
                s.created_at,
                s.updated_at
            FROM unified_player_season_stats s
            JOIN unified_players p
                ON p.id = s.player_id
            LEFT JOIN unified_teams t
                ON t.id = s.team_id
            LEFT JOIN unified_competitions c
                ON c.id = s.competition_id
            LEFT JOIN unified_data_sources ds
                ON ds.id = s.source_id
            WHERE s.source_id = %s
            AND s.player_id = %s
            ORDER BY
                s.season DESC,
                s.minutes_played DESC
            LIMIT %s;
            """,
            (
                source_id,
                player_id,
                limit
            )
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "player_id": player_id,
            "count": len(data),
            "data": data,
            "message": "Oyuncu sezon performans istatistikleri getirildi."
        }

    except Exception as error:
        return {
            "ok": False,
            "player_id": player_id,
            "count": 0,
            "data": [],
            "message": str(error)
        }

    finally:
        if connection:
            connection.close()