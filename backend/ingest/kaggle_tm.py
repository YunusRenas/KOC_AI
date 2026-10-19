"""Kaggle Transfermarkt veri setini indirir ve Parquet'e çevirir.

Kullanım:  python -m ingest.kaggle_tm           (yeni sürüm varsa indir)
           python -m ingest.kaggle_tm --zorla   (her durumda indir)

Çıktı: data_lake/parquet/kaggle_tm/<tablo>.parquet
       data_lake/parquet/kaggle_tm/_surum.json  (indirilen sürümün tarihi)
"""

import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ingest.paths import PARQUET_DIR
from ingest.runs import ingest_run


DATASET = "davidcariboo/player-scores"
HEDEF = PARQUET_DIR / "kaggle_tm"
SURUM_DOSYASI = HEDEF / "_surum.json"


def _api():
    from kaggle.api.kaggle_api_extended import KaggleApi

    api = KaggleApi()
    api.authenticate()
    return api


def uzak_surum_tarihi(api):
    sonuclar = api.dataset_list(search=DATASET.split("/")[1], user=DATASET.split("/")[0])

    for veri_seti in sonuclar:
        if veri_seti.ref == DATASET:
            return veri_seti.last_updated.replace(tzinfo=timezone.utc).isoformat()

    raise RuntimeError(f"{DATASET} Kaggle'da bulunamadı")


def yerel_surum_tarihi():
    if not SURUM_DOSYASI.exists():
        return None

    return json.loads(SURUM_DOSYASI.read_text(encoding="utf-8")).get("last_updated")


def csv_to_parquet(csv_klasoru, hedef_klasor):
    """Her CSV'yi DuckDB ile okuyup sıkıştırılmış Parquet olarak yazar.

    Önce geçici dosyaya yazılır, sonra yerine taşınır; yarım kalan bir
    dönüşüm eski sağlam dosyayı bozmaz. Dönen değer: {tablo: satır sayısı}.
    """

    hedef_klasor.mkdir(parents=True, exist_ok=True)
    sayilar = {}
    con = duckdb.connect()

    try:
        for csv in sorted(Path(csv_klasoru).glob("*.csv")):
            tablo = csv.stem
            gecici = hedef_klasor / f".{tablo}.parquet.tmp"
            con.execute(
                f"COPY (SELECT * FROM read_csv_auto(?, header=true, sample_size=-1)) "
                f"TO '{gecici.as_posix()}' (FORMAT parquet, COMPRESSION zstd);",
                [csv.as_posix()],
            )
            gecici.replace(hedef_klasor / f"{tablo}.parquet")
            sayilar[tablo] = con.execute(
                "SELECT count(*) FROM read_parquet(?);",
                [(hedef_klasor / f"{tablo}.parquet").as_posix()],
            ).fetchone()[0]
    finally:
        con.close()

    return sayilar


def calistir(zorla=False):
    api = _api()
    uzak = uzak_surum_tarihi(api)
    yerel = yerel_surum_tarihi()

    if not zorla and yerel == uzak:
        print(f"Zaten güncel (sürüm {uzak}).")
        return None

    with ingest_run("kaggle_tm", "download", DATASET) as run:
        gecici_klasor = Path(tempfile.mkdtemp(prefix="kaggle_tm_"))

        try:
            print(f"İndiriliyor: {DATASET} (sürüm {uzak}) ...")
            api.dataset_download_files(DATASET, path=str(gecici_klasor), unzip=True, quiet=False)

            print("Parquet'e çevriliyor ...")
            sayilar = csv_to_parquet(gecici_klasor, HEDEF)
            run.ok(len(sayilar))
        finally:
            shutil.rmtree(gecici_klasor, ignore_errors=True)

        SURUM_DOSYASI.write_text(
            json.dumps(
                {
                    "last_updated": uzak,
                    "downloaded_at": datetime.now(timezone.utc).isoformat(),
                    "rows": sayilar,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    for tablo, adet in sayilar.items():
        print(f"  {tablo:<20} {adet:>12,}")

    return sayilar


if __name__ == "__main__":
    calistir(zorla="--zorla" in sys.argv)
