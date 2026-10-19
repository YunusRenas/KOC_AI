import os
from pathlib import Path

import app_config  # noqa: F401  (.env değerlerini yükler)


# Ham sayfalar, indirilen dosyalar ve Parquet çıktıları burada durur.
# Git'e girmez; DATA_LAKE_DIR ile başka bir diske taşınabilir.
DATA_LAKE = Path(
    os.getenv("DATA_LAKE_DIR", Path(__file__).resolve().parent.parent / "data_lake")
)

CACHE_DIR = DATA_LAKE / "cache"
RAW_DIR = DATA_LAKE / "raw"
PARQUET_DIR = DATA_LAKE / "parquet"
DUCKDB_PATH = DATA_LAKE / "koc_ai.duckdb"
