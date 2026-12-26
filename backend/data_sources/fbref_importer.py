from pathlib import Path
import os
import sys
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from db import get_connection


def kolonlari_temizle(df):
    yeni_kolonlar = []

    for kolon in df.columns:
        if isinstance(kolon, tuple):
            yeni_kolonlar.append(kolon[-1])
        else:
            yeni_kolonlar.append(kolon)

    df.columns = yeni_kolonlar
    df = df.loc[:, ~df.columns.duplicated()]

    return df


def fbref_html_oku(dosya_yolu):
    tablolar = pd.read_html(dosya_yolu)
    df = tablolar[0]

    df = kolonlari_temizle(df)

    print("Standard Stats HTML başarıyla okundu.")
    print(f"Toplam satır sayısı: {len(df)}")
    print("Kolonlar:")
    print(df.columns.tolist())

    return df


def fbref_verisini_temizle(df):
    secilecek_kolonlar = [
        "Player",
        "Nation",
        "Pos",
        "Squad",
        "Comp",
        "Age",
        "MP",
        "Starts",
        "Min",
        "Gls",
        "Ast",
        "G+A"
    ]

    temiz_df = df[secilecek_kolonlar].copy()

    # FBref bazen tablo içinde tekrar başlık satırı koyuyor
    temiz_df = temiz_df[temiz_df["Player"] != "Player"]

    # Yaş bazen 24-123 gibi gelir, sadece ilk yaş sayısını alıyoruz
    temiz_df["Age"] = (
        temiz_df["Age"]
        .astype(str)
        .str.extract(r"(\d+)")
    )

    # Dakikadaki virgülleri temizliyoruz: 2,449 -> 2449
    temiz_df["Min"] = temiz_df["Min"].astype(str).str.replace(",", "")

    sayisal_kolonlar = [
        "Age",
        "MP",
        "Starts",
        "Min",
        "Gls",
        "Ast",
        "G+A"
    ]

    for kolon in sayisal_kolonlar:
        temiz_df[kolon] = pd.to_numeric(
            temiz_df[kolon],
            errors="coerce"
        )

    # Yaşı olmayan oyuncuları şimdilik almıyoruz
    temiz_df = temiz_df.dropna(subset=["Age"])

    for kolon in sayisal_kolonlar:
        temiz_df[kolon] = temiz_df[kolon].fillna(0)

    temiz_df["Age"] = temiz_df["Age"].astype(int)
    temiz_df["MP"] = temiz_df["MP"].astype(int)
    temiz_df["Starts"] = temiz_df["Starts"].astype(int)
    temiz_df["Min"] = temiz_df["Min"].astype(int)
    temiz_df["Gls"] = temiz_df["Gls"].astype(int)
    temiz_df["Ast"] = temiz_df["Ast"].astype(int)

    print("\nStandard Stats verisi temizlendi.")
    print(f"Temizlenmiş oyuncu sayısı: {len(temiz_df)}")

    print("\nİlk 5 satır:")
    print(temiz_df.head())

    return temiz_df


def ulke_id_getir_veya_olustur(cursor, nation):
    if nation is None or str(nation).strip() == "":
        nation = "Unknown"

    parcalar = str(nation).split()
    fifa_code = parcalar[-1] if len(parcalar) > 0 else "UNK"
    name = fifa_code

    cursor.execute(
        """
        SELECT id
        FROM countries
        WHERE fifa_code = %s
        LIMIT 1;
        """,
        (fifa_code,)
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
        (name, fifa_code)
    )

    return cursor.fetchone()[0]


def lig_id_getir_veya_olustur(cursor, league_name, country_id):
    cursor.execute(
        """
        SELECT id
        FROM leagues
        WHERE name = %s
        LIMIT 1;
        """,
        (league_name,)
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
        (league_name, country_id, 1, "2025/2026")
    )

    return cursor.fetchone()[0]


def takim_id_getir_veya_olustur(cursor, team_name, country_id, league_id):
    cursor.execute(
        """
        SELECT id
        FROM teams
        WHERE name = %s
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


def oyuncu_id_getir_veya_olustur(cursor, satir, country_id, team_id):
    player_name = satir["Player"]

    cursor.execute(
        """
        SELECT id
        FROM players
        WHERE full_name = %s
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
            int(satir["Age"]),
            country_id,
            None,
            None,
            "Unknown",
            satir["Pos"],
            None,
            team_id,
            None,
            0,
            75
        )
    )

    return cursor.fetchone()[0]


def oyuncu_istatistik_ekle(cursor, player_id, satir):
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
            starts = EXCLUDED.starts,
            minutes_played = EXCLUDED.minutes_played,
            goals = EXCLUDED.goals,
            assists = EXCLUDED.assists;
        """,
        (
            player_id,
            "2025/2026",
            satir["Comp"],
            int(satir["MP"]),
            int(satir["Starts"]),
            int(satir["Min"]),
            int(satir["Gls"]),
            int(satir["Ast"]),
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            0
        )
    )


def fbref_verisini_veritabanina_aktar(dosya_yolu, limit=None):
    df = fbref_html_oku(dosya_yolu)
    temiz_df = fbref_verisini_temizle(df)

    if limit is not None:
        temiz_df = temiz_df.head(limit)

    conn = get_connection()

    try:
        cursor = conn.cursor()
        islenen = 0

        for _, satir in temiz_df.iterrows():
            country_id = ulke_id_getir_veya_olustur(
                cursor,
                satir["Nation"]
            )

            league_id = lig_id_getir_veya_olustur(
                cursor,
                satir["Comp"],
                country_id
            )

            team_id = takim_id_getir_veya_olustur(
                cursor,
                satir["Squad"],
                country_id,
                league_id
            )

            player_id = oyuncu_id_getir_veya_olustur(
                cursor,
                satir,
                country_id,
                team_id
            )

            oyuncu_istatistik_ekle(
                cursor,
                player_id,
                satir
            )

            islenen += 1

        conn.commit()
        cursor.close()

        print(f"\n{islenen} oyuncu FBref Standard Stats verisinden işlendi.")

    except Exception as e:
        conn.rollback()
        print("FBref Standard Stats verisi aktarılırken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


if __name__ == "__main__":
    fbref_verisini_veritabanina_aktar(
        str(Path(__file__).resolve().parents[2] / "data" / "fbref_big5.html"),
        limit=None
    )