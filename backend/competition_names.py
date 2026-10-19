"""Turnuva referanslarını ('ENG1', 'tm:CL', 'fotmob:10216') okunur adlara çevirir."""

from functools import lru_cache

import duckdb

from ingest.leagues import BY_KEY
from ingest.paths import PARQUET_DIR


# Sık görülen kupalar: Türkçe adlar (Transfermarkt kodları)
TM_ADLARI = {
    "CL": "Şampiyonlar Ligi",
    "CLQ": "Şampiyonlar Ligi elemeleri",
    "EL": "Avrupa Ligi",
    "ELQ": "Avrupa Ligi elemeleri",
    "UCOL": "Konferans Ligi",
    "ECLQ": "Konferans Ligi elemeleri",
    "USC": "UEFA Süper Kupa",
    "KLUB": "Kulüpler Dünya Kupası",
    "FIWC": "Dünya Kupası",
    "EURO": "Avrupa Şampiyonası",
    "COPA": "Copa América",
    "AFCN": "Afrika Uluslar Kupası",
    "AFAC": "Asya Kupası",
    "UNL": "UEFA Uluslar Ligi",
    "FAC": "FA Cup",
    "CGB": "İngiltere Lig Kupası",
    "GBCS": "Community Shield",
    "CDR": "Kral Kupası",
    "SUC": "İspanya Süper Kupası",
    "CIT": "İtalya Kupası",
    "SCI": "İtalya Süper Kupası",
    "DFB": "DFB Kupası",
    "DFL": "Almanya Süper Kupası",
    "FRCH": "Fransa Süper Kupası",
    "POCP": "Portekiz Lig Kupası",
    "POSU": "Portekiz Süper Kupası",
    "TRP": "Türkiye Kupası",
    "TRS": "Türkiye Süper Kupası",
    "NLP": "Hollanda Kupası",
    "RUP": "Rusya Kupası",
    "GRP": "Yunanistan Kupası",
    "SFA": "İskoçya Kupası",
    "DKP": "Danimarka Kupası",
    "UKRP": "Ukrayna Kupası",
}


@lru_cache(maxsize=1)
def _kaggle_adlari():
    yol = PARQUET_DIR / "kaggle_tm" / "competitions.parquet"

    if not yol.exists():
        return {}

    satirlar = duckdb.sql(f"SELECT competition_id, name FROM '{yol.as_posix()}'").fetchall()

    # 'liga-portugal' → 'Liga Portugal'
    return {kod: " ".join(p.capitalize() for p in (ad or "").split("-")) for kod, ad in satirlar}


def competition_name(ref, yedek=None):
    if not ref:
        return yedek

    if ref in BY_KEY:
        return BY_KEY[ref].name

    if ref.startswith("tm:"):
        kod = ref[3:]
        return TM_ADLARI.get(kod) or _kaggle_adlari().get(kod) or yedek or kod

    return yedek or "Diğer turnuva"
