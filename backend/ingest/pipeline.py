"""Tüm veri toplama zincirini sırayla çalıştırır.

Kullanım:
    python -m ingest.pipeline haftalik            (tüm ligler: kadro + oyuncu + sakatlık + yükleme)
    python -m ingest.pipeline haftalik BUL1 SRB1  (sadece seçilen ligler)
    python -m ingest.pipeline gunluk              (sadece FotMob kadroları: güncel sakatlık durumu)

Bir lig veya adım hata verirse kaydedilir ve zincir sonraki ligle devam eder;
hatalar /api/v2/data/health ucunda görünür.
"""

import logging
import sys

from db import get_connection
from ingest import kaggle_tm, loader
from ingest.fotmob import collector as fotmob
from ingest.http_client import PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES, sync_competitions
from ingest.transfermarkt import collector as transfermarkt


logger = logging.getLogger(__name__)


def _guvenli(adim, fonksiyon, *args, **kwargs):
    try:
        fonksiyon(*args, **kwargs)
        return True
    except Exception:
        logger.exception("%s başarısız", adim)
        return False


def haftalik(league_keys=None):
    ligler = league_keys or [lg.key for lg in LEAGUES]
    tm_istemci = PoliteHttpClient(min_delay=3.0)
    fm_istemci = PoliteHttpClient(min_delay=2.0)

    _guvenli("kaggle", kaggle_tm.calistir)

    for key in ligler:
        lig = BY_KEY[key]
        logger.info("=== %s (%s) ===", key, lig.name)

        if lig.tm_code:
            _guvenli(f"{key} tm kadro", transfermarkt.run_squads, [key], tm_istemci)

        if lig.fotmob_id:
            _guvenli(f"{key} fotmob", fotmob.run_league, key, fm_istemci)

        if lig.tm_code:
            _guvenli(f"{key} tm sakatlık", transfermarkt.run_injuries, [key], tm_istemci)

        _guvenli(f"{key} yükleme", _yukle, key)


def gunluk(league_keys=None):
    ligler = league_keys or [lg.key for lg in LEAGUES if lg.fotmob_id]
    fm_istemci = PoliteHttpClient(min_delay=2.0)

    for key in ligler:
        if BY_KEY[key].fotmob_id:
            _guvenli(f"{key} fotmob kadro", fotmob.run_league, key, fm_istemci, sadece_kadro=True)
            _guvenli(f"{key} yükleme", _yukle, key)


def _yukle(key):
    conn = get_connection()

    try:
        sync_competitions(conn)
        loader.load_league(conn, key)
    finally:
        conn.close()


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if not argv or argv[0] not in ("haftalik", "gunluk"):
        print(__doc__)
        return

    ligler = argv[1:] or None
    bilinmeyen = [k for k in (ligler or []) if k not in BY_KEY]

    if bilinmeyen:
        print("Bilinmeyen lig anahtarı: " + ", ".join(bilinmeyen))
        return

    (haftalik if argv[0] == "haftalik" else gunluk)(ligler)


if __name__ == "__main__":
    main(sys.argv[1:])
