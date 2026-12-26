from pathlib import Path
import os
import sys
import pandas as pd
from io import StringIO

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


def fbref_shooting_html_oku(dosya_yolu):
    with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
        html = dosya.read()

    html = html.replace("<!--", "")
    html = html.replace("-->", "")

    tablolar = pd.read_html(StringIO(html))

    df = tablolar[0]
    df = kolonlari_temizle(df)

    print("Shooting tablosu başarıyla okundu.")
    print(f"Toplam satır sayısı: {len(df)}")
    print("Kolonlar:")
    print(df.columns.tolist())

    return df


def fbref_shooting_verisini_temizle(df):
    secilecek_kolonlar = [
        "Player",
        "Squad",
        "Comp",
        "Sh",
        "SoT",
        "SoT%",
        "Sh/90",
        "SoT/90"
    ]

    temiz_df = df[secilecek_kolonlar].copy()

    temiz_df = temiz_df[temiz_df["Player"] != "Player"]

    sayisal_kolonlar = [
        "Sh",
        "SoT",
        "SoT%",
        "Sh/90",
        "SoT/90"
    ]

    for kolon in sayisal_kolonlar:
        temiz_df[kolon] = pd.to_numeric(
            temiz_df[kolon],
            errors="coerce"
        )

        temiz_df[kolon] = temiz_df[kolon].fillna(0)

    temiz_df["Sh"] = temiz_df["Sh"].astype(int)
    temiz_df["SoT"] = temiz_df["SoT"].astype(int)

    print("\nTemizlenmiş Shooting verisi:")
    print(temiz_df.head())

    print(f"\nTemizlenmiş oyuncu sayısı: {len(temiz_df)}")

    return temiz_df


def oyuncu_id_bul(cursor, player_name, squad_name):
    cursor.execute(
        """
        SELECT p.id
        FROM players p
        JOIN teams t ON p.current_team_id = t.id
        WHERE p.full_name = %s
        AND t.name = %s
        LIMIT 1;
        """,
        (player_name, squad_name)
    )

    sonuc = cursor.fetchone()

    if sonuc:
        return sonuc[0]

    return None


def shooting_verisini_guncelle(cursor, player_id, satir):
    cursor.execute(
        """
        UPDATE player_stats
        SET
            shots = %s,
            shots_on_target = %s
        WHERE player_id = %s
        AND season = %s
        AND competition = %s;
        """,
        (
            int(satir["Sh"]),
            int(satir["SoT"]),
            player_id,
            "2025/2026",
            satir["Comp"]
        )
    )


def fbref_shooting_verisini_veritabanina_aktar(dosya_yolu, limit=50):
    df = fbref_shooting_html_oku(dosya_yolu)
    temiz_df = fbref_shooting_verisini_temizle(df)

    if limit is not None:
        temiz_df = temiz_df.head(limit)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        guncellenen = 0
        bulunamayan = 0

        for _, satir in temiz_df.iterrows():
            player_id = oyuncu_id_bul(
                cursor,
                satir["Player"],
                satir["Squad"]
            )

            if player_id is None:
                bulunamayan += 1
                continue

            shooting_verisini_guncelle(cursor, player_id, satir)
            guncellenen += 1

        conn.commit()
        cursor.close()

        print("\nAktarım tamamlandı.")
        print(f"Güncellenen oyuncu sayısı: {guncellenen}")
        print(f"Bulunamayan oyuncu sayısı: {bulunamayan}")

    except Exception as e:
        conn.rollback()
        print("Shooting verisi aktarılırken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


if __name__ == "__main__":
    fbref_shooting_verisini_veritabanina_aktar(
        str(Path(__file__).resolve().parents[2] / "data" / "fbref_shooting.html"),
        limit=50
    )