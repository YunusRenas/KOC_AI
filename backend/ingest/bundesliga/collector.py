"""bundesliga.com oyuncu sayfalarından bu sezonun koşu toplamları (GER1, GER2).

Kullanım:  python -m ingest.bundesliga.collector

Akış: site haritası → bizim GER1/GER2 aktif oyuncularıyla adres (slug) ön eşleştirmesi → yalnız eşleşen
sayfalar (kibar tempo, 6 günlük önbellek) → ayrıştırma → doğum tarihi doğrulaması → parquet anlık görüntüsü
(data_lake/parquet/bundesliga/physical/date=…/<LIG>.parquet).
"""

import logging
import sys

from rapidfuzz import fuzz, process

from ingest.bundesliga.parsers import ParseError, parse_player, parse_sitemap
from ingest.http_client import FetchError, PoliteHttpClient
from ingest.matching import normalize_name
from ingest.parquet_store import latest_snapshot, write_snapshot
from ingest.runs import ingest_run


logger = logging.getLogger(__name__)

SITEMAP = "https://www.bundesliga.com/sitemaps/en/sitemap-player.xml"
LIGLER = ("GER1", "GER2")
ONBELLEK = 6 * 24 * 3600          # haftalık güncelleme sayfaları tazelesin
BENZERLIK_ESIGI = 90


def oyuncu_adresi(s):
    return f"https://www.bundesliga.com/en/player/{s}"


def slug(ad):
    return normalize_name(ad).replace(" ", "-")


def on_eslestir(sluglar, oyuncular):
    """{oyuncu id: slug}. Önce birebir, sonra benzerlik ≥ BENZERLIK_ESIGI; her slug bir oyuncuya."""

    kalan = set(sluglar)
    sonuc, bekleyen = {}, []

    for o in oyuncular:
        s = slug(o["name"])
        if s in kalan:
            sonuc[o["id"]] = s
            kalan.discard(s)
        else:
            bekleyen.append((o["id"], s))

    adaylar = []
    liste = sorted(kalan)
    for oid, s in bekleyen:
        bulunan = process.extractOne(s, liste, scorer=fuzz.ratio, score_cutoff=BENZERLIK_ESIGI) if liste else None
        if bulunan:
            adaylar.append((bulunan[1], oid, bulunan[0]))

    for _, oid, s in sorted(adaylar, reverse=True):      # en güçlü benzerlik önce
        if s in kalan:
            sonuc[oid] = s
            kalan.discard(s)

    return sonuc


def dogrula(oyuncu, sayfa):
    """Sayfadaki oyuncu bizimkiyle aynı mı (doğum tarihi) ve bu sezon oynamış mı."""

    return oyuncu.get("date_of_birth") is not None and sayfa.get("birth_date") == oyuncu["date_of_birth"] \
        and (sayfa.get("matches") or 0) > 0


def aktif_oyuncular(cur):
    cur.execute(
        "SELECT p.id, p.name, p.date_of_birth, c.competition_key FROM core.players p "
        "JOIN core.clubs c ON c.id = p.current_club_id WHERE p.is_active AND c.competition_key = ANY(%s);",
        (list(LIGLER),),
    )
    return [dict(zip(("id", "name", "date_of_birth", "competition_key"), r)) for r in cur.fetchall()]


def collect(client, run, oyuncular=None):
    """Eşleşen oyuncuların sayfaları → doğrulanmış satırlar [{player_id, league, …sayfa alanları}]."""

    if oyuncular is None:
        from db import get_connection

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                oyuncular = aktif_oyuncular(cur)
        finally:
            conn.close()

    sluglar = parse_sitemap(client.get_text(SITEMAP, max_age=ONBELLEK))
    eslesme = on_eslestir(sluglar, oyuncular)
    eksik = len(oyuncular) - len(eslesme)
    if eksik:
        run.skipped(f"{eksik} aktif GER1/GER2 oyuncusu site haritasında bulunamadı")

    satirlar = []
    for o in oyuncular:
        s = eslesme.get(o["id"])
        if s is None:
            continue
        try:
            sayfa = parse_player(client.get_text(oyuncu_adresi(s), max_age=ONBELLEK))
        except (FetchError, ParseError) as hata:
            run.failed(f"{s}: {hata}")
            continue
        if not dogrula(o, sayfa):
            run.skipped(f"{s}: doğum tarihi tutmuyor ya da bu sezon maçı yok")
            continue
        lig = sayfa["league"] or (o["competition_key"] if not sayfa["leagues"] or o["competition_key"] in sayfa["leagues"]
                                  else None)
        if lig not in LIGLER:
            run.skipped(f"{s}: lig belirlenemedi")
            continue
        satir = {k: v for k, v in sayfa.items() if k != "leagues"}
        satir.update(player_id=o["id"], league=lig, slug=s,
                     birth_date=None if sayfa["birth_date"] is None else sayfa["birth_date"].isoformat())
        satirlar.append(satir)
        run.ok()

    return satirlar


EN_COK_HATA = 0.10        # denenen sayfaların bundan fazlası hata verdiyse (engel, site değişikliği) görüntü yazılmaz
EN_AZ_ORAN = 0.80         # aynı sezonda önceki görüntünün bu oranından az satır → yarım çekim sayılır


def yazilsin_mi(yeni, onceki, hata, denenen, ayni_sezon=True):
    """Yeni anlık görüntü eskisinin yerine geçsin mi? Yükleyici ligi baştan yazdığı için yarım çekim veriyi siler."""

    if yeni == 0:
        return False
    if denenen and hata / denenen > EN_COK_HATA:
        return False
    return not (ayni_sezon and onceki and yeni < EN_AZ_ORAN * onceki)


def _onceki(lig):
    """En yeni anlık görüntünün (satır sayısı, sezonları); yoksa (None, set())."""

    import pandas as pd

    yol = latest_snapshot("bundesliga", "physical", lig)
    if yol is None:
        return None, set()
    eski = pd.read_parquet(yol, columns=["season"])
    return len(eski), set(eski["season"].dropna())


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = PoliteHttpClient(min_delay=3.0)

    with ingest_run("bundesliga", "physical") as run:
        satirlar = collect(client, run)
        hata, denenen = run.items_failed, run.items_ok + run.items_failed       # sayfa hataları (lig notları sayılmaz)
        for lig in LIGLER:
            secilen = [s for s in satirlar if s["league"] == lig]
            onceki, eski_sezonlar = _onceki(lig)
            ayni_sezon = not eski_sezonlar or bool({s["season"] for s in secilen} & eski_sezonlar)
            if yazilsin_mi(len(secilen), onceki, hata, denenen, ayni_sezon):
                write_snapshot(secilen, "bundesliga", "physical", lig)
            else:                             # boş / yarım sonuç eski anlık görüntünün yerini almasın
                run.failed(f"{lig}: {len(secilen)} satır (önceki {onceki}), {hata}/{denenen} hata — "
                           "anlık görüntü yazılmadı, eski veri korunuyor")
            logger.info("%s: %d oyuncu", lig, len(secilen))


if __name__ == "__main__":
    main(sys.argv[1:])
