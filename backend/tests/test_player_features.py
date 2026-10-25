from datetime import date

import duckdb
import pandas as pd
import pytest

from features.player_features import ozellikler, sezon_kimligi


T = date(2024, 7, 1)


@pytest.fixture
def con():
    c = duckdb.connect()

    c.register("players", pd.DataFrame([
        {"player_id": 1, "date_of_birth": date(2000, 7, 1), "height_in_cm": 180, "foot": "right",
         "position": "Attack", "sub_position": "Centre-Forward"},
    ]))
    c.register("appearances", pd.DataFrame([
        # son 365 gün: 2 maç, 180 dk, 2 gol 1 asist
        {"player_id": 1, "game_id": 1, "date": date(2024, 3, 1), "minutes_played": 90, "goals": 2,
         "assists": 0, "yellow_cards": 1, "red_cards": 0, "competition_id": "TR1", "player_club_id": 10},
        {"player_id": 1, "game_id": 2, "date": date(2024, 5, 1), "minutes_played": 90, "goals": 0,
         "assists": 1, "yellow_cards": 0, "red_cards": 0, "competition_id": "TR1", "player_club_id": 10},
        # bir önceki 365 gün
        {"player_id": 1, "game_id": 3, "date": date(2023, 2, 1), "minutes_played": 45, "goals": 1,
         "assists": 0, "yellow_cards": 0, "red_cards": 0, "competition_id": "TR1", "player_club_id": 10},
        # GELECEK: sayılmamalı
        {"player_id": 1, "game_id": 4, "date": date(2024, 8, 1), "minutes_played": 90, "goals": 5,
         "assists": 5, "yellow_cards": 0, "red_cards": 0, "competition_id": "TR1", "player_club_id": 99},
    ]))
    c.register("appearances_leagues", pd.DataFrame({"competition_id": ["TR1"]}))
    c.register("valuations", pd.DataFrame([
        {"player_id": 1, "date": date(2023, 1, 1), "market_value_in_eur": 1_000_000},
        {"player_id": 1, "date": date(2024, 6, 1), "market_value_in_eur": 4_000_000},
        {"player_id": 1, "date": date(2024, 12, 1), "market_value_in_eur": 50_000_000},  # GELECEK
    ]))
    c.register("transfers", pd.DataFrame([
        {"player_id": 1, "transfer_date": date(2022, 7, 1), "transfer_fee": 500_000.0},
        {"player_id": 1, "transfer_date": date(2024, 8, 15), "transfer_fee": 30_000_000.0},  # GELECEK
    ]))
    c.register("injuries", pd.DataFrame([
        {"player_id": 1, "date_from": date(2024, 6, 20), "date_until": date(2024, 7, 10), "days_out": 20, "games_missed": 2,
         "body_part": "knee", "category": "ligament"},
        {"player_id": 1, "date_from": date(2021, 1, 1), "date_until": date(2021, 3, 1), "days_out": 59, "games_missed": 8,
         "body_part": "knee", "category": "ligament"},
        {"player_id": 1, "date_from": date(2024, 9, 1), "date_until": date(2024, 12, 1), "days_out": 91, "games_missed": 15,
         "body_part": "knee", "category": "ligament"},  # GELECEK
    ]))
    c.register("club_elo", pd.DataFrame([
        {"club_id": 10, "date": date(2024, 5, 1), "elo": 1600.0},
        {"club_id": 10, "date": date(2024, 8, 1), "elo": 1900.0},  # GELECEK
    ]))
    c.register("league_strength", pd.DataFrame([
        {"league_ref": "TUR1", "season": 2023, "mean_elo": 1500.0},
        {"league_ref": "TUR1", "season": 2024, "mean_elo": 1550.0},  # T=2024-07-01 sezonu 2024
        {"league_ref": "TUR1", "season": 2025, "mean_elo": 9999.0},  # GELECEK
    ]))
    return c


@pytest.fixture
def satir(con):
    df = ozellikler(con, T)
    assert len(df) == 1
    return df.iloc[0]


def test_sezon_kimligi():
    assert sezon_kimligi(date(2024, 7, 1)) == 2024
    assert sezon_kimligi(date(2025, 3, 1)) == 2024


def test_uretim_son_365_gun_ve_per90(satir):
    assert satir.minutes_365 == 180
    assert satir.apps_365 == 2
    assert satir.goals_p90 == pytest.approx(1.0)
    assert satir.ga_p90 == pytest.approx(1.5)
    assert satir.minutes_prev_365 == 45
    assert satir.ga_p90_prev == pytest.approx(2.0)


def test_gelecekten_bilgi_sizmaz(satir):
    assert satir.value_now == 4_000_000          # Aralık 2024 değeri görülmez
    assert satir.value_max == 4_000_000
    assert satir.club_elo == pytest.approx(1600.0)
    assert satir.league_elo == pytest.approx(1550.0)
    assert satir.last_transfer_fee == pytest.approx(500_000.0)
    assert satir.injuries_total == 2              # Eylül 2024 sakatlığı yok


def test_deger_degisimi_ve_yas(satir):
    assert satir.value_1y_ago == 1_000_000
    assert satir.value_log_change_1y == pytest.approx(1.3863, abs=1e-3)   # ln(4)
    assert satir.age == pytest.approx(24.0, abs=0.01)


def test_sakatlik_ozellikleri(satir):
    assert satir.injuries_365 == 1
    assert satir.days_out_365 == 20
    assert satir.longest_injury_days == 59
    assert satir.days_since_injury == 11
    assert bool(satir.injured_now) is True        # 20 Haziran–10 Temmuz arası sakat


def test_ana_lig_takip_edilen_lig_anahtarina_cevrilir(satir):
    assert satir.main_league == "TUR1"


def test_evren_verilirse_maci_olmayan_oyuncu_da_gelir(con):
    df = ozellikler(con, T, evren=[1, 2])

    assert set(df.player_id) == {1, 2}
    yok = df[df.player_id == 2].iloc[0]
    assert yok.minutes_365 == 0 and pd.isna(yok.goals_p90)


def test_kas_ve_tekrar_ozellikleri(con):
    con.register("injuries", pd.DataFrame([
        {"player_id": 1, "date_from": date(2024, 6, 20), "date_until": date(2024, 7, 10), "days_out": 20,
         "games_missed": 2, "body_part": "hamstring", "category": "muscle"},
        {"player_id": 1, "date_from": date(2023, 3, 1), "date_until": date(2023, 3, 11), "days_out": 10,
         "games_missed": 1, "body_part": "hamstring", "category": "muscle"},
        {"player_id": 1, "date_from": date(2022, 11, 1), "date_until": date(2022, 12, 1), "days_out": 30,
         "games_missed": 4, "body_part": "knee", "category": "ligament"},
        {"player_id": 1, "date_from": date(2022, 10, 1), "date_until": date(2022, 10, 6), "days_out": 5,
         "games_missed": 0, "body_part": "general", "category": "unknown"},      # bölgesi belirsiz
        {"player_id": 1, "date_from": date(2023, 12, 1), "date_until": date(2023, 12, 8), "days_out": 7,
         "games_missed": 1, "body_part": None, "category": "illness"},           # hastalık sayılmaz
        {"player_id": 1, "date_from": date(2021, 1, 1), "date_until": date(2021, 3, 1), "days_out": 59,
         "games_missed": 8, "body_part": "hamstring", "category": "muscle"},     # 3 yıldan eski
        {"player_id": 1, "date_from": date(2024, 9, 1), "date_until": date(2024, 12, 1), "days_out": 91,
         "games_missed": 15, "body_part": "hamstring", "category": "muscle"},    # GELECEK
    ]))

    s = ozellikler(con, T).iloc[0]

    assert s.injuries_3y == 4
    assert s.muscle_3y == 2
    assert s.max_same_region_3y == 2
    assert s.days_since_muscle == 11


def test_kas_sakatligi_hic_yoksa_uzun_sure_sayilir(con):
    con.register("injuries", pd.DataFrame([
        {"player_id": 1, "date_from": date(2022, 11, 1), "date_until": date(2022, 12, 1), "days_out": 30,
         "games_missed": 4, "body_part": "knee", "category": "ligament"},
    ]))

    s = ozellikler(con, T).iloc[0]

    assert (s.muscle_3y, s.max_same_region_3y, s.days_since_muscle) == (0, 1, 3650)
