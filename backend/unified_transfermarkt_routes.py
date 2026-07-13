import os

from fastapi import APIRouter, Query

from db import get_connection
from unified_transfermarkt_import_service import UnifiedTransfermarktImportService


router = APIRouter(
    prefix="/api/v1/unified/transfermarkt",
    tags=["Unified Transfermarkt Kaggle"]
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


def _get_transfermarkt_source(cursor):
    cursor.execute(
        """
        SELECT
            id,
            source_code,
            source_name,
            source_type,
            description,
            is_active,
            created_at,
            updated_at
        FROM unified_data_sources
        WHERE source_code = 'TRANSFERMARKT_KAGGLE'
        LIMIT 1;
        """
    )

    row = cursor.fetchone()

    if not row:
        return None

    return _rows_to_dicts(cursor, [row])[0]


@router.get("/health")
def transfermarkt_health():
    return {
        "ok": True,
        "module": "Transfermarkt Kaggle Import API",
        "message": "Transfermarkt Kaggle endpointleri aktif."
    }


@router.get("/files")
def get_transfermarkt_dataset_files():
    service = UnifiedTransfermarktImportService()

    expected_files = [
        "appearances.csv",
        "club_games.csv",
        "clubs.csv",
        "competitions.csv",
        "countries.csv",
        "game_events.csv",
        "game_lineups.csv",
        "games.csv",
        "national_teams.csv",
        "player_valuations.csv",
        "players.csv",
        "transfers.csv"
    ]

    files = []

    for file_name in expected_files:
        file_path = os.path.join(service.kaggle_dir, file_name)
        exists = os.path.exists(file_path)

        file_info = {
            "file_name": file_name,
            "exists": exists,
            "file_path": file_path,
            "size_bytes": 0
        }

        if exists:
            file_info["size_bytes"] = os.path.getsize(file_path)

        files.append(file_info)

    missing_required = []

    required_files = [
        "competitions.csv",
        "clubs.csv",
        "players.csv",
        "player_valuations.csv",
        "transfers.csv"
    ]

    for file_name in required_files:
        file_path = os.path.join(service.kaggle_dir, file_name)

        if not os.path.exists(file_path):
            missing_required.append(file_name)

    return {
        "ok": len(missing_required) == 0,
        "kaggle_dir": service.kaggle_dir,
        "required_files": required_files,
        "missing_required": missing_required,
        "files": files,
        "message": "Transfermarkt Kaggle dosya kontrolü getirildi."
    }


@router.post("/import")
def import_transfermarkt_kaggle(
    max_rows_per_file: int | None = Query(default=1000, ge=1, le=1000000),
    full_import: bool = Query(default=False)
):
    service = UnifiedTransfermarktImportService()

    final_limit = max_rows_per_file

    if full_import:
        final_limit = None

    result = service.import_transfermarkt_core(
        max_rows_per_file=final_limit
    )

    return {
        "ok": result["ok"],
        "message": "Transfermarkt Kaggle import çalıştırıldı.",
        "used_limit": final_limit,
        "full_import": full_import,
        "result": result
    }


@router.get("/summary")
def get_transfermarkt_summary():
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        source = _get_transfermarkt_source(cursor)

        if not source:
            return {
                "ok": True,
                "source_exists": False,
                "source": None,
                "mapping_counts": {},
                "extra_counts": {},
                "latest_logs": [],
                "message": "Transfermarkt Kaggle kaynağı henüz oluşmamış. Önce import çalıştır."
            }

        source_id = source["id"]

        cursor.execute(
            """
            SELECT
                entity_type,
                COUNT(*) AS count
            FROM unified_external_mappings
            WHERE source_id = %s
            GROUP BY entity_type
            ORDER BY entity_type;
            """,
            (source_id,)
        )

        mapping_rows = cursor.fetchall()

        mapping_counts = {}

        for row in mapping_rows:
            mapping_counts[row[0]] = row[1]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM unified_player_team_history
            WHERE source_id = %s;
            """,
            (source_id,)
        )
        player_team_history_count = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM unified_player_market_values
            WHERE source_id = %s;
            """,
            (source_id,)
        )
        market_value_count = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM unified_player_transfers
            WHERE source_id = %s;
            """,
            (source_id,)
        )
        transfer_count = cursor.fetchone()[0]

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
            ORDER BY started_at DESC
            LIMIT 10;
            """,
            (source_id,)
        )

        latest_logs = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "source_exists": True,
            "source": source,
            "mapping_counts": mapping_counts,
            "extra_counts": {
                "player_team_history_count": player_team_history_count,
                "market_value_count": market_value_count,
                "transfer_count": transfer_count
            },
            "latest_logs": latest_logs,
            "message": "Transfermarkt Kaggle özeti getirildi."
        }

    except Exception as error:
        return {
            "ok": False,
            "source_exists": False,
            "source": None,
            "mapping_counts": {},
            "extra_counts": {},
            "latest_logs": [],
            "message": str(error)
        }

    finally:
        if connection:
            connection.close()


@router.get("/players/sample")
def get_transfermarkt_sample_players(
    limit: int = Query(default=20, ge=1, le=200)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                p.id,
                p.player_name,
                p.date_of_birth,
                p.primary_position,
                p.detailed_position,
                p.height,
                p.preferred_foot,
                nc.country_name AS nationality_country,
                p.data_quality_level,
                m.external_id AS transfermarkt_player_id
            FROM unified_players p
            JOIN unified_external_mappings m
                ON m.unified_entity_id = p.id
                AND m.entity_type = 'player'
            JOIN unified_data_sources ds
                ON ds.id = m.source_id
            LEFT JOIN unified_countries nc
                ON nc.id = p.nationality_country_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY p.player_name
            LIMIT %s;
            """,
            (limit,)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "Transfermarkt örnek oyuncuları getirildi."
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


@router.get("/market-values/sample")
def get_transfermarkt_sample_market_values(
    limit: int = Query(default=20, ge=1, le=200)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                p.player_name,
                mv.market_value,
                mv.currency,
                mv.market_value_date,
                mv.created_at,
                mv.updated_at
            FROM unified_player_market_values mv
            JOIN unified_players p
                ON p.id = mv.player_id
            JOIN unified_data_sources ds
                ON ds.id = mv.source_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY mv.market_value DESC NULLS LAST
            LIMIT %s;
            """,
            (limit,)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "Transfermarkt örnek piyasa değerleri getirildi."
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


@router.get("/transfers/sample")
def get_transfermarkt_sample_transfers(
    limit: int = Query(default=20, ge=1, le=200)
):
    connection = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                p.player_name,
                from_team.team_name AS from_team_name,
                to_team.team_name AS to_team_name,
                tr.transfer_date,
                tr.transfer_fee,
                tr.currency,
                tr.transfer_type,
                tr.created_at,
                tr.updated_at
            FROM unified_player_transfers tr
            JOIN unified_players p
                ON p.id = tr.player_id
            JOIN unified_data_sources ds
                ON ds.id = tr.source_id
            LEFT JOIN unified_teams from_team
                ON from_team.id = tr.from_team_id
            LEFT JOIN unified_teams to_team
                ON to_team.id = tr.to_team_id
            WHERE ds.source_code = 'TRANSFERMARKT_KAGGLE'
            ORDER BY tr.transfer_date DESC NULLS LAST
            LIMIT %s;
            """,
            (limit,)
        )

        data = _rows_to_dicts(cursor, cursor.fetchall())

        return {
            "ok": True,
            "count": len(data),
            "data": data,
            "message": "Transfermarkt örnek transfer kayıtları getirildi."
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