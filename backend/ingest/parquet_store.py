from datetime import date

import pandas as pd

from ingest.paths import PARQUET_DIR


def snapshot_path(source, dataset, key, gun=None):
    """data_lake/parquet/<source>/<dataset>/date=YYYY-MM-DD/<key>.parquet"""

    gun = gun or date.today()
    return PARQUET_DIR / source / dataset / f"date={gun.isoformat()}" / f"{key}.parquet"


def write_snapshot(rows, source, dataset, key, gun=None):
    """Satırları o günün anlık görüntüsü olarak yazar. Geçici dosya + taşıma ile atomik."""

    yol = snapshot_path(source, dataset, key, gun)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".parquet.tmp")
    pd.DataFrame(rows).to_parquet(gecici, index=False)
    gecici.replace(yol)
    return yol


def latest_snapshot(source, dataset, key):
    """En yeni tarihli anlık görüntünün yolu; yoksa None."""

    klasor = PARQUET_DIR / source / dataset

    if not klasor.exists():
        return None

    adaylar = sorted(klasor.glob(f"date=*/{key}.parquet"))

    return adaylar[-1] if adaylar else None
