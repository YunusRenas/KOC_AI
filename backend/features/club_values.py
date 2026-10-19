"""Kulüp kadro değeri (belirli tarihlerde), Kaggle oyuncu değerleme geçmişinden.

Bir kulübün T tarihindeki kadro değeri = T'den önceki 365 gün içinde o kulüpteyken
değerlenen oyuncuların T'ye en yakın değerlerinin toplamı.
"""

import duckdb
import pandas as pd

from ingest.paths import PARQUET_DIR


DEGERLER = (PARQUET_DIR / "kaggle_tm" / "player_valuations.parquet").as_posix()
MIN_OYUNCU = 11   # daha az değerli oyuncusu olan kulübün değeri güvenilir sayılmaz


def kadro_degerleri(istekler):
    """istekler: DataFrame(club_id, date). Dönen: club_id, date, players, squad_value."""

    con = duckdb.connect()
    con.register("istek", istekler[["club_id", "date"]].drop_duplicates())

    sonuc = con.execute(
        f"""
        WITH son AS (
            SELECT i.club_id, i.date, v.player_id,
                   arg_max(v.market_value_in_eur, v.date) AS deger
            FROM istek i
            JOIN '{DEGERLER}' v
              ON v.current_club_id = i.club_id
             AND v.date <= i.date AND v.date > i.date - INTERVAL 365 DAY
            GROUP BY 1, 2, 3
        )
        SELECT i.club_id, i.date, count(s.player_id) AS players, coalesce(sum(s.deger), 0) AS squad_value
        FROM istek i LEFT JOIN son s USING (club_id, date)
        GROUP BY 1, 2
        """
    ).df()
    con.close()

    sonuc["date"] = pd.to_datetime(sonuc["date"]).dt.date
    return sonuc
