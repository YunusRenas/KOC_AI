"""Taktik motoru için takım verisini veritabanından yükler (rakip analiziyle aynı kaynak)."""

import logging

from db import get_connection
from opponent_play_veri import oyun_verisi
from opponent_routes import takim_analizi
from taktik.sinyaller import TakimVerisi, baski_toplami


log = logging.getLogger(__name__)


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


def lig_baski_tablosu(cur, league_ref):
    """Ligdeki her kulübün baskı toplamı ({club_id: değer}): en çok dakika alan 11 aktif oyuncusu."""

    if not league_ref:
        return {}
    cur.execute(
        """
        WITH s AS (
            SELECT p.current_club_id AS club_id, ps.player_id, ps.minutes, ps.stats,
                   row_number() OVER (PARTITION BY ps.player_id ORDER BY ps.season DESC, (ps.source = 'fotmob') DESC,
                                     ps.minutes DESC NULLS LAST) AS r
            FROM core.player_season_stats ps
            JOIN core.players p ON p.id = ps.player_id AND p.is_active
            JOIN core.clubs cl ON cl.id = p.current_club_id
            WHERE cl.competition_key = %s AND ps.stats IS NOT NULL
        ), t AS (
            SELECT club_id, player_id, stats,
                   row_number() OVER (PARTITION BY club_id ORDER BY minutes DESC NULLS LAST) AS sira
            FROM s WHERE r = 1
        )
        SELECT club_id, player_id, stats FROM t WHERE sira <= 11;
        """,
        (league_ref,),
    )
    kulupler = {}
    for club_id, pid, stats in cur.fetchall():
        kulupler.setdefault(club_id, {})[pid] = stats

    tablo = {kid: baski_toplami([{"player_id": pid} for pid in ist], ist) for kid, ist in kulupler.items()}
    return {kid: d for kid, d in tablo.items() if d is not None}


def lig_baski_degerleri(cur, league_ref, haric_club_id, onbellek=None):
    """(ligdeki DİĞER kulüplerin baskı toplamları, kulübün kendi değeri). onbellek: {lig: tablo}."""

    if onbellek is not None and league_ref in onbellek:
        tablo = onbellek[league_ref]
    else:
        tablo = lig_baski_tablosu(cur, league_ref)
        if onbellek is not None:
            onbellek[league_ref] = tablo
    return [d for kid, d in tablo.items() if kid != haric_club_id], tablo.get(haric_club_id)


def yukle(club_id, son=10, lig_onbellegi=None):
    conn = get_connection()
    try:
        t = takim_analizi(conn, club_id, son)
        maclar, oyuncular, olaylar, sutlar = t["frames"]
        with conn.cursor() as cur:
            ids = {int(x) for x in oyuncular.player_id.dropna()} if not oyuncular.empty else set()
            ist = istatistikler(cur, ids)
            lig, kendi = lig_baski_degerleri(cur, t["club"].get("competition_key"), club_id, lig_onbellegi)
        try:
            # Rakip sayfasıyla aynı hesap, aynı "son N maç"; bozulursa eski sinyallerle devam
            oyun = oyun_verisi(conn, club_id, son, analiz=t)
        except Exception:
            log.exception("oyun yapısı hesaplanamadı (kulüp %s)", club_id)
            oyun = None
    finally:
        conn.close()

    return TakimVerisi(t["club"], t["analysis"], maclar, oyuncular, olaylar, sutlar, t["unavailable"], ist, lig, kendi,
                       oyun)
