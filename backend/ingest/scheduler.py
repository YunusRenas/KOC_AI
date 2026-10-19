"""Veri toplamayı zamanlanmış olarak çalıştıran süreç.

Kullanım:  python -m ingest.scheduler

  - Her gün 06:00      → gunluk   (FotMob kadroları, güncel sakatlık durumu)
  - Her pazartesi 02:00 → haftalik (tüm zincir; tüm ligler ~10-12 saat sürer)

Bilgisayar açık olduğu sürece çalışır. İnternet sunucusuna taşındığında
(Aşama 10) Docker içinde ayrı bir servis olarak koşacak.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from ingest import pipeline


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    zamanlayici = BlockingScheduler(timezone="Europe/Istanbul")

    # Aynı iş üst üste binmesin; kaçırılan çalıştırma 6 saat içinde telafi edilsin
    ayar = {"max_instances": 1, "coalesce": True, "misfire_grace_time": 6 * 3600}

    zamanlayici.add_job(pipeline.gunluk, CronTrigger(hour=6, minute=0), id="gunluk", **ayar)
    zamanlayici.add_job(
        pipeline.haftalik, CronTrigger(day_of_week="mon", hour=2, minute=0), id="haftalik", **ayar
    )

    for is_ in zamanlayici.get_jobs():
        logging.info("Zamanlandı: %s", is_.id)

    zamanlayici.start()


if __name__ == "__main__":
    main()
