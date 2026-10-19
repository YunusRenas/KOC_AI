"""FotMob lig fikstürleri ve sonuçları (Elo için maç sonucu kaynağı).

Kaggle verisinde olmayan ligler (Avrupa 2. ligleri, küçük Balkan ligleri, Güney Amerika)
ve Kaggle'ın bittiği tarihten (Temmuz 2026) sonraki maçlar için kullanılır.

Kullanım:  python -m ingest.fotmob.fixtures              (takip edilen ligler + kıta kupaları)
           python -m ingest.fotmob.fixtures BUL1 --sezon 4

Lig başına sezon başına tek sayfa: tüm tarama birkaç dakika sürer.
Çıktı: data_lake/parquet/fotmob/fixtures/date=YYYY-MM-DD/<ANAHTAR>.parquet
"""

import logging
import sys
from urllib.parse import quote

from ingest.fotmob.parsers import ParseError, available_seasons, parse_league_fixtures
from ingest.http_client import FetchError, PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES
from ingest.parquet_store import write_snapshot
from ingest.runs import ingest_run


logger = logging.getLogger(__name__)

BASE = "https://www.fotmob.com"
GUN = 24 * 3600

# Ligleri birbirine bağlayan kıta kupaları (Elo için kritik). FotMob kimlikleri.
KITA_KUPALARI = {
    "CUP_UCL": 42,          # UEFA Şampiyonlar Ligi
    "CUP_UEL": 73,          # UEFA Avrupa Ligi
    "CUP_UECL": 10216,      # UEFA Konferans Ligi
    "CUP_LIB": 45,          # Copa Libertadores
    "CUP_SUD": 299,         # Copa Sudamericana
}


def lig_adresi(fotmob_id, sezon=None):
    adres = f"{BASE}/leagues/{fotmob_id}/overview/x"
    return f"{adres}?season={quote(sezon, safe='')}" if sezon else adres


def collect(anahtar, fotmob_id, client, run, sezon_sayisi=4):
    """Son `sezon_sayisi` sezonun maçları. Biten sezonlar uzun süre önbellekte tutulur."""

    ilk = client.get_text(lig_adresi(fotmob_id), max_age=GUN)
    sezonlar = available_seasons(ilk)[:sezon_sayisi]
    satirlar = []

    for i, sezon in enumerate(sezonlar):
        try:
            html = ilk if i == 0 else client.get_text(lig_adresi(fotmob_id, sezon), max_age=30 * GUN)
            _, maclar = parse_league_fixtures(html)
        except (FetchError, ParseError) as hata:
            run.failed(f"{anahtar} {sezon}: {hata}")
            continue

        for m in maclar:
            satirlar.append({**m, "competition_key": anahtar, "season": m["season"] or sezon})

        run.ok()

    return satirlar


def hedefler(anahtarlar=None):
    tum = {lg.key: lg.fotmob_id for lg in LEAGUES if lg.fotmob_id}
    tum.update(KITA_KUPALARI)
    return {k: v for k, v in tum.items() if not anahtarlar or k in anahtarlar}


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sezon_sayisi = 4
    if "--sezon" in argv:
        i = argv.index("--sezon")
        sezon_sayisi = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]

    secilen = hedefler(argv or None)
    client = PoliteHttpClient(min_delay=2.0)

    for anahtar, fotmob_id in secilen.items():
        with ingest_run("fotmob", "fixtures", anahtar) as run:
            satirlar = collect(anahtar, fotmob_id, client, run, sezon_sayisi)
            write_snapshot(satirlar, "fotmob", "fixtures", anahtar)

        biten = sum(1 for s in satirlar if s["finished"])
        print(f"{anahtar}: {len(satirlar)} maç ({biten} sonuçlu), {run.items_failed} hata")


if __name__ == "__main__":
    main(sys.argv[1:])
