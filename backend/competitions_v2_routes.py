from fastapi import APIRouter
from psycopg2.extras import RealDictCursor

from db import get_connection


router = APIRouter(
    prefix="/api/v2/competitions",
    tags=["Ligler (v2)"]
)

BOLGE_SIRASI = ["turkey", "top5", "europe2", "balkans", "south_america"]


@router.get("")
def list_competitions():
    """Takip edilen ligler; arama filtreleri ve lig seçimleri için."""

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT c.key, c.name, c.country, c.tier, c.region, c.data_level,
                       count(p.id) FILTER (WHERE p.is_active) AS active_players
                FROM core.competitions c
                LEFT JOIN core.clubs cl ON cl.competition_key = c.key
                LEFT JOIN core.players p ON p.current_club_id = cl.id
                WHERE c.active
                GROUP BY c.key
                ORDER BY array_position(%s::text[], c.region), c.tier, c.country;
                """,
                (BOLGE_SIRASI,),
            )
            ligler = cur.fetchall()
    finally:
        conn.close()

    return {"ok": True, "competitions": ligler}
