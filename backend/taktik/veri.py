"""Taktik motoru için takım verisini veritabanından yükler (rakip analiziyle aynı kaynak)."""

from db import get_connection
from opponent_routes import takim_analizi
from taktik.sinyaller import TakimVerisi, baski_toplami


def istatistikler(cur, player_ids):
    """Oyuncu başına en güncel sezonun (eşitse en çok dakikalı) sezon istatistikleri."""

    if not player_ids:
        return {}
    cur.execute(
        """
        SELECT DISTINCT ON (player_id) player_id, stats FROM core.player_season_stats
        WHERE player_id = ANY(%s) AND stats IS NOT NULL
        ORDER BY player_id, season DESC, (source = 'fotmob') DESC, minutes DESC NULLS LAST;
        """,
        (list(player_ids),),
    )
    return {r[0]: r[1] for r in cur.fetchall()}


def lig_baski_degerleri(cur, league_ref, haric_club_id):
    """Ligdeki diğer kulüplerin baskı toplamı: her kulübün en çok dakika alan 11 aktif oyuncusu."""

    if not league_ref:
        return []
    cur.execute(
        """
        WITH s AS (
            SELECT p.current_club_id AS club_id, ps.player_id, ps.minutes, ps.stats,
                   row_number() OVER (PARTITION BY ps.player_id ORDER BY ps.season DESC, (ps.source = 'fotmob') DESC,
                                     ps.minutes DESC NULLS LAST) AS r
            FROM core.player_season_stats ps
            JOIN core.players p ON p.id = ps.player_id AND p.is_active
            JOIN core.clubs cl ON cl.id = p.current_club_id
            WHERE cl.competition_key = %s AND cl.id <> %s AND ps.stats IS NOT NULL
        ), t AS (
            SELECT club_id, player_id, stats,
                   row_number() OVER (PARTITION BY club_id ORDER BY minutes DESC NULLS LAST) AS sira
            FROM s WHERE r = 1
        )
        SELECT club_id, player_id, stats FROM t WHERE sira <= 11;
        """,
        (league_ref, haric_club_id),
    )
    kulupler = {}
    for club_id, pid, stats in cur.fetchall():
        kulupler.setdefault(club_id, {})[pid] = stats

    degerler = [baski_toplami([{"player_id": pid} for pid in ist], ist) for ist in kulupler.values()]
    return [d for d in degerler if d is not None]


def yukle(club_id, son=10):
    conn = get_connection()
    try:
        t = takim_analizi(conn, club_id, son)
        maclar, oyuncular, olaylar, sutlar = t["frames"]
        with conn.cursor() as cur:
            ids = {int(x) for x in oyuncular.player_id.dropna()} if not oyuncular.empty else set()
            ist = istatistikler(cur, ids)
            lig = lig_baski_degerleri(cur, t["club"].get("competition_key"), club_id)
    finally:
        conn.close()

    return TakimVerisi(t["club"], t["analysis"], maclar, oyuncular, olaylar, sutlar, t["unavailable"], ist, lig)
