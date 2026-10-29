"""FotMob toplayıcı.

Kullanım:
    python -m ingest.fotmob.collector BUL1 SRB1      (ligin takımları → kadrolar → oyuncu sayfaları)
    python -m ingest.fotmob.collector --hepsi
    python -m ingest.fotmob.collector BUL1 --sadece-kadro   (oyuncu sayfalarına girmeden, hızlı)

Çıktı (data_lake/parquet/fotmob/<veri>/date=YYYY-MM-DD/<LIG>.parquet):
    squads        kadro listesi (doğum tarihi, pozisyon, değer, sakatlık durumu)
    profiles      oyuncu profili
    season_stats  güncel sezon istatistikleri (per-90 + yüzdelik, JSON)
    matches       son maçlar (dakika, gol, asist, reyting)
    shots         şut haritası (x, y, xG)
    positions     sahadaki pozisyon dağılımı
"""

import json
import logging
import sys
from datetime import datetime, timezone

from ingest.fotmob.parsers import (
    ParseError, parse_league_teams, parse_player, parse_team_squad, team_offers_squad,
)
from ingest.http_client import FetchError, PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES
from ingest.parquet_store import write_snapshot
from ingest.runs import ingest_run


logger = logging.getLogger(__name__)

BASE = "https://www.fotmob.com"
GUN = 24 * 3600
KADRO_MAX_AGE = 3 * GUN
OYUNCU_MAX_AGE = 6 * GUN

OYUNCU_VERILERI = ("profiles", "season_stats", "matches", "shots", "positions")


def _simdi():
    return datetime.now(timezone.utc).isoformat()


def collect_squads(league, client, run):
    takimlar = parse_league_teams(
        client.get_text(f"{BASE}/leagues/{league.fotmob_id}/overview/x", max_age=KADRO_MAX_AGE)
    )

    if not takimlar:
        raise RuntimeError(f"{league.key}: lig sayfasında takım bulunamadı")

    satirlar = []

    for takim in takimlar:
        try:
            oyuncular = parse_team_squad(
                client.get_text(f"{BASE}/teams/{takim['fotmob_id']}/squad/x", max_age=KADRO_MAX_AGE)
            )
        except (FetchError, ParseError) as hata:
            if _kadro_sunulmuyor(takim, client):
                run.skipped(f"{takim['name']}: FotMob kadro sunmuyor")
            else:
                run.failed(f"{takim['name']}: {hata}")
            continue

        for oyuncu in oyuncular:
            satirlar.append({
                **oyuncu,
                "team_fotmob_id": oyuncu["team_fotmob_id"] or takim["fotmob_id"],
                "team_name": takim["name"],
                "competition_key": league.key,
                "scraped_at": _simdi(),
            })

        run.ok()

    return satirlar


def _kadro_sunulmuyor(takim, client):
    """Kadro sayfası açılmadığında: FotMob bu takım için kadro sekmesi hiç yayınlamıyor mu?

    Küçük liglerde (TUR2, MKD1, ...) kadro sayfası HTTP 500 verir ama takımın ana sayfası açılır
    ve orada 'squad' sekmesi yoktur. Bu bir hata değil, kaynağın kapsam sınırıdır.
    """

    try:
        return not team_offers_squad(
            client.get_text(f"{BASE}/teams/{takim['fotmob_id']}/overview/x", max_age=KADRO_MAX_AGE)
        )
    except (FetchError, ParseError):
        return False


def collect_players(player_ids, client, run, max_age=OYUNCU_MAX_AGE):
    """Oyuncu sayfalarını okur → {veri_adı: satır listesi}."""

    sonuc = {ad: [] for ad in OYUNCU_VERILERI}

    for fotmob_id in player_ids:
        try:
            oyuncu = parse_player(
                client.get_text(f"{BASE}/players/{fotmob_id}/x", max_age=max_age)
            )
        except (FetchError, ParseError) as hata:
            run.failed(f"{fotmob_id}: {hata}")
            continue

        zaman = _simdi()
        sonuc["profiles"].append({**oyuncu["profile"], "scraped_at": zaman})

        sezon = oyuncu["season_stats"]
        sonuc["season_stats"].append({
            **sezon,
            # İstatistik sayısı lige göre değiştiği için JSON metni olarak saklanır
            "stats": json.dumps(sezon["stats"], ensure_ascii=False),
            "scraped_at": zaman,
        })

        sonuc["matches"] += oyuncu["matches"]
        sonuc["shots"] += oyuncu["shots"]
        sonuc["positions"] += oyuncu["positions"]
        run.ok()

    return sonuc


def run_league(key, client, sadece_kadro=False):
    league = BY_KEY[key]

    if not league.fotmob_id:
        print(f"{key}: FotMob kimliği yok, atlandı")
        return

    with ingest_run("fotmob", "squads", key) as run:
        kadro = collect_squads(league, client, run)
        write_snapshot(kadro, "fotmob", "squads", key)

    print(f"{key}: {len(kadro)} oyuncu, {run.items_ok} takım ok, {run.items_failed} hata, "
          f"{run.items_skipped} takımın kadrosu FotMob'da yok")

    if sadece_kadro:
        return

    oyuncu_idleri = list(dict.fromkeys(s["fotmob_id"] for s in kadro))

    with ingest_run("fotmob", "players", key) as run:
        veriler = collect_players(oyuncu_idleri, client, run)

        for ad, satirlar in veriler.items():
            write_snapshot(satirlar, "fotmob", ad, key)

    print(
        f"{key}: {run.items_ok}/{len(oyuncu_idleri)} oyuncu sayfası, "
        f"{len(veriler['matches'])} maç, {len(veriler['shots'])} şut, {run.items_failed} hata"
    )


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sadece_kadro = "--sadece-kadro" in argv
    ligler = [a for a in argv if not a.startswith("--")]

    if "--hepsi" in argv:
        ligler = [lg.key for lg in LEAGUES if lg.fotmob_id]

    if not ligler:
        print(__doc__)
        return

    bilinmeyen = [k for k in ligler if k not in BY_KEY]

    if bilinmeyen:
        print("Bilinmeyen lig anahtarı: " + ", ".join(bilinmeyen))
        return

    client = PoliteHttpClient(min_delay=2.0)

    for key in ligler:
        run_league(key, client, sadece_kadro=sadece_kadro)


if __name__ == "__main__":
    main(sys.argv[1:])
