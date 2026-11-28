"""Günlük hafif güncelleme: yalnız aktif kullanıcıların izleme listeleri + kendi kadro oyuncuları.

Kullanım:  python -m briefing.guncelle

Transfermarkt'tan oyuncuların kulüp kadro sayfaları ve sakatlık sayfaları, FotMob'dan oyuncu
sayfaları çekilir; anlık görüntüler lig dosyalarından ayrı 'HAFIF' anahtarıyla yazılır ve
yüklenir; ardından yalnız başarıyla güncellenen oyuncular için olay üretilir.
"""

import logging
from datetime import date

from db import get_connection
from ingest.fotmob.collector import OYUNCU_VERILERI, collect_players
from ingest.http_client import FetchError, PoliteHttpClient
from ingest.loader import HAFIF, load_hafif
from ingest.parquet_store import write_snapshot
from ingest.runs import IngestRun
from ingest.transfermarkt.collector import collect_club_squad, collect_injuries

from briefing.uretici import uret
from hesap import calisma


logger = logging.getLogger(__name__)

HAFIF_MAX_AGE = 12 * 3600       # aynı gün içinde ikinci çalıştırma siteye yeniden gitmesin


def son_guncelleme(cur, sadece_basarili=False):
    """En yeni biten hafif güncelleme kaydı: {"at", "status"} ya da None."""

    kayit = calisma.son(cur, "hafif", sadece_basarili)
    return {"at": kayit["bitti"] or kayit["basladi"], "status": kayit["durum"]} if kayit else None


def hedef_oyuncular(cur):
    """Tüm aktif kullanıcıların izleme listeleri ∪ kendi takımlarının aktif oyuncuları (tekrarsız).
    Kapatılmış hesapların listesi güncellenmez; veride artık olmayan oyuncu zaten güncellenemez."""

    cur.execute(
        """
        SELECT p.id, p.tm_id, p.fotmob_id, p.current_club_id, c.tm_id, c.name, c.competition_key
        FROM core.players p
        LEFT JOIN core.clubs c ON c.id = p.current_club_id
        WHERE p.id IN (SELECT w.player_id FROM hesap.watchlist w
                       JOIN hesap.users u ON u.id = w.user_id WHERE u.is_active)
           OR (p.is_active AND p.current_club_id IN (SELECT s.my_club_id FROM hesap.briefing_state s
                                                     JOIN hesap.users u ON u.id = s.user_id
                                                     WHERE u.is_active AND s.my_club_id IS NOT NULL));
        """
    )
    alanlar = ("id", "tm_id", "fotmob_id", "club_id", "club_tm_id", "club_name", "competition_key")
    return [dict(zip(alanlar, r)) for r in cur.fetchall()]


def topla(hedef, tm_istemci, fm_istemci, run):
    """Ağdan toplar. Başarılı = kulübünün kadro sayfasında görüldü ve sakatlık sayfası alındı;
    FotMob hatası yalnız form/süreyi etkiler, başarıyı bozmaz."""

    kadro, gorulen = [], set()
    kulupler = {(h["club_tm_id"], h["club_name"], h["competition_key"]) for h in hedef if h["club_tm_id"]}

    for tm_id, ad, lig in sorted(kulupler, key=lambda k: k[0]):
        try:
            satirlar = collect_club_squad(tm_id, ad, lig, tm_istemci, HAFIF_MAX_AGE)
        except (FetchError, RuntimeError) as hata:
            run.failed(f"{ad}: {hata}")
            continue
        kadro += satirlar
        gorulen |= {int(s["tm_id"]) for s in satirlar}
        run.ok()

    sakatlik, sakatlik_alinan = [], set()
    for h in hedef:
        if not h["tm_id"] or h["tm_id"] not in gorulen:
            continue
        once = run.items_ok
        sakatlik += collect_injuries([h["tm_id"]], tm_istemci, run, max_age=HAFIF_MAX_AGE)
        if run.items_ok > once:
            sakatlik_alinan.add(h["tm_id"])

    fotmob = {ad: [] for ad in OYUNCU_VERILERI}
    fm_idleri = [h["fotmob_id"] for h in hedef if h["fotmob_id"]]
    if fm_idleri:
        for ad, satirlar in collect_players(fm_idleri, fm_istemci, run, max_age=HAFIF_MAX_AGE).items():
            fotmob[ad] += satirlar

    basarili = {h["id"] for h in hedef if h["tm_id"] in sakatlik_alinan}
    return {"kadro": kadro, "sakatlik": sakatlik, "fotmob": fotmob, "basarili": basarili}


def kayit_eksikleri(run, hedef, basarili, atlanan_turler):
    """Güncellenemeyen oyuncular ve güvenlik kontrolü kayda düşer (brifing sayfası uyarı gösterir).
    TM kimliği olmayan oyuncu (yalnız FotMob'da) zaten güncellenemez; sayılmaz."""

    eksik = sum(1 for h in hedef if h["tm_id"] and h["id"] not in basarili)
    if eksik:
        run.failed(f"{eksik}/{sum(1 for h in hedef if h['tm_id'])} oyuncu güncellenemedi")
    if atlanan_turler:
        run.failed(f"güvenlik kontrolü: {', '.join(atlanan_turler)} olayları yazılmadı")


def anlik_goruntuleri_yaz(veri, gun):
    yollar = []
    if veri["kadro"]:
        yollar.append(write_snapshot(veri["kadro"], "transfermarkt", "squads", HAFIF, gun))
    if veri["sakatlik"]:
        yollar.append(write_snapshot(veri["sakatlik"], "transfermarkt", "injuries", HAFIF, gun))
    for ad, satirlar in veri["fotmob"].items():
        if satirlar and ad != "profiles":
            yollar.append(write_snapshot(satirlar, "fotmob", ad, HAFIF, gun))
    return yollar


def hafif_guncelle(tm_istemci=None, fm_istemci=None):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(hashtext('briefing:hafif'));")
            if not cur.fetchone()[0]:
                return {"atlandi": "kilit"}
            # Kilit bizdeyse 'running' kalan hafif kayıt yarıda kesilmiş bir süreçten kalmıştır
            cur.execute(
                """
                UPDATE hesap.calisma
                SET durum = 'failed', bitti = now(),
                    mesaj = COALESCE(mesaj || ' | ', '') || 'süreç yarıda kesildi'
                WHERE tur = 'hafif' AND durum = 'running';
                """
            )
        conn.commit()
        try:
            with conn.cursor() as cur:
                hedef = hedef_oyuncular(cur)
            conn.commit()
            gun = date.today()

            # Yükleme ve olay üretimi de kaydın içinde: hata verirlerse güncelleme 'failed' olur
            # ve zamanlayıcı aynı gün yeniden dener
            run = IngestRun(0)          # yalnız sayaç; kayıt hesap.calisma'ya yazılır
            with calisma.kaydet(conn, "hafif") as kayit:
                veri = topla(hedef, tm_istemci or PoliteHttpClient(min_delay=3.0),
                             fm_istemci or PoliteHttpClient(min_delay=2.0), run)
                anlik_goruntuleri_yaz(veri, gun)
                load_hafif(conn, gun)
                rapor = (uret(conn, sorted(veri["basarili"]), gun) if veri["basarili"]
                         else {"olay": 0, "atlanan_turler": []})
                kayit_eksikleri(run, hedef, veri["basarili"], rapor["atlanan_turler"])
                kayit.durum = run.status
                kayit.mesaj = " | ".join(run.errors + [f"atlandı: {n}" for n in run.skips]) or None
                kayit.ayrinti = {"hedef": len(hedef), "basarili": len(veri["basarili"]),
                                 "olay": rapor["olay"], "ok": run.items_ok, "failed": run.items_failed,
                                 "skipped": run.items_skipped}

            return {"hedef": len(hedef), "basarili": len(veri["basarili"]), "olay": rapor["olay"]}
        finally:
            conn.rollback()             # yarıda kalan işlem kilidi bırakmayı engellemesin
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(hashtext('briefing:hafif'));")
            conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(hafif_guncelle())
