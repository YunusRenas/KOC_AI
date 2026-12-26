from pathlib import Path
import pandas as pd
from io import StringIO


def understat_html_kontrol_et(dosya_yolu):
    try:
        with open(dosya_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
            html = dosya.read()

        print("Dosya uzunluğu:", len(html))
        print("table var mı?:", "<table" in html)
        print("Mohamed Salah var mı?:", "Mohamed Salah" in html)
        print("xG var mı?:", "xG" in html)
        print("xA var mı?:", "xA" in html)

        tablolar = pd.read_html(StringIO(html))

        print("\nBulunan tablo sayısı:", len(tablolar))

        for i, tablo in enumerate(tablolar):
            print("\n======================")
            print(f"TABLO {i}")
            print("======================")
            print("Satır sayısı:", len(tablo))
            print("Kolonlar:")
            print(tablo.columns.tolist())
            print("\nİlk 5 satır:")
            print(tablo.head())

    except Exception as e:
        print("Understat HTML okunamadı.")
        print(repr(e))


if __name__ == "__main__":
    understat_html_kontrol_et(
        str(Path(__file__).resolve().parents[2] / "data" / "understat_epl_2024.html")
    )