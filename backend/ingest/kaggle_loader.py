"""Kaggle Transfermarkt geçmişini core oyuncularına yükler.

Kullanım:  python -m ingest.kaggle_loader

Sadece core.players'ta tm_id'si olan (güncel kadrolarda görünen) oyuncular için:
  - piyasa değeri geçmişi      → core.player_market_values
  - transfer geçmişi           → core.player_transfers
  - sezon özetleri (maç, dakika, gol, asist, kart; per-90 ile)
                               → core.player_season_stats (source = 'kaggle_tm')

Sezon: Kaggle'ın Transfermarkt sezon kimliği X, "X/X+1" olarak yazılır. Takvim yılında
oynanan liglerde (Brezilya, Arjantin vb.) bu, X+1 takvim sezonuna karşılık gelir.

Kaynak başına oyuncu verisi silinip yeniden yazılır; tekrar çalıştırmak güvenlidir.
"""

import json

import duckdb
import pandas as pd
from psycopg2.extras import execute_values

from db import get_connection
from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR
from ingest.runs import ingest_run


KAYNAK = "kaggle_tm"
P = PARQUET_DIR / "kaggle_tm"


def _pq(tablo):
    return (P / f"{tablo}.parquet").as_posix()


def _none(deger):
    return None if pd.isna(deger) else (deger.item() if hasattr(deger, "item") else deger)


def sezon_ozetleri(con):
    """Oyuncu × sezon × yarışma özetleri (DuckDB, Parquet üzerinde)."""

    return con.execute(
        f"""
        SELECT a.player_id, g.season, a.competition_id,
               count(*)              AS appearances,
               sum(a.minutes_played) AS minutes,
               sum(a.goals)          AS goals,
               sum(a.assists)        AS assists,
               sum(a.yellow_cards)   AS yellow_cards,
               sum(a.red_cards)      AS red_cards
        FROM '{_pq("appearances")}' a
        JOIN '{_pq("games")}' g USING (game_id)
        WHERE a.player_id IN (SELECT tm_id FROM hedef)
        GROUP BY ALL
        """
    ).df()


def ozet_istatistik_json(satir):
    dakika = satir["minutes"] or 0
    stats = {"appearances": {"value": float(satir["appearances"]), "per90": None}}

    for alan in ("goals", "assists", "yellow_cards", "red_cards"):
        deger = float(satir[alan] or 0)
        stats[alan] = {"value": deger, "per90": round(deger * 90 / dakika, 3) if dakika else None}

    return stats


def calistir():
    lig_anahtari = {lg.tm_code: lg.key for lg in LEAGUES if lg.tm_code}
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT tm_id, id FROM core.players WHERE tm_id IS NOT NULL;")
            oyuncu = dict(cur.fetchall())

        if not oyuncu:
            print("core.players boş; önce kadrolar yüklenmeli.")
            return

        con = duckdb.connect()
        con.register("hedef", pd.DataFrame({"tm_id": list(oyuncu)}))

        with ingest_run("loader", "kaggle_history", "core") as run, conn.cursor() as cur:
            pidler = list(oyuncu.values())

            # --- piyasa değerleri
            degerler = con.execute(
                f"SELECT player_id, date, market_value_in_eur, current_club_name "
                f"FROM '{_pq('player_valuations')}' "
                f"WHERE player_id IN (SELECT tm_id FROM hedef) AND market_value_in_eur IS NOT NULL"
            ).df()
            cur.execute("DELETE FROM core.player_market_values WHERE source = %s AND player_id = ANY(%s);",
                        (KAYNAK, pidler))
            execute_values(
                cur,
                "INSERT INTO core.player_market_values (player_id, date, value_eur, club_name, source) "
                "VALUES %s ON CONFLICT DO NOTHING",
                [(oyuncu[int(r.player_id)], r.date, int(r.market_value_in_eur), _none(r.current_club_name), KAYNAK)
                 for r in degerler.itertuples()],
                page_size=5000,
            )

            # --- transferler
            transferler = con.execute(
                f"SELECT * FROM '{_pq('transfers')}' WHERE player_id IN (SELECT tm_id FROM hedef)"
            ).df()
            cur.execute("DELETE FROM core.player_transfers WHERE source = %s AND player_id = ANY(%s);",
                        (KAYNAK, pidler))
            execute_values(
                cur,
                """
                INSERT INTO core.player_transfers
                    (player_id, date, season, from_club_name, to_club_name, from_club_tm_id,
                     to_club_tm_id, fee_eur, market_value_eur, source)
                VALUES %s
                """,
                [(oyuncu[int(r.player_id)], _none(r.transfer_date), _none(r.transfer_season),
                  _none(r.from_club_name), _none(r.to_club_name), _none(r.from_club_id), _none(r.to_club_id),
                  None if pd.isna(r.transfer_fee) else int(r.transfer_fee),
                  None if pd.isna(r.market_value_in_eur) else int(r.market_value_in_eur), KAYNAK)
                 for r in transferler.itertuples()],
                page_size=5000,
            )

            # --- sezon özetleri
            ozet = sezon_ozetleri(con)
            cur.execute("DELETE FROM core.player_season_stats WHERE source = %s AND player_id = ANY(%s);",
                        (KAYNAK, pidler))
            execute_values(
                cur,
                """
                INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats)
                VALUES %s
                """,
                [(oyuncu[int(r["player_id"])], KAYNAK,
                  lig_anahtari.get(r["competition_id"], f"tm:{r['competition_id']}"),
                  f"{int(r['season'])}/{int(r['season']) + 1}", int(r["minutes"] or 0),
                  json.dumps(ozet_istatistik_json(r)))
                 for _, r in ozet.iterrows()],
                page_size=5000,
            )

            run.ok(len(degerler) + len(transferler) + len(ozet))

        conn.commit()
        print(f"{len(oyuncu):,} oyuncu: {len(degerler):,} değer, {len(transferler):,} transfer, "
              f"{len(ozet):,} sezon özeti")
    finally:
        conn.close()


if __name__ == "__main__":
    calistir()
