from pathlib import Path
import pandas as pd
from io import StringIO


def sayiyi_temizle(deger):
    """
    Understat bazen xG/xA değerini şöyle veriyor:
    27.71+7.29
    15.86-2.14

    Biz ilk sayıyı alıyoruz:
    27.71
    15.86
    """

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


def understat_verisini_temizle(dosya_yolu):
    with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
        html = dosya.read()

    tablolar = pd.read_html(StringIO(html))
    df = tablolar[0]

    print("Ham tablo okundu.")
    print("Ham satır sayısı:", len(df))
    print("Ham kolonlar:")
    print(df.columns.tolist())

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

    # Toplam satırı varsa çıkaralım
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

    print("\nTemizlenmiş Understat verisi:")
    print(temiz_df)

    print("\nKontrol:")
    print("Oyuncu sayısı:", len(temiz_df))
    print("Toplam xG:", temiz_df["xG"].sum())
    print("Toplam xA:", temiz_df["xA"].sum())

    return temiz_df


if __name__ == "__main__":
    understat_verisini_temizle(
        str(Path(__file__).resolve().parents[2] / "data" / "understat_epl_2024.html")
    )