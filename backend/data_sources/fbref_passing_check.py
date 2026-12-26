from pathlib import Path
import pandas as pd
from io import StringIO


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


def passing_verisini_kontrol_et(dosya_yolu):
    with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
        html = dosya.read()

    html = html.replace("<!--", "")
    html = html.replace("-->", "")

    tablolar = pd.read_html(StringIO(html))
    df = tablolar[0]
    df = kolonlari_temizle(df)

    print("Passing tablosu okundu.")
    print("Kolonlar:")
    print(df.columns.tolist())

    print("\n--- KOLON KONTROLÜ ---")

    kontrol_kolonlari = [
        "Cmp",
        "Att",
        "Cmp%",
        "KP",
        "1/3",
        "PPA",
        "CrsPA",
        "A-xAG"
    ]

    for kolon in kontrol_kolonlari:
        if kolon in df.columns:
            sayisal = pd.to_numeric(df[kolon], errors="coerce").fillna(0)

            print(f"\nKolon: {kolon}")
            print(f"Toplam: {sayisal.sum()}")
            print(f"0'dan büyük oyuncu sayısı: {len(sayisal[sayisal > 0])}")
            print(f"En yüksek 5 değer:")
            print(sayisal.sort_values(ascending=False).head())
        else:
            print(f"\nKolon bulunamadı: {kolon}")


if __name__ == "__main__":
    passing_verisini_kontrol_et(
        str(Path(__file__).resolve().parents[2] / "data" / "fbref_passing.html")
    )