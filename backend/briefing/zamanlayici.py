"""API ile birlikte çalışan zamanlayıcı: her sabah 06:30 hafif güncelleme.

06:30 (ingest.scheduler'ın 06:00'daki günlük FotMob işiyle çakışmasın); bugün başarılı
güncelleme yoksa öğlene kadar saatte bir yeniden dener. API açılırken bugünkü güncelleme
kaçırıldıysa (bilgisayar sabah kapalıydı) bir dakika sonra bir kez çalıştırır. Haftalık tarama
sürüyorsa atlanır. Ortam değişkeni KOC_BRIFING_ZAMANLAYICI=0 ise hiç başlamaz (testler).

Sunucuda (KOC_SUNUCU=1) yalnız GUNLUK_SUNUCUDA=1 iken çalışır: sunucunun TM/FotMob'a erişebildiği
doğrulanmadıysa (varsayılan 0) sunucu IP'sinden hiç istek atılmaz.
"""

import functools
import logging
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger


logger = logging.getLogger(__name__)

SAAT_DILIMI = "Europe/Istanbul"
SABAH, SABAH_DAKIKA = 6, 30
SON_DENEME = 12                # bu saatin 30. dakikası son saatlik deneme
ACILIS_GECIKMESI = 60          # saniye: API açılışını yavaşlatmasın


def calistirilmali_mi(son_basarili, simdi, haftalik_suruyor):
    bu_sabah = simdi.replace(hour=SABAH, minute=SABAH_DAKIKA, second=0, microsecond=0)
    if simdi < bu_sabah or haftalik_suruyor:
        return False
    return son_basarili is None or son_basarili < bu_sabah


def guvenli(fonksiyon):
    """Zamanlanmış iş hata verirse API çökmesin; hata kayda düşsün."""

    @functools.wraps(fonksiyon)
    def sarmal(*args, **kwargs):
        try:
            return fonksiyon(*args, **kwargs)
        except Exception:
            logger.exception("Brifing işi başarısız: %s", fonksiyon.__name__)
            return None

    return sarmal


def _haftalik_suruyor(cur):
    from app_config import AppConfig

    # Sunucuda tarama yok; dump'la gelmiş eski 'running' satırları güncellemeyi engellemesin
    if AppConfig.KOC_SUNUCU:
        return False
    # FotMob kadro işi günlük taramada da çalışır (06:00); yalnız haftalık taramaya özgü işler sayılır
    cur.execute(
        """
        SELECT EXISTS (SELECT 1 FROM core.ingest_runs
                       WHERE status = 'running' AND started_at > now() - interval '24 hours'
                         AND (source = 'transfermarkt' OR (source = 'fotmob' AND job <> 'squads')));
        """
    )
    return cur.fetchone()[0]


def sunucuda_kapali():
    """Sunucuda ve GUNLUK_SUNUCUDA kapalıyken günlük güncelleme hiç çalışmaz (siteye istek atılmaz)."""

    from app_config import AppConfig
    from dagitim import ayar

    return bool(AppConfig.KOC_SUNUCU) and not ayar.gunluk_sunucuda()


@guvenli
def gerekirse_guncelle():
    if sunucuda_kapali():
        return None

    from briefing.guncelle import hafif_guncelle, son_guncelleme
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            son = son_guncelleme(cur, sadece_basarili=True)
            suruyor = _haftalik_suruyor(cur)
    finally:
        conn.close()

    simdi = datetime.now(ZoneInfo(SAAT_DILIMI))
    if not calistirilmali_mi(son["at"] if son else None, simdi, suruyor):
        return None

    rapor = hafif_guncelle()
    logger.info("Hafif güncelleme: %s", rapor)
    return rapor


def baslat():
    if os.environ.get("KOC_BRIFING_ZAMANLAYICI") == "0":
        return None
    if sunucuda_kapali():
        logger.info("Günlük güncelleme sunucuda kapalı (GUNLUK_SUNUCUDA=0): zamanlayıcı başlatılmadı")
        return None

    z = BackgroundScheduler(timezone=SAAT_DILIMI)
    ayar = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 6 * 3600}
    z.add_job(gerekirse_guncelle, CronTrigger(hour=f"{SABAH}-{SON_DENEME}", minute=SABAH_DAKIKA),
              id="brifing_sabah", **ayar)
    acilis = datetime.now(ZoneInfo(SAAT_DILIMI)) + timedelta(seconds=ACILIS_GECIKMESI)
    z.add_job(gerekirse_guncelle, DateTrigger(run_date=acilis), id="brifing_acilis", **ayar)
    z.start()
    return z


def durdur(z):
    if z is not None:
        z.shutdown(wait=False)
