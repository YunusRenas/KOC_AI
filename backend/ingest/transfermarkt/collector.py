"""Transfermarkt toplayıcı.

Kullanım:
    python -m ingest.transfermarkt.collector squads BUL1 SRB1    (ligin kulüpleri + detaylı kadrolar)
    python -m ingest.transfermarkt.collector injuries BUL1       (o ligdeki oyuncuların sakatlık geçmişi)
    python -m ingest.transfermarkt.collector squads --hepsi

Çıktı: data_lake/parquet/transfermarkt/{squads,injuries}/date=YYYY-MM-DD/<LIG>.parquet
Her lig için core.ingest_runs'a bir kayıt düşer.
"""

import logging
import sys
from datetime import datetime, timezone

import pandas as pd

from ingest.http_client import FetchError, PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES
from ingest.parquet_store import latest_snapshot, write_snapshot
from ingest.runs import ingest_run
from ingest.transfermarkt.parsers import (
    injury_page_count,
    parse_competition_clubs,
    parse_injured_list,
    parse_injuries,
    parse_squad,
)


logger = logging.getLogger(__name__)

BASE = "https://www.transfermarkt.com"
GUN = 24 * 3600

# Önbellek süreleri: aynı sayfa bu süre dolmadan tekrar istenmez.
KADRO_MAX_AGE = 6 * GUN
SAKATLIK_MAX_AGE = 7 * GUN


def _simdi():
    return datetime.now(timezone.utc).isoformat()


def collect_squads(league, client, run):
    """Bir ligin bütün kulüplerinin detaylı kadrosu → satır listesi."""

    kulupler = parse_competition_clubs(
        client.get_text(f"{BASE}/x/startseite/wettbewerb/{league.tm_code}", max_age=KADRO_MAX_AGE)
    )

    if not kulupler:
        raise RuntimeError(f"{league.key}: lig sayfasında kulüp bulunamadı")

    satirlar = []

    for kulup in kulupler:
        url = f"{BASE}/{kulup['slug']}/kader/verein/{kulup['tm_id']}/plus/1"

        try:
            oyuncular = parse_squad(client.get_text(url, max_age=KADRO_MAX_AGE))
        except FetchError as hata:
            run.failed(hata)
            continue

        if not oyuncular:
            run.failed(f"{kulup['name']}: kadro boş geldi")
            continue

        for oyuncu in oyuncular:
            satirlar.append({
                **oyuncu,
                "club_tm_id": kulup["tm_id"],
                "club_name": kulup["name"],
                "competition_key": league.key,
                "scraped_at": _simdi(),
            })

        run.ok()

    return satirlar


def collect_club_squad(club_tm_id, club_name, competition_key, client, max_age):
    """Tek kulübün detaylı kadrosu (günlük hafif güncelleme için) → collect_squads ile aynı satırlar."""

    oyuncular = parse_squad(client.get_text(f"{BASE}/x/kader/verein/{club_tm_id}/plus/1", max_age=max_age))

    if not oyuncular:
        raise RuntimeError(f"{club_name}: kadro boş geldi")

    return [{**o, "club_tm_id": club_tm_id, "club_name": club_name, "competition_key": competition_key,
             "scraped_at": _simdi()} for o in oyuncular]


def collect_league_injured(league, client):
    """Ligin Transfermarkt 'sakat oyuncular' listesi → tm_id kümesi (lig başına tek sayfa)."""

    return set(parse_injured_list(
        client.get_text(f"{BASE}/x/verletztespieler/wettbewerb/{league.tm_code}", max_age=GUN)
    ))


def collect_injuries(player_ids, client, run, max_age=SAKATLIK_MAX_AGE):
    """Oyuncu kimlikleri → sakatlık kayıtları. Sayfalamayı takip eder."""

    satirlar = []

    for tm_id in player_ids:
        url = f"{BASE}/x/verletzungen/spieler/{tm_id}"

        try:
            html = client.get_text(url, max_age=max_age)
            kayitlar = parse_injuries(html)

            for sayfa in range(2, injury_page_count(html) + 1):
                kayitlar += parse_injuries(
                    client.get_text(f"{url}/page/{sayfa}", max_age=max_age)
                )
        except FetchError as hata:
            run.failed(hata)
            continue

        for kayit in kayitlar:
            satirlar.append({**kayit, "player_tm_id": tm_id, "scraped_at": _simdi()})

        run.ok()

    return satirlar


def run_squads(league_keys, client=None):
    client = client or PoliteHttpClient()

    for key in league_keys:
        league = BY_KEY[key]

        if not league.tm_code:
            logger.warning("%s: Transfermarkt kodu yok, atlandı", key)
            continue

        with ingest_run("transfermarkt", "squads", key) as run:
            satirlar = collect_squads(league, client, run)
            yol = write_snapshot(satirlar, "transfermarkt", "squads", key)

        print(f"{key}: {len(satirlar)} oyuncu, {run.items_ok} kulüp ok, {run.items_failed} hata → {yol.name}")


def run_injuries(league_keys, client=None):
    client = client or PoliteHttpClient()

    for key in league_keys:
        kadro = latest_snapshot("transfermarkt", "squads", key)

        if kadro is None:
            print(f"{key}: önce 'squads' çalıştırılmalı, atlandı")
            continue

        oyuncular = pd.read_parquet(kadro, columns=["tm_id"])["tm_id"].drop_duplicates().tolist()

        with ingest_run("transfermarkt", "injuries", key) as run:
            satirlar = collect_injuries(oyuncular, client, run)
            write_snapshot(satirlar, "transfermarkt", "injuries", key)

        print(f"{key}: {len(oyuncular)} oyuncu tarandı, {len(satirlar)} sakatlık kaydı, {run.items_failed} hata")


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if len(argv) < 2 or argv[0] not in ("squads", "injuries"):
        print(__doc__)
        return

    is_tipi, ligler = argv[0], argv[1:]

    if ligler == ["--hepsi"]:
        ligler = [lg.key for lg in LEAGUES if lg.tm_code]

    bilinmeyen = [k for k in ligler if k not in BY_KEY]

    if bilinmeyen:
        print("Bilinmeyen lig anahtarı: " + ", ".join(bilinmeyen))
        return

    (run_squads if is_tipi == "squads" else run_injuries)(ligler)


if __name__ == "__main__":
    main(sys.argv[1:])
