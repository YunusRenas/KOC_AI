"""FotMob maç detayları: diziliş, ilk 11, goller/kartlar, şut haritası, eksik oyuncular.

Rakip analizi (Aşama 7) bu veriyle çalışır. Lig sayfasındaki fikstürden bitmiş maçlar
bulunur, her maçın normal sayfası okunur (/api uçları değil). Biten maç değişmediği için
bir kez indirilen sayfa bir yıl önbellekte kalır: haftalık çalıştırmada sadece yeni
oynanan maçlar indirilir.

Kullanım:  python -m ingest.fotmob.matches                (takip edilen tüm ligler, son 2 sezon)
           python -m ingest.fotmob.matches TUR1 SRB1 --sezon 2

Çıktı: data_lake/parquet/fotmob/match_<veri>/date=YYYY-MM-DD/<LIG>.parquet
       veri: info, teams, lineups, events, shots, unavailable, player_stats, touches
"""

import logging
import sys
from datetime import date

from ingest.fotmob.fixtures import BASE, GUN, collect as fikstur_topla
from ingest.fotmob.oyuncu_mac import parse_heatmap
from ingest.fotmob.parsers import ParseError, parse_match
from ingest.http_client import FetchError, PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES
from ingest.parquet_store import write_snapshot
from ingest.runs import ingest_run


logger = logging.getLogger(__name__)

VERILER = ("teams", "lineups", "events", "shots", "unavailable", "player_stats", "touches")

SEZON_SAYISI = 2


def mac_adresi(match_id):
    return f"{BASE}/match/{match_id}"


def collect(key, client, run, sezon_sayisi=SEZON_SAYISI):
    """Ligin son `sezon_sayisi` sezonundaki bitmiş maçlar → {veri: [satır]}."""

    lig = BY_KEY[key]
    # Lig sayfası 1 gün önbellekte: fikstür toplayıcısıyla aynı gün çalışınca tekrar indirilmez
    fikstur = fikstur_topla(key, lig.fotmob_id, client, run, sezon_sayisi)
    bitenler = sorted((m for m in fikstur if m["finished"]), key=lambda m: m["date"] or date.min)
    sonuc = {"info": [], **{v: [] for v in VERILER}}

    for m in bitenler:
        try:
            veri = parse_match(client.get_text(mac_adresi(m["match_id"]), max_age=365 * GUN))
        except (FetchError, ParseError) as hata:
            run.failed(f"{key} maç {m['match_id']}: {hata}")
            continue

        sonuc["info"].append({**veri["match"], "competition_key": key, "season": m["season"]})

        for v in VERILER:
            if v in veri:
                sonuc[v].extend(veri[v])

        yol = veri["match"].get("heatmap_path")

        if yol:
            esleme = {r["opta_id"]: r["player_fotmob_id"] for r in veri["player_stats"] if r["opta_id"]}

            try:
                satirlar, eslesmeyen = parse_heatmap(client.get_text(BASE + yol, max_age=365 * GUN), esleme, m["match_id"])
            except FetchError as hata:
                # 404: FotMob bu maça ısı haritası yayınlamamış (kalıcı) → hata değil
                if hata.status_code == 404:
                    run.skipped(f"{key} maç {m['match_id']}: ısı haritası kaynakta yok")
                else:
                    run.failed(f"{key} maç {m['match_id']} ısı haritası: {hata}")
            except ParseError as hata:
                run.failed(f"{key} maç {m['match_id']} ısı haritası: {hata}")
            else:
                sonuc["touches"].extend(satirlar)

                if eslesmeyen:
                    logger.warning("%s maç %s: %d ısı haritası oyuncusu eşleşmedi", key, m["match_id"], eslesmeyen)

        run.ok()

    if bitenler and not sonuc["player_stats"]:
        run.skipped(f"{key}: maç başı oyuncu istatistiği kaynakta yok")

    return sonuc


def run_league(key, client, sezon_sayisi=SEZON_SAYISI):
    with ingest_run("fotmob", "matches", key) as run:
        sonuc = collect(key, client, run, sezon_sayisi)

        for veri, satirlar in sonuc.items():
            write_snapshot(satirlar, "fotmob", f"match_{veri}", key)

    logger.info("%s: %d maç, %d hata", key, len(sonuc["info"]), run.items_failed)
    return sonuc


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sezon_sayisi = SEZON_SAYISI
    if "--sezon" in argv:
        i = argv.index("--sezon")
        sezon_sayisi = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]

    anahtarlar = argv or [lg.key for lg in LEAGUES if lg.fotmob_id]
    client = PoliteHttpClient(min_delay=2.0)

    for key in anahtarlar:
        try:
            run_league(key, client, sezon_sayisi)
        except Exception:
            logger.exception("%s maç detayları başarısız", key)


if __name__ == "__main__":
    main(sys.argv[1:])
