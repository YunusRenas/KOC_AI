"""Tüm veri toplama zincirini sırayla çalıştırır.

Kullanım:
    python -m ingest.pipeline haftalik                 (her iki kaynak, tüm ligler)
    python -m ingest.pipeline haftalik --kaynak tm     (sadece Transfermarkt + Kaggle)
    python -m ingest.pipeline haftalik --kaynak fm     (sadece FotMob)
    python -m ingest.pipeline haftalik BUL1 SRB1       (sadece seçilen ligler)
    python -m ingest.pipeline haftalik --kaynak tm --tam-sakatlik
                                                       (sakatlık geçmişini herkes için baştan indir; ~11 saat)
    python -m ingest.pipeline gunluk                   (sadece FotMob kadroları: güncel sakatlık durumu)

Transfermarkt ve FotMob ayrı siteler olduğu için iki ayrı süreçte paralel
çalıştırılabilir; her biri kendi sitesine karşı kibar tempoda kalır.

KALDIĞI YERDEN DEVAM: indirilen her sayfa diske yazılır (data_lake/cache).
Süreç durdurulup aynı komut tekrar çalıştırılırsa, önbellekteki sayfalar
siteye gidilmeden okunur; sadece eksikler indirilir.

AKILLI SAKATLIK: varsayılan olarak her hafta yalnız değişmiş olması muhtemel
oyuncuların sakatlık geçmişi + kadronun 1/12'si indirilir (ingest/transfermarkt/secim.py).

İlerleme: data_lake/logs/pipeline_<kaynak>_<tarih>.log
"""

import logging
import sys
from datetime import datetime

from db import get_connection
from features import match_profile, profile_12m
from ingest import kaggle_loader, kaggle_tm, loader, match_loader
from ingest.fotmob import collector as fotmob
from ingest.fotmob import fixtures as fotmob_fikstur
from ingest.fotmob import matches as fotmob_maclar
from ingest.http_client import PoliteHttpClient
from ingest.leagues import BY_KEY, LEAGUES, sync_competitions
from ingest.paths import DATA_LAKE
from ingest.transfermarkt import collector as transfermarkt


logger = logging.getLogger(__name__)

KAYNAK_ADI = {"tm": "transfermarkt", "fm": "fotmob"}


def _guvenli(adim, fonksiyon, *args, **kwargs):
    try:
        fonksiyon(*args, **kwargs)
        return True
    except Exception:
        logger.exception("%s başarısız", adim)
        return False


def close_abandoned_runs(kaynaklar):
    """Önceki süreç yarıda kesildiyse 'running' kalan kayıtları 'aborted' yapar.

    Aynı kaynak için aynı anda tek süreç çalıştığı varsayılır.
    """

    adlar = [KAYNAK_ADI[k] for k in kaynaklar] + (["kaggle_tm", "loader"] if "tm" in kaynaklar else [])
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE core.ingest_runs
                SET status = 'aborted', finished_at = now(),
                    message = COALESCE(message || ' | ', '') || 'süreç yarıda kesildi'
                WHERE status = 'running' AND source = ANY(%s);
                """,
                (adlar,),
            )
            adet = cur.rowcount
        conn.commit()
    finally:
        conn.close()

    if adet:
        logger.info("Yarıda kalmış %d çalışma 'aborted' olarak kapatıldı", adet)


def haftalik(league_keys=None, kaynaklar=("tm", "fm"), tam_sakatlik=False):
    ligler = league_keys or [lg.key for lg in LEAGUES]
    close_abandoned_runs(kaynaklar)

    if "tm" in kaynaklar:
        tm_istemci = PoliteHttpClient(min_delay=3.0)
        _guvenli("kaggle", kaggle_tm.calistir)

        # Önce bütün kadrolar (birkaç saat) → oyuncular erkenden sistemde olur
        for key in ligler:
            if BY_KEY[key].tm_code:
                logger.info("=== TM kadro: %s ===", key)
                _guvenli(f"{key} tm kadro", transfermarkt.run_squads, [key], tm_istemci)
                _guvenli(f"{key} yükleme", _yukle, key)

        # Kadrodaki oyuncuların Kaggle geçmişi (değer, transfer, sezon özetleri) — ağ yok, hızlı
        _guvenli("kaggle geçmişi", kaggle_loader.calistir)

        # Sonra sakatlık geçmişleri (en uzun adım)
        for key in ligler:
            if BY_KEY[key].tm_code:
                logger.info("=== TM sakatlık: %s ===", key)
                _guvenli(f"{key} tm sakatlık", transfermarkt.run_injuries, [key], tm_istemci,
                         tam=tam_sakatlik)
                _guvenli(f"{key} yükleme", _yukle, key)

    if "fm" in kaynaklar:
        fm_istemci = PoliteHttpClient(min_delay=2.0)

        for key in ligler:
            if BY_KEY[key].fotmob_id:
                logger.info("=== FotMob: %s ===", key)
                _guvenli(f"{key} fotmob", fotmob.run_league, key, fm_istemci)
                _guvenli(f"{key} yükleme", _yukle, key)

        # Maç sonuçları (Elo için): lig başına sezon başına tek sayfa, hızlı
        _guvenli("fotmob fikstürler", fotmob_fikstur.main, list(ligler) + list(fotmob_fikstur.KITA_KUPALARI))

        # Bu sezonun maç detayları (rakip analizi): sadece yeni oynanan maçlar indirilir
        for key in ligler:
            if BY_KEY[key].fotmob_id:
                logger.info("=== FotMob maç detayları: %s ===", key)
                _guvenli(f"{key} fotmob maçlar", fotmob_maclar.run_league, key, fm_istemci)

        _guvenli("maç verisi yükleme", match_loader.calistir)
        # Bundesliga / 2. Bundesliga sezon koşu toplamları (bundesliga.com, ~1 saat)
        _guvenli("bundesliga koşu", bundesliga_kosu)
        _guvenli("maç profili", match_profile.calistir)
        _guvenli("12 ay profili", profile_12m.calistir)

    # Brifing olayları (8.6): tüm oyuncuların fotoğrafı yenisiyle karşılaştırılır
    _guvenli("olay üretici", _olay_uret)

    logger.info("Haftalık zincir tamamlandı (%s)", ", ".join(kaynaklar))


def bundesliga_kosu():
    from ingest.bundesliga import collector, loader

    collector.main([])
    loader.calistir()


def _olay_uret():
    from briefing.uretici import uret

    conn = get_connection()

    try:
        logger.info("Olay üretici: %s", uret(conn))
    finally:
        conn.close()


def gunluk(league_keys=None):
    ligler = league_keys or [lg.key for lg in LEAGUES if lg.fotmob_id]
    fm_istemci = PoliteHttpClient(min_delay=2.0)

    for key in ligler:
        if BY_KEY[key].fotmob_id:
            _guvenli(f"{key} fotmob kadro", fotmob.run_league, key, fm_istemci, sadece_kadro=True)
            _guvenli(f"{key} yükleme", _yukle, key)


def _yukle(key):
    """Bir ligi core tablolarına yükler (lig kilidi loader.load_league içinde alınır)."""

    conn = get_connection()

    try:
        sync_competitions(conn)
        loader.load_league_tekrarli(conn, key)
    finally:
        conn.close()


def _uyanik_tut():
    """Windows'ta süreç bitene kadar bilgisayarın boşta kalıp uykuya geçmesini engeller.

    Modern bekleme (ekran kapanınca) ağ bağlantılarını duraklattığı için ekran da açık tutulur.
    Kullanıcının kendisi uyku/oturum kapatma seçerse yine durur.
    """

    if sys.platform != "win32":
        return
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x00000001, 0x00000002
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)


def _log_ayarla(etiket):
    klasor = DATA_LAKE / "logs"
    klasor.mkdir(parents=True, exist_ok=True)
    dosya = klasor / f"pipeline_{etiket}_{datetime.now():%Y%m%d_%H%M}.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(dosya, encoding="utf-8")],
    )
    return dosya


def main(argv):
    if not argv or argv[0] not in ("haftalik", "gunluk"):
        print(__doc__)
        return

    kaynaklar = ("tm", "fm")
    tam_sakatlik = "--tam-sakatlik" in argv
    argv = [a for a in argv if a != "--tam-sakatlik"]

    if "--kaynak" in argv:
        i = argv.index("--kaynak")
        secim = argv[i + 1] if i + 1 < len(argv) else ""

        if secim not in KAYNAK_ADI:
            print("--kaynak tm veya fm olmalı")
            return

        kaynaklar = (secim,)
        argv = argv[:i] + argv[i + 2:]

    ligler = argv[1:] or None
    bilinmeyen = [k for k in (ligler or []) if k not in BY_KEY]

    if bilinmeyen:
        print("Bilinmeyen lig anahtarı: " + ", ".join(bilinmeyen))
        return

    dosya = _log_ayarla(f"{argv[0]}_{'_'.join(kaynaklar)}")
    logger.info("Log dosyası: %s", dosya)
    _uyanik_tut()

    if argv[0] == "haftalik":
        haftalik(ligler, kaynaklar, tam_sakatlik=tam_sakatlik)
    else:
        gunluk(ligler)


if __name__ == "__main__":
    main(sys.argv[1:])
