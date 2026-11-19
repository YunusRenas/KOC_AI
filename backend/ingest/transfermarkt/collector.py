"""Transfermarkt toplayıcı.

Kullanım:
    python -m ingest.transfermarkt.collector squads BUL1 SRB1    (ligin kulüpleri + detaylı kadrolar)
    python -m ingest.transfermarkt.collector injuries BUL1       (akıllı: yalnız değişmiş olması muhtemel oyuncular)
    python -m ingest.transfermarkt.collector injuries --tam BUL1 (ligdeki herkesin sakatlık geçmişi)
    python -m ingest.transfermarkt.collector squads --hepsi

Çıktı: data_lake/parquet/transfermarkt/{squads,injuries}/date=YYYY-MM-DD/<LIG>.parquet
Her lig için core.ingest_runs'a bir kayıt düşer.
"""

import logging
import sys
from collections import Counter
from datetime import date, datetime, timezone
from functools import lru_cache

import pandas as pd

from ingest.http_client import FetchError, PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES
from ingest.parquet_store import latest_snapshot, write_snapshot
from ingest.runs import ingest_run
from ingest.transfermarkt import secim
from ingest.transfermarkt.parsers import (
    injury_page_count,
    parse_competition_clubs,
    parse_injured_returns,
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
    """Ligin Transfermarkt 'sakat oyuncular' listesi → {tm_id: tahmini dönüş} (lig başına tek sayfa)."""

    return parse_injured_returns(
        client.get_text(f"{BASE}/x/verletztespieler/wettbewerb/{league.tm_code}", max_age=GUN)
    )


def collect_injuries(player_ids, client, run, max_age=SAKATLIK_MAX_AGE, basarili=None):
    """Oyuncu kimlikleri → sakatlık kayıtları. Sayfalamayı takip eder.

    `basarili` kümesi verilirse sayfası sorunsuz indirilen oyuncular ona eklenir.
    """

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

        if basarili is not None:
            basarili.add(tm_id)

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


@lru_cache(maxsize=4)
def _fotmob_sakat_tm(bugun):
    """FotMob'a göre son 14 günde sakat görünen oyuncuların TM kimlikleri (gün başına bir kez hesaplanır)."""

    return frozenset(secim.fotmob_to_tm(secim.fotmob_sakat_fotmob_idleri(bugun)))


def _injury_url(tm_id):
    return f"{BASE}/x/verletzungen/spieler/{tm_id}"


def _isaretler(key, client, onceki, bugun):
    """Değişim işaretleri; biri alınamazsa uyarı yazılır ve o işaret boş sayılır.

    TM sakat listesi alınabilirse açık kayıtlarla karşılaştırılır: listeye yeni giren ya da dönüş tarihi
    değişen → 'tm_listesi', bizde açık ama listeden çıkmış (iyileşmiş) → 'acik'. Liste alınamazsa
    bütün açık sakatlıklar indirilir.
    """

    isaretler = {}

    try:
        isaretler["fotmob"] = set(_fotmob_sakat_tm(bugun))
    except Exception as hata:
        logger.warning("%s: fotmob işareti alınamadı: %s", key, hata)
        isaretler["fotmob"] = set()

    try:
        liste = collect_league_injured(BY_KEY[key], client)
        isaretler["tm_listesi"], isaretler["acik"] = secim.tm_liste_isaretleri(onceki, liste, bugun)
    except Exception as hata:
        logger.warning("%s: tm_listesi işareti alınamadı, bütün açık sakatlıklar indirilecek: %s", key, hata)
        isaretler["tm_listesi"] = set()
        isaretler["acik"] = secim.acik_sakatliklar(onceki, bugun)

    return isaretler


def run_injuries(league_keys, client=None, tam=False, bugun=None):
    """Sakatlık geçmişleri. Varsayılan akıllı mod: yalnız değişmiş olması muhtemel oyuncular + kadronun 1/12'si
    indirilir, lig dosyası önceki görüntüyle birleştirilerek tam yazılır. `tam=True` herkesi indirir."""

    client = client or PoliteHttpClient()
    bugun = bugun or date.today()

    for key in league_keys:
        kadro_yolu = latest_snapshot("transfermarkt", "squads", key)

        if kadro_yolu is None:
            print(f"{key}: önce 'squads' çalıştırılmalı, atlandı")
            continue

        kadro = [int(i) for i in pd.read_parquet(kadro_yolu, columns=["tm_id"])["tm_id"].drop_duplicates()]
        onceki_yolu = latest_snapshot("transfermarkt", "injuries", key)
        onceki = pd.read_parquet(onceki_yolu) if onceki_yolu is not None else None
        kontroller = secim.kontrolleri_oku(key)

        def cache_yolu(i):
            return client._cache_path(_injury_url(i))

        if kontroller is None:
            # Önbellek tarihleri yalnız önceki tam dosya varken başlangıç sayılır; yoksa (ilk tarama yarıda
            # kalmışsa) önbellekteki oyuncular dosyaya hiç girmezdi.
            kontroller = secim.ilk_kontroller(
                kadro, cache_yolu, ust_sinir=pd.Timestamp(onceki_yolu.stat().st_mtime, unit="s", tz="UTC")
            ) if onceki is not None else {}

        if tam:
            secilen = {i: "tam" for i in kadro}
        else:
            isaretler = _isaretler(key, client, onceki, bugun)
            # Günlük (HAFIF) güncelleme sayfayı son kontrolden sonra yeniden indirdiyse o taze sayfa da alınır
            isaretler["onbellek"] = secim.onbellekte_yenilenenler(kontroller, cache_yolu)
            secilen = secim.secilecekler(kadro, isaretler, kontroller)

        basarili = set()
        onbellekten = [i for i, neden in secilen.items() if neden == "onbellek"]
        agdan = [i for i, neden in secilen.items() if neden != "onbellek"]

        with ingest_run("transfermarkt", "injuries", key) as run:
            satirlar = collect_injuries(agdan, client, run,
                                        max_age=SAKATLIK_MAX_AGE if tam else GUN, basarili=basarili)
            satirlar += collect_injuries(onbellekten, client, run, max_age=SAKATLIK_MAX_AGE, basarili=basarili)
            write_snapshot(secim.birlestir(onceki, satirlar, basarili, kadro), "transfermarkt", "injuries", key)

            simdi = pd.Timestamp.now(tz="UTC")
            kontrol_satirlari = [
                {"tm_id": i, "checked_at": (simdi if i in basarili else kontroller[i]).isoformat()}
                for i in kadro if i in basarili or i in kontroller
            ]
            write_snapshot(kontrol_satirlari, "transfermarkt", "injury_checks", key)

        nedenler = ", ".join(f"{ad} {adet}" for ad, adet in Counter(secilen.values()).items())
        ozet = (f"{key}: {len(kadro)} oyuncu, {len(secilen)} seçildi ({nedenler}), "
                f"{len(satirlar)} yeni kayıt, {run.items_failed} hata")
        logger.info(ozet)
        print(ozet)


def main(argv):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if len(argv) < 2 or argv[0] not in ("squads", "injuries"):
        print(__doc__)
        return

    tam = "--tam" in argv
    is_tipi, ligler = argv[0], [a for a in argv[1:] if a != "--tam"]

    if ligler == ["--hepsi"]:
        ligler = [lg.key for lg in LEAGUES if lg.tm_code]

    bilinmeyen = [k for k in ligler if k not in BY_KEY]

    if bilinmeyen:
        print("Bilinmeyen lig anahtarı: " + ", ".join(bilinmeyen))
        return

    if is_tipi == "squads":
        run_squads(ligler)
    else:
        run_injuries(ligler, tam=tam)


if __name__ == "__main__":
    main(sys.argv[1:])
