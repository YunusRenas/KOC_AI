"""Turnuva referanslarını ('ENG1', 'tm:CL', 'fotmob:10216') okunur adlara çevirir."""

from functools import lru_cache

import duckdb

from ingest.leagues import BY_KEY
from ingest.paths import PARQUET_DIR


# Sık görülen kupaların İngilizce adları (Transfermarkt kodları). Arayüz bu kodları
# kendi dil sözlüğünden çevirir (frontend/src/i18n → domain.competition); buradaki ad,
# sözlükte olmayan durumlar için yedektir.
TM_ADLARI = {
    "CL": "Champions League", "CLQ": "Champions League qualifying", "EL": "Europa League",
    "ELQ": "Europa League qualifying", "UCOL": "Conference League", "ECLQ": "Conference League qualifying",
    "USC": "UEFA Super Cup", "KLUB": "Club World Cup", "FIWC": "World Cup", "EURO": "European Championship",
    "COPA": "Copa América", "AFCN": "Africa Cup of Nations", "AFAC": "Asian Cup", "UNL": "UEFA Nations League",
    "FAC": "FA Cup", "CGB": "EFL Cup", "GBCS": "Community Shield", "CDR": "Copa del Rey",
    "SUC": "Supercopa de España", "CIT": "Coppa Italia", "SCI": "Supercoppa Italiana", "DFB": "DFB-Pokal",
    "DFL": "DFL-Supercup", "FRCH": "Trophée des Champions", "POCP": "Taça da Liga", "POSU": "Supertaça",
    "TRP": "Turkish Cup", "TRS": "Turkish Super Cup", "NLP": "KNVB Cup", "RUP": "Russian Cup",
    "GRP": "Greek Cup", "SFA": "Scottish Cup", "DKP": "Danish Cup", "UKRP": "Ukrainian Cup",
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

    return yedek or "Other competition"
