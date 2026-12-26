from pathlib import Path
import os
import sys
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from db import get_connection


SEASON = "2024/2025"
COMPETITION = "EPL"

CSV_DOSYASI = str(Path(__file__).resolve().parents[2] / "data" / "understat_epl_2024_full.csv")


def sayiya_cevir(deger, varsayilan=0):
    try:
        return float(deger)
    except Exception:
        return varsayilan


def tam_sayiya_cevir(deger, varsayilan=0):
    try:
        return int(float(deger))
    except Exception:
        return varsayilan


def understat_csv_oku(dosya_yolu):
    df = pd.read_csv(
        dosya_yolu,
        sep=";",
        encoding="utf-8-sig",
        engine="python"
    )

    print("Understat CSV okundu.")
    print("Ham satır sayısı:", len(df))
    print("Kolonlar:")
    print(df.columns.tolist())

    return df


def understat_csv_temizle(df):
    gerekli_kolonlar = [
        "player",
        "team",
        "apps",
        "min",
        "goals",
        "a",
        "xG",
        "xA",
        "xG90",
        "xA90"
    ]

    temiz_df = df[gerekli_kolonlar].copy()

    temiz_df = temiz_df[temiz_df["player"].notna()]
    temiz_df = temiz_df[temiz_df["team"].notna()]

    temiz_df["player"] = temiz_df["player"].astype(str).str.strip()
    temiz_df["team"] = temiz_df["team"].astype(str).str.strip()

    temiz_df["apps"] = temiz_df["apps"].apply(tam_sayiya_cevir)
    temiz_df["min"] = temiz_df["min"].apply(tam_sayiya_cevir)
    temiz_df["goals"] = temiz_df["goals"].apply(tam_sayiya_cevir)
    temiz_df["a"] = temiz_df["a"].apply(tam_sayiya_cevir)

    temiz_df["xG"] = temiz_df["xG"].apply(sayiya_cevir)
    temiz_df["xA"] = temiz_df["xA"].apply(sayiya_cevir)
    temiz_df["xG90"] = temiz_df["xG90"].apply(sayiya_cevir)
    temiz_df["xA90"] = temiz_df["xA90"].apply(sayiya_cevir)

    print("\nUnderstat CSV temizlendi.")
    print("Temiz oyuncu sayısı:", len(temiz_df))

    print("\nİlk 10 oyuncu:")
    print(temiz_df.head(10))

    return temiz_df


def ulke_id_getir_veya_olustur(cursor):
    cursor.execute(
        """
        SELECT id
        FROM countries
        WHERE fifa_code = %s
        LIMIT 1;
        """,
        ("UNK",)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    cursor.execute(
        """
        INSERT INTO countries (name, fifa_code)
        VALUES (%s, %s)
        RETURNING id;
        """,
        ("Unknown", "UNK")
    )

    return cursor.fetchone()[0]


def lig_id_getir_veya_olustur(cursor, country_id):
    cursor.execute(
        """
        SELECT id
        FROM leagues
        WHERE name = %s
        AND season = %s
        LIMIT 1;
        """,
        (COMPETITION, SEASON)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    cursor.execute(
        """
        INSERT INTO leagues (name, country_id, level, season)
        VALUES (%s, %s, %s, %s)
        RETURNING id;
        """,
        (COMPETITION, country_id, 1, SEASON)
    )

    return cursor.fetchone()[0]


def takim_id_getir_veya_olustur(cursor, team_name, country_id, league_id):
    cursor.execute(
        """
        SELECT id
        FROM teams
        WHERE LOWER(TRIM(name)) = LOWER(TRIM(%s))
        LIMIT 1;
        """,
        (team_name,)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    cursor.execute(
        """
        INSERT INTO teams
        (
            name,
            short_name,
            country_id,
            league_id,
            founded_year
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id;
        """,
        (
            team_name,
            team_name[:10],
            country_id,
            league_id,
            None
        )
    )

    return cursor.fetchone()[0]


def oyuncu_id_getir_veya_olustur(cursor, player_name, team_id, country_id):
    cursor.execute(
        """
        SELECT id
        FROM players
        WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(%s))
        AND current_team_id = %s
        LIMIT 1;
        """,
        (player_name, team_id)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    cursor.execute(
        """
        SELECT id
        FROM players
        WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(%s))
        LIMIT 1;
        """,
        (player_name,)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    cursor.execute(
        """
        INSERT INTO players
        (
            full_name,
            age,
            nationality_id,
            height_cm,
            weight_kg,
            preferred_foot,
            primary_position,
            secondary_position,
            current_team_id,
            shirt_number,
            market_value_eur,
            data_reliability_score
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
        """,
        (
            player_name,
            0,
            country_id,
            None,
            None,
            "Unknown",
            "Unknown",
            None,
            team_id,
            None,
            0,
            80
        )
    )

    return cursor.fetchone()[0]


def understat_istatistik_ekle_veya_guncelle(cursor, player_id, satir):
    cursor.execute(
        """
        INSERT INTO player_stats
        (
            player_id,
            season,
            competition,
            appearances,
            starts,
            minutes_played,
            goals,
            assists,
            shots,
            shots_on_target,
            key_passes,
            successful_dribbles,
            pass_accuracy,
            tackles,
            interceptions,
            clearances,
            aerial_duels_won,
            xg,
            xa
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (player_id, season, competition)
        DO UPDATE SET
            appearances = EXCLUDED.appearances,
            minutes_played = EXCLUDED.minutes_played,
            goals = EXCLUDED.goals,
            assists = EXCLUDED.assists,
            xg = EXCLUDED.xg,
            xa = EXCLUDED.xa;
        """,
        (
            player_id,
            SEASON,
            COMPETITION,
            int(satir["apps"]),
            0,
            int(satir["min"]),
            int(satir["goals"]),
            int(satir["a"]),
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            float(satir["xG"]),
            float(satir["xA"])
        )
    )


def understat_csv_verisini_veritabanina_aktar(dosya_yolu):
    df = understat_csv_oku(dosya_yolu)
    temiz_df = understat_csv_temizle(df)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        country_id = ulke_id_getir_veya_olustur(cursor)
        league_id = lig_id_getir_veya_olustur(cursor, country_id)

        islenen = 0

        for _, satir in temiz_df.iterrows():
            team_id = takim_id_getir_veya_olustur(
                cursor,
                satir["team"],
                country_id,
                league_id
            )

            player_id = oyuncu_id_getir_veya_olustur(
                cursor,
                satir["player"],
                team_id,
                country_id
            )

            understat_istatistik_ekle_veya_guncelle(
                cursor,
                player_id,
                satir
            )

            islenen += 1

        conn.commit()
        cursor.close()

        print("\nAktarım tamamlandı.")
        print("İşlenen oyuncu sayısı:", islenen)

    except Exception as e:
        conn.rollback()
        print("Understat CSV verisi aktarılırken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


if __name__ == "__main__":
    understat_csv_verisini_veritabanina_aktar(CSV_DOSYASI)