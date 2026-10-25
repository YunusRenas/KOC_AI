"""Oyuncu özellik deposu: belirli bir tarih İTİBARIYLA (point-in-time) özellikler.

Modeller geçmişten öğrenirken gelecekten bilgi sızmasın diye her özellik sadece
`as_of` tarihinden ÖNCEKİ veriyle hesaplanır. Aynı kod iki şekilde kullanılır:

  - Geçmiş anlık görüntüler (her 1 Temmuz): model eğitimi için
  - Bugünkü anlık görüntü: uygulama ve tahmin için (+ FotMob güncel sezon verisi)

Kullanım:  python -m features.player_features              (bugün + geçmiş anlık görüntüler)
           python -m features.player_features --sadece-bugun

Çıktı:  data_lake/parquet/features/player_features_current.parquet
        data_lake/parquet/features/player_features_history.parquet

Kaynak görünümler (DuckDB): appearances, valuations, transfers, players, injuries,
club_elo, league_strength. Testler bunları küçük tablolarla doldurur.
"""

import sys
from datetime import date

import duckdb
import pandas as pd

from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR


CIKTI = PARQUET_DIR / "features"
GECMIS_YILLARI = range(2014, 2026)     # her yılın 1 Temmuz'u bir anlık görüntü
KAGGLE_KESIM = date(2026, 7, 1)        # bu tarihten sonrası FotMob maçlarından


def sezon_kimligi(gun):
    """Takvim tarihi → Avrupa sezon kimliği (Temmuz'da yeni sezon başlar)."""

    return gun.year if gun.month >= 7 else gun.year - 1


def lig_esleme_tablosu():
    return pd.DataFrame(
        [(lg.tm_code, lg.key) for lg in LEAGUES if lg.tm_code], columns=["competition_id", "lig_ref"]
    )


def ozellikler(con, as_of, evren=None):
    """`as_of` tarihi itibarıyla oyuncu özellikleri (DataFrame, oyuncu başına bir satır).

    evren: tm oyuncu kimlikleri listesi; None ise as_of'tan önceki 365 günde maçı olanlar.
    """

    con.register("lig_esleme", lig_esleme_tablosu())
    con.execute("CREATE OR REPLACE TEMP TABLE prm AS SELECT ?::DATE AS t, ?::INTEGER AS sezon",
                [as_of, sezon_kimligi(as_of)])

    if evren is None:
        con.execute(
            """CREATE OR REPLACE TEMP TABLE evren AS
               SELECT DISTINCT player_id FROM appearances, prm
               WHERE date < prm.t AND date >= prm.t - INTERVAL 365 DAY"""
        )
    else:
        con.register("_evren_df", pd.DataFrame({"player_id": list(evren)}))
        con.execute("CREATE OR REPLACE TEMP TABLE evren AS SELECT DISTINCT player_id FROM _evren_df")

    return con.execute(
        """
        WITH
        oyuncu AS (
            SELECT e.player_id, p.date_of_birth, p.height_in_cm AS height_cm, p.foot,
                   p.position, p.sub_position
            FROM evren e LEFT JOIN players p USING (player_id)
        ),
        mac AS (
            SELECT a.*, coalesce(l.lig_ref, 'tm:' || a.competition_id) AS lig_ref
            FROM appearances a
            JOIN evren e ON e.player_id = a.player_id
            LEFT JOIN lig_esleme l ON l.competition_id = a.competition_id
            CROSS JOIN prm
            WHERE a.date < prm.t AND a.date >= prm.t - INTERVAL 730 DAY
        ),
        uretim AS (
            SELECT player_id,
                   sum(minutes_played) FILTER (WHERE date >= t - INTERVAL 365 DAY)        AS minutes_365,
                   count(*)            FILTER (WHERE date >= t - INTERVAL 365 DAY)        AS apps_365,
                   sum(goals)          FILTER (WHERE date >= t - INTERVAL 365 DAY)        AS goals_365,
                   sum(assists)        FILTER (WHERE date >= t - INTERVAL 365 DAY)        AS assists_365,
                   sum(yellow_cards + 3 * red_cards) FILTER (WHERE date >= t - INTERVAL 365 DAY) AS cards_365,
                   sum(minutes_played) FILTER (WHERE date <  t - INTERVAL 365 DAY)        AS minutes_prev_365,
                   sum(goals + assists) FILTER (WHERE date < t - INTERVAL 365 DAY)        AS ga_prev_365,
                   max(date)                                                              AS last_match
            FROM mac, prm GROUP BY player_id
        ),
        ana_lig AS (   -- son 365 günde en çok dakika oynadığı lig (sadece yerel ligler)
            SELECT player_id, arg_max(lig_ref, dk) AS main_league
            FROM (SELECT player_id, lig_ref, sum(minutes_played) dk FROM mac, prm
                  WHERE date >= t - INTERVAL 365 DAY AND (lig_ref NOT LIKE 'tm:%' OR lig_ref IN
                        (SELECT 'tm:' || competition_id FROM appearances_leagues))
                  GROUP BY 1, 2)
            GROUP BY player_id
        ),
        kulup AS (     -- son maçındaki kulübü
            SELECT player_id, arg_max(player_club_id, date) AS club_id FROM mac GROUP BY player_id
        ),
        kulup_elo AS (
            SELECT k.player_id, arg_max(c.elo, c.date) AS club_elo
            FROM kulup k JOIN club_elo c ON c.club_id = k.club_id, prm
            WHERE c.date < prm.t GROUP BY k.player_id
        ),
        lig_elo AS (
            SELECT a.player_id, arg_max(s.mean_elo, s.season) AS league_elo
            FROM ana_lig a JOIN league_strength s ON s.league_ref = a.main_league, prm
            WHERE s.season <= prm.sezon GROUP BY a.player_id
        ),
        deger AS (
            SELECT v.player_id,
                   arg_max(v.market_value_in_eur, v.date)                                              AS value_now,
                   arg_max(v.market_value_in_eur, v.date) FILTER (WHERE v.date < t - INTERVAL 365 DAY) AS value_1y_ago,
                   max(v.market_value_in_eur)                                                          AS value_max,
                   regr_slope(ln(greatest(v.market_value_in_eur, 1)), epoch(v.date) / 31557600.0)
                       FILTER (WHERE v.date >= t - INTERVAL 730 DAY)                                   AS value_log_slope_2y
            FROM valuations v JOIN evren USING (player_id), prm
            WHERE v.date < prm.t GROUP BY v.player_id
        ),
        sakatlik AS (
            SELECT i.player_id,
                   count(*)       FILTER (WHERE date_from >= t - INTERVAL 365 DAY)            AS injuries_365,
                   sum(days_out)  FILTER (WHERE date_from >= t - INTERVAL 365 DAY)            AS days_out_365,
                   sum(days_out)  FILTER (WHERE date_from >= t - INTERVAL 1095 DAY)           AS days_out_3y,
                   sum(games_missed) FILTER (WHERE date_from >= t - INTERVAL 365 DAY)         AS games_missed_365,
                   count(*)                                                                   AS injuries_total,
                   max(days_out)                                                              AS longest_injury_days,
                   date_diff('day', max(date_from), any_value(t))                             AS days_since_injury,
                   bool_or(date_until IS NULL OR date_until >= t)                             AS injured_now,
                   -- hastalık hariç: kas sakatlığı ve aynı bölgede tekrar, sakatlık riskinin güçlü işaretleri
                   count(*) FILTER (WHERE date_from >= t - INTERVAL 1095 DAY
                                      AND coalesce(category, '') <> 'illness')                AS injuries_3y,
                   count(*) FILTER (WHERE date_from >= t - INTERVAL 1095 DAY AND category = 'muscle') AS muscle_3y,
                   date_diff('day', max(date_from) FILTER (WHERE category = 'muscle'), any_value(t)) AS days_since_muscle
            FROM injuries i JOIN evren USING (player_id), prm
            WHERE i.date_from < prm.t GROUP BY i.player_id
        ),
        bolge AS (
            SELECT player_id, max(adet) AS max_same_region_3y
            FROM (SELECT i.player_id, i.body_part, count(*) AS adet
                  FROM injuries i JOIN evren USING (player_id), prm
                  WHERE i.date_from < prm.t AND i.date_from >= prm.t - INTERVAL 1095 DAY
                    AND i.body_part IS NOT NULL AND i.body_part NOT IN ('general', 'leg')
                    AND coalesce(i.category, '') <> 'illness'
                  GROUP BY i.player_id, i.body_part)
            GROUP BY player_id
        ),
        transfer AS (
            SELECT tr.player_id,
                   count(*) FILTER (WHERE transfer_date >= t - INTERVAL 1095 DAY)             AS transfers_3y,
                   date_diff('day', max(transfer_date), any_value(t))                         AS days_since_transfer,
                   arg_max(transfer_fee, transfer_date)                                       AS last_transfer_fee
            FROM transfers tr JOIN evren USING (player_id), prm
            WHERE tr.transfer_date < prm.t GROUP BY tr.player_id
        )
        SELECT o.player_id, prm.t AS as_of,
               date_diff('day', o.date_of_birth, prm.t) / 365.25          AS age,
               o.height_cm, o.foot, o.position, o.sub_position,
               coalesce(u.minutes_365, 0)                                 AS minutes_365,
               coalesce(u.apps_365, 0)                                    AS apps_365,
               coalesce(u.minutes_prev_365, 0)                            AS minutes_prev_365,
               u.goals_365 * 90.0 / nullif(u.minutes_365, 0)              AS goals_p90,
               u.assists_365 * 90.0 / nullif(u.minutes_365, 0)            AS assists_p90,
               (u.goals_365 + u.assists_365) * 90.0 / nullif(u.minutes_365, 0) AS ga_p90,
               u.ga_prev_365 * 90.0 / nullif(u.minutes_prev_365, 0)       AS ga_p90_prev,
               u.cards_365 * 90.0 / nullif(u.minutes_365, 0)              AS cards_p90,
               date_diff('day', u.last_match, prm.t)                      AS days_since_match,
               a.main_league, le.league_elo, ke.club_elo,
               d.value_now, d.value_1y_ago, d.value_max, d.value_log_slope_2y,
               ln(d.value_now / nullif(d.value_1y_ago, 0))                AS value_log_change_1y,
               coalesce(s.injuries_365, 0)                                AS injuries_365,
               coalesce(s.days_out_365, 0)                                AS days_out_365,
               coalesce(s.days_out_3y, 0)                                 AS days_out_3y,
               coalesce(s.games_missed_365, 0)                            AS games_missed_365,
               coalesce(s.injuries_total, 0)                              AS injuries_total,
               s.longest_injury_days, s.days_since_injury,
               coalesce(s.injured_now, false)                             AS injured_now,
               coalesce(s.injuries_3y, 0)                                 AS injuries_3y,
               coalesce(s.muscle_3y, 0)                                   AS muscle_3y,
               coalesce(b.max_same_region_3y, 0)                          AS max_same_region_3y,
               -- hiç kas sakatlığı yoksa 10 yıl: "çok uzun zamandır yok" ile aynı anlam
               least(coalesce(s.days_since_muscle, 3650), 3650)           AS days_since_muscle,
               coalesce(tr.transfers_3y, 0)                               AS transfers_3y,
               tr.days_since_transfer, tr.last_transfer_fee
        FROM oyuncu o
        CROSS JOIN prm
        LEFT JOIN uretim u USING (player_id)
        LEFT JOIN ana_lig a USING (player_id)
        LEFT JOIN lig_elo le USING (player_id)
        LEFT JOIN kulup_elo ke USING (player_id)
        LEFT JOIN deger d USING (player_id)
        LEFT JOIN sakatlik s USING (player_id)
        LEFT JOIN bolge b USING (player_id)
        LEFT JOIN transfer tr USING (player_id)
        ORDER BY o.player_id
        """
    ).df()


# ---------------- gerçek kaynaklar ----------------

def _sql_df(conn, sorgu, params=None):
    """psycopg2 bağlantısından DataFrame (pandas'ın SQLAlchemy uyarısı olmadan)."""

    with conn.cursor() as cur:
        cur.execute(sorgu, params)
        return pd.DataFrame(cur.fetchall(), columns=[k.name for k in cur.description])


def kaynaklari_bagla(con):
    """Kaggle Parquet + core.player_injuries + Elo çıktılarını DuckDB görünümü olarak bağlar."""

    from db import get_connection

    k = (PARQUET_DIR / "kaggle_tm").as_posix()
    f = (PARQUET_DIR / "features").as_posix()

    conn = get_connection()

    try:
        # Kaggle Temmuz 2026'da bitiyor; sonrası FotMob maçlarından (tm kimliğine çevrilmiş)
        fm_maclar = _sql_df(conn,
            """
            SELECT p.tm_id AS player_id, m.date, m.minutes AS minutes_played, m.goals, m.assists,
                   m.yellow_cards, m.red_cards, m.league_ref,
                   cl.tm_id AS player_club_id, m.match_id
            FROM core.player_matches m
            JOIN core.players p ON p.id = m.player_id
            LEFT JOIN core.clubs cl ON 'fotmob:' || cl.fotmob_id = m.team_ref
            WHERE p.tm_id IS NOT NULL AND m.date >= %(kesim)s - INTERVAL '730 days' AND coalesce(m.minutes, 0) > 0
            """,
            {"kesim": KAGGLE_KESIM},
        )
        sakatlik = _sql_df(conn,
            "SELECT p.tm_id AS player_id, i.date_from, i.date_until, i.days_out, i.games_missed, i.body_part, i.category "
            "FROM core.player_injuries i JOIN core.players p ON p.id = i.player_id WHERE p.tm_id IS NOT NULL",
        )
        aktif = _sql_df(conn, "SELECT tm_id FROM core.players WHERE is_active AND tm_id IS NOT NULL")
    finally:
        conn.close()

    # FotMob lig anahtarı (TUR1) → Transfermarkt kodu (TR1); takip etmediğimiz turnuvalar 'fm:...'
    tm_kodu = {lg.key: lg.tm_code for lg in LEAGUES if lg.tm_code}
    fm_maclar["competition_id"] = [tm_kodu.get(r, f"fm:{r}") for r in fm_maclar.league_ref]
    fm_maclar["game_id"] = -fm_maclar.match_id  # Kaggle game_id'leriyle çakışmasın
    con.register("fm_maclar", fm_maclar.drop(columns=["league_ref", "match_id"]))

    # Kaggle'a 2024'te eklenen ligler (BRA1, ARG1, SER1, KR1, RO1...) için maç var ama oyuncu
    # kaydı yok → bu liglerde FotMob maçları kesim tarihinden bağımsız, tüm tarihler için kullanılır.
    kayitli_ligler = [r[0] for r in con.execute(
        f"SELECT DISTINCT competition_id FROM '{k}/appearances.parquet'").fetchall()]
    con.register("kayitli_ligler", pd.DataFrame({"competition_id": kayitli_ligler}))

    con.execute(
        f"""CREATE OR REPLACE VIEW appearances AS
            SELECT player_id, game_id, date, minutes_played, goals, assists, yellow_cards, red_cards,
                   competition_id, player_club_id
            FROM '{k}/appearances.parquet' WHERE date < DATE '{KAGGLE_KESIM}'
            UNION ALL
            SELECT player_id, game_id, date, minutes_played, goals, assists, yellow_cards, red_cards,
                   competition_id, player_club_id
            FROM fm_maclar
            WHERE date >= DATE '{KAGGLE_KESIM}'
               OR competition_id NOT IN (SELECT competition_id FROM kayitli_ligler)"""
    )
    con.execute(f"CREATE OR REPLACE VIEW valuations AS SELECT * FROM '{k}/player_valuations.parquet'")
    con.execute(f"CREATE OR REPLACE VIEW transfers AS SELECT * FROM '{k}/transfers.parquet'")
    con.execute(f"CREATE OR REPLACE VIEW players AS SELECT * FROM '{k}/players.parquet'")
    con.execute(
        f"""CREATE OR REPLACE VIEW appearances_leagues AS
            SELECT competition_id FROM '{k}/competitions.parquet' WHERE type = 'domestic_league'"""
    )

    # Elo geçmişi: maç başına iki satır (ev, deplasman) → kulüp × tarih
    con.execute(
        f"""CREATE OR REPLACE VIEW club_elo AS
            SELECT TRY_CAST(home_club_id AS BIGINT) AS club_id, date, home_elo_post AS elo
              FROM '{f}/club_elo_history.parquet'
            UNION ALL
            SELECT TRY_CAST(away_club_id AS BIGINT), date, away_elo_post FROM '{f}/club_elo_history.parquet'"""
    )
    con.execute(f"CREATE OR REPLACE VIEW league_strength AS SELECT competition AS league_ref, season, mean_elo "
                f"FROM '{f}/league_strength.parquet'")

    con.register("injuries", sakatlik)
    return aktif.tm_id.tolist(), set(kayitli_ligler)


def bugunku_fotmob_ekleri(ozellik, kayitli_ligler=()):
    """Bugünkü anlık görüntüye sadece güncel olan bilgiler: sözleşme, FotMob reyting/istatistikleri."""

    from db import get_connection

    conn = get_connection()

    try:
        ek = _sql_df(conn,
            """
            SELECT p.tm_id AS player_id, p.id AS core_player_id, p.contract_until, p.fotmob_id,
                   cl.competition_key AS current_league,
                   EXISTS (SELECT 1 FROM core.player_matches pm WHERE pm.player_id = p.id) AS has_fotmob_matches,
                   (SELECT avg(m.rating) FROM (SELECT rating FROM core.player_matches pm
                       WHERE pm.player_id = p.id AND pm.rating IS NOT NULL
                       ORDER BY pm.date DESC LIMIT 10) m)                  AS rating_last10,
                   s.minutes AS fm_minutes,
                   (s.stats -> 'expected_goals' ->> 'per90')::float      AS xg_p90,
                   (s.stats -> 'expected_assists' ->> 'per90')::float    AS xa_p90,
                   (s.stats -> 'rating' ->> 'value')::float              AS fm_rating_season
            FROM core.players p
            LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
            LEFT JOIN LATERAL (
                SELECT minutes, stats FROM core.player_season_stats
                WHERE player_id = p.id AND source = 'fotmob'
                ORDER BY season DESC, updated_at DESC LIMIT 1) s ON true
            WHERE p.tm_id IS NOT NULL AND p.is_active
            """,
        )
    finally:
        conn.close()

    sonuc = ozellik.merge(ek, on="player_id", how="left")

    # Maç verisi kapsaması: oyuncunun şu anki liginin oyuncu bazında maç kaydı yüklenmiş mi?
    # (Kaggle oyuncu kaydı olan lig ya da oyuncunun FotMob maçları var.) Kapsanmayan oyuncuda
    # dakika/üretim eksik görünür; modeller bu oyunculara tahmin üretmez.
    kaggle_kapsayan = {lg.key for lg in LEAGUES if lg.tm_code in kayitli_ligler}
    sonuc["match_data_covered"] = (sonuc.current_league.isin(kaggle_kapsayan)
                                   | sonuc.has_fotmob_matches.fillna(False).astype(bool))
    sonuc["contract_months_left"] = (
        (pd.to_datetime(sonuc.contract_until) - pd.to_datetime(sonuc.as_of)).dt.days / 30.44
    )
    return sonuc


def main(argv):
    CIKTI.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    aktifler, kayitli_ligler = kaynaklari_bagla(con)

    bugun = ozellikler(con, date.today(), evren=aktifler)
    bugun = bugunku_fotmob_ekleri(bugun, kayitli_ligler)
    bugun.to_parquet(CIKTI / "player_features_current.parquet", index=False)
    print(f"Bugün: {len(bugun):,} aktif oyuncu, {bugun.shape[1]} özellik")

    if "--sadece-bugun" not in argv:
        parcalar = [ozellikler(con, date(y, 7, 1)) for y in GECMIS_YILLARI]
        gecmis = pd.concat(parcalar, ignore_index=True)
        gecmis.to_parquet(CIKTI / "player_features_history.parquet", index=False)
        print(f"Geçmiş: {len(gecmis):,} oyuncu-anlık görüntü ({GECMIS_YILLARI.start}–{GECMIS_YILLARI.stop - 1})")


if __name__ == "__main__":
    main(sys.argv[1:])
