from pathlib import Path
import os
import pandas as pd


CSV_DOSYASI = str(Path(__file__).resolve().parents[2] / "data" / "understat_epl_2024_full.csv")


def csv_dosyasini_oku(dosya_yolu):
    print("CSV dosyası kontrol ediliyor:")
    print(dosya_yolu)

    if not os.path.exists(dosya_yolu):
        print("CSV dosyası bulunamadı.")
        return None

    print("\nDosya bulundu.")

    print("\nİlk 10 ham satır:")
    with open(dosya_yolu, "r", encoding="utf-8-sig", errors="ignore") as dosya:
        for i in range(10):
            satir = dosya.readline()
            print(f"{i + 1}: {satir.rstrip()}")

    ayiricilar = [";", "\t", ","]

    for ayirici in ayiricilar:
        try:
            print("\nDenenen ayırıcı:", repr(ayirici))

            df = pd.read_csv(
                dosya_yolu,
                sep=ayirici,
                encoding="utf-8-sig",
                engine="python"
            )

            print("Okunan kolon sayısı:", len(df.columns))
            print("Okunan satır sayısı:", len(df))

            if len(df.columns) > 1:
                print("\nCSV başarıyla okundu.")
                print("Kullanılan ayırıcı:", repr(ayirici))

                print("\nKolonlar:")
                print(df.columns.tolist())

                print("\nİlk 10 satır:")
                print(df.head(10))

                print("\nKontrol:")
                print("Player kolonu var mı?:", "Player" in df.columns)
                print("Team kolonu var mı?:", "Team" in df.columns)
                print("xG kolonu var mı?:", "xG" in df.columns)
                print("xA kolonu var mı?:", "xA" in df.columns)

                return df

        except Exception as e:
            print("Bu ayırıcı ile okunamadı:")
            print(repr(e))

    print("\nCSV hiçbir ayırıcıyla düzgün okunamadı.")
    return None


if __name__ == "__main__":
    csv_dosyasini_oku(CSV_DOSYASI)