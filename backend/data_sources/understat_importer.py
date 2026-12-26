from pathlib import Path
import os
import sys
import pandas as pd
from io import StringIO

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from db import get_connection


SEASON = "2024/2025"
COMPETITION = "EPL"


def sayiyi_temizle(deger):
    if deger is None:
        return 0.0

    deger = str(deger).strip()

    if deger == "":
        return 0.0

    temiz = ""

    for karakter in deger:
        if karakter.isdigit() or karakter == ".":
            temiz += karakter
        elif karakter in ["+", "-"]:
            break

    if temiz == "":
        return 0.0

    return float(temiz)


def int_temizle(deger):
    try:
        return int(float(str(deger).strip()))
    except Exception:
        return 0


def understat_html_oku(dosya_yolu):
    with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
        html = dosya.read()

    tablolar = pd.read_html(StringIO(html))
    df = tablolar[0]

    print("Understat HTML okundu.")
    print(f"Satır sayısı: {len(df)}")
    print("Kolonlar:")
    print(df.columns.tolist())

    return df


def understat_verisini_temizle(df):
    temiz_df = df[
        [
            "Player",
            "Team",
            "Apps",
            "Min",
            "G",
            "A",
            "xG",
            "xA",
            "xG90",
            "xA90"
        ]
    ].copy()

    temiz_df = temiz_df[temiz_df["Player"].notna()]
    temiz_df = temiz_df[temiz_df["Player"] != ""]

    temiz_df["Apps"] = temiz_df["Apps"].apply(int_temizle)
    temiz_df["Min"] = temiz_df["Min"].apply(int_temizle)
    temiz_df["G"] = temiz_df["G"].apply(int_temizle)
    temiz_df["A"] = temiz_df["A"].apply(int_temizle)

    temiz_df["xG"] = temiz_df["xG"].apply(sayiyi_temizle)
    temiz_df["xA"] = temiz_df["xA"].apply(sayiyi_temizle)
    temiz_df["xG90"] = temiz_df["xG90"].apply(sayiyi_temizle)
    temiz_df["xA90"] = temiz_df["xA90"].apply(sayiyi_temizle)

    print("\nUnderstat verisi temizlendi.")
    print(f"Temiz oyuncu sayısı: {len(temiz_df)}")

    print("\nİlk 5 oyuncu:")
    print(temiz_df.head())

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
            int(satir["Apps"]),
            0,
            int(satir["Min"]),
            int(satir["G"]),
            int(satir["A"]),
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


def understat_verisini_veritabanina_aktar(dosya_yolu):
    df = understat_html_oku(dosya_yolu)
    temiz_df = understat_verisini_temizle(df)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        country_id = ulke_id_getir_veya_olustur(cursor)
        league_id = lig_id_getir_veya_olustur(cursor, country_id)

        islenen = 0

        for _, satir in temiz_df.iterrows():
            team_id = takim_id_getir_veya_olustur(
                cursor,
                satir["Team"],
                country_id,
                league_id
            )

            player_id = oyuncu_id_getir_veya_olustur(
                cursor,
                satir["Player"],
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
        print(f"İşlenen oyuncu sayısı: {islenen}")

    except Exception as e:
        conn.rollback()
        print("Understat verisi aktarılırken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


if __name__ == "__main__":
    understat_verisini_veritabanina_aktar(
        str(Path(__file__).resolve().parents[2] / "data" / "understat_epl_2024.html")
    )