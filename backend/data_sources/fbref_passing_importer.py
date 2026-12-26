from pathlib import Path
import os
import sys
import pandas as pd
from io import StringIO

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from db import get_connection


SEASON = "2025/2026"


def temiz_metin(deger):
    if deger is None:
        return ""
    return str(deger).strip()


def guvenli_int(deger, varsayilan=0):
    try:
        if pd.isna(deger):
            return varsayilan
        deger = str(deger).replace(",", "").strip()
        if deger == "":
            return varsayilan
        return int(float(deger))
    except Exception:
        return varsayilan


def guvenli_float(deger, varsayilan=0.0):
    try:
        if pd.isna(deger):
            return varsayilan
        deger = str(deger).replace(",", "").strip()
        if deger == "":
            return varsayilan
        return float(deger)
    except Exception:
        return varsayilan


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


def fbref_passing_html_oku(dosya_yolu):
    with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
        html = dosya.read()

    html = html.replace("<!--", "")
    html = html.replace("-->", "")

    tablolar = pd.read_html(StringIO(html))

    df = tablolar[0]
    df = kolonlari_temizle(df)

    print("Passing tablosu başarıyla okundu.")
    print(f"Toplam satır sayısı: {len(df)}")
    print("Kolonlar:")
    print(df.columns.tolist())

    return df


def fbref_passing_verisini_temizle(df):
    xa_kolonu = None

    if "xA" in df.columns:
        xa_kolonu = "xA"
    elif "xAG" in df.columns:
        xa_kolonu = "xAG"
    elif "A-xAG" in df.columns:
        xa_kolonu = "A-xAG"

    secilecek_kolonlar = [
        "Player",
        "Nation",
        "Pos",
        "Squad",
        "Comp",
        "Age",
        "Cmp%",
        "KP"
    ]

    if xa_kolonu is not None:
        secilecek_kolonlar.append(xa_kolonu)

    temiz_df = df[secilecek_kolonlar].copy()

    temiz_df = temiz_df[temiz_df["Player"] != "Player"]

    temiz_df["Player"] = temiz_df["Player"].apply(temiz_metin)
    temiz_df["Nation"] = temiz_df["Nation"].apply(temiz_metin)
    temiz_df["Pos"] = temiz_df["Pos"].apply(temiz_metin)
    temiz_df["Squad"] = temiz_df["Squad"].apply(temiz_metin)
    temiz_df["Comp"] = temiz_df["Comp"].apply(temiz_metin)

    temiz_df["Age"] = (
        temiz_df["Age"]
        .astype(str)
        .str.extract(r"(\d+)")
    )

    temiz_df["Age"] = pd.to_numeric(
        temiz_df["Age"],
        errors="coerce"
    )

    temiz_df = temiz_df.dropna(subset=["Age"])
    temiz_df["Age"] = temiz_df["Age"].astype(int)

    temiz_df["Cmp%"] = temiz_df["Cmp%"].apply(guvenli_float)
    temiz_df["KP"] = temiz_df["KP"].apply(guvenli_int)

    if xa_kolonu is None:
        temiz_df["xA_final"] = 0.0
    else:
        temiz_df["xA_final"] = temiz_df[xa_kolonu].apply(guvenli_float)

    print("\nPassing verisi temizlendi.")
    print(f"Temizlenmiş oyuncu sayısı: {len(temiz_df)}")
    print(f"HTML içinde KP > 0 olan oyuncu sayısı: {len(temiz_df[temiz_df['KP'] > 0])}")
    print(f"HTML içindeki toplam KP: {temiz_df['KP'].sum()}")

    print("\nKP değeri en yüksek ilk 10 oyuncu:")
    print(
        temiz_df[["Player", "Squad", "Comp", "Cmp%", "KP", "xA_final"]]
        .sort_values(by="KP", ascending=False)
        .head(10)
    )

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
        (league_name, country_id, 1, SEASON)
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


def oyuncu_id_getir_veya_olustur(cursor, satir, country_id, team_id):
    player_name = temiz_metin(satir["Player"])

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
            temiz_metin(satir["Pos"]),
            None,
            team_id,
            None,
            0,
            75
        )
    )

    return cursor.fetchone()[0]


def stats_satiri_ekle_veya_guncelle(cursor, player_id, satir):
    competition = temiz_metin(satir["Comp"])

    cursor.execute(
        """
        SELECT id
        FROM player_stats
        WHERE player_id = %s
        AND season = %s
        AND competition = %s
        LIMIT 1;
        """,
        (player_id, SEASON, competition)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        stats_id = sonuc[0]

        cursor.execute(
            """
            UPDATE player_stats
            SET
                pass_accuracy = %s,
                key_passes = %s,
                xa = %s
            WHERE id = %s;
            """,
            (
                float(satir["Cmp%"]),
                int(satir["KP"]),
                float(satir["xA_final"]),
                stats_id
            )
        )

        return "updated"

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
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        (
            player_id,
            SEASON,
            competition,
            0,
            0,
            0,
            0,
            0,
            0,
            0,
            int(satir["KP"]),
            0,
            float(satir["Cmp%"]),
            0,
            0,
            0,
            0,
            0,
            float(satir["xA_final"])
        )
    )

    return "inserted"


def veritabani_key_passes_say(cursor):
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM player_stats
        WHERE key_passes > 0;
        """
    )

    return cursor.fetchone()[0]


def fbref_passing_verisini_veritabanina_aktar(dosya_yolu, limit=None):
    df = fbref_passing_html_oku(dosya_yolu)
    temiz_df = fbref_passing_verisini_temizle(df)

    if limit is not None:
        temiz_df = temiz_df.head(limit)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        onceki_sayi = veritabani_key_passes_say(cursor)

        islenen = 0
        guncellenen = 0
        eklenen = 0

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

            sonuc = stats_satiri_ekle_veya_guncelle(
                cursor,
                player_id,
                satir
            )

            if sonuc == "updated":
                guncellenen += 1
            elif sonuc == "inserted":
                eklenen += 1

            islenen += 1

        conn.commit()

        sonraki_sayi = veritabani_key_passes_say(cursor)

        cursor.close()

        print("\nAktarım tamamlandı.")
        print(f"İşlenen oyuncu sayısı: {islenen}")
        print(f"Güncellenen istatistik satırı: {guncellenen}")
        print(f"Yeni eklenen istatistik satırı: {eklenen}")
        print(f"Aktarım öncesi key_passes > 0: {onceki_sayi}")
        print(f"Aktarım sonrası key_passes > 0: {sonraki_sayi}")

    except Exception as e:
        conn.rollback()
        print("Passing verisi aktarılırken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


if __name__ == "__main__":
    fbref_passing_verisini_veritabanina_aktar(
        str(Path(__file__).resolve().parents[2] / "data" / "fbref_passing.html"),
        limit=None
    )