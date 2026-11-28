"""Haftalık paketi sunucuya gönderir.

Kullanım:  python -m dagitim.gonder             paketi hazırla, gönder, yükle, yedekleri çek
           python -m dagitim.gonder --kodsuz    kod.tar.gz eklenmez
           python -m dagitim.gonder --kuru      yalnız paketi hazırla (ağ yok, SUNUCU_* gerekmez)

Adımlar: sunucudaki son_manifest.json -> paket hazırla -> scp -> deploy/yukle.sh -> sunucu yedeklerini
data_lake/sunucu_yedek/ içine çek -> eski yerel paketleri sil (son 2 kalır).
Başarısız adımda çıkış kodu 1. Günlük: data_lake/logs/gonderim_<YYYYmmdd_HHMM>.log
"""

import json
import logging
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime

from dagitim import ayar, paket
from ingest.paths import DATA_LAKE


logger = logging.getLogger(__name__)

CIKTI_KOK = DATA_LAKE / "dagitim"
YEDEK_YEREL = DATA_LAKE / "sunucu_yedek"
LOG_DIZINI = DATA_LAKE / "logs"
SAKLANAN_PAKET = 2

ZAMAN_ASIMI_SSH = 120
ZAMAN_ASIMI_SCP = 3 * 3600
ZAMAN_ASIMI_YUKLE = 2 * 3600

PAKET_ADI = re.compile(r"^\d{8}_\d{4}$")


def _ssh_secenekleri(a):
    return ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-i", a["anahtar"]]


def _ssh(a, uzak_komut, calistir, timeout=ZAMAN_ASIMI_SSH):
    return calistir(["ssh", *_ssh_secenekleri(a), a["ssh"], uzak_komut], timeout=timeout, capture=True)


def _sunucu_manifesti(a, calistir):
    """Sunucudaki son_manifest.json; yoksa None (bağlantı hatası istisna fırlatır)."""

    dosya = shlex.quote(ayar.uzak_yollar(a["dizin"])["son_manifest"])
    cikti = _ssh(a, f"if [ -f {dosya} ]; then cat {dosya}; fi", calistir).stdout
    if not cikti.strip():
        return None
    try:
        return json.loads(cikti)
    except ValueError:
        raise ValueError("Sunucudaki son_manifest.json bozuk; sunucuda kontrol edin") from None


def _yedekleri_cek(a, calistir):
    """Sunucudaki yedek/ klasöründen yerelde olmayan dosyaları çeker."""

    uzak = ayar.uzak_yollar(a["dizin"])["yedek"]
    q = shlex.quote(uzak)
    liste = _ssh(a, f"if [ -d {q} ]; then ls -1 {q}; fi", calistir).stdout.split()
    YEDEK_YEREL.mkdir(parents=True, exist_ok=True)
    for kalan in YEDEK_YEREL.glob("*.part"):   # önceki yarım indirmeler
        kalan.unlink(missing_ok=True)
    yeni = [d for d in liste if not (YEDEK_YEREL / d).exists()]
    for dosya in yeni:
        # Yarım dosya asıl ada yazılmasın: .part'a indir, bitince yeniden adlandır.
        # Windows'ta "C:\..." scp'de sunucu adı sanıldığı için hedef göreli (cwd) verilir.
        calistir(["scp", *_ssh_secenekleri(a), f"{a['ssh']}:{shlex.quote(uzak + '/' + dosya)}", dosya + ".part"],
                 timeout=ZAMAN_ASIMI_SCP, cwd=YEDEK_YEREL)
        os.replace(YEDEK_YEREL / (dosya + ".part"), YEDEK_YEREL / dosya)
    logger.info("Sunucu yedekleri: %d yeni dosya çekildi", len(yeni))


def _eskileri_sil():
    paketler = sorted(d for d in CIKTI_KOK.iterdir() if d.is_dir() and PAKET_ADI.match(d.name))
    for eski in paketler[:-SAKLANAN_PAKET]:
        shutil.rmtree(eski, ignore_errors=True)
        logger.info("Eski paket silindi: %s", eski.name)


def _log_ac():
    LOG_DIZINI.mkdir(parents=True, exist_ok=True)
    dosya = LOG_DIZINI / f"gonderim_{datetime.now():%Y%m%d_%H%M}.log"
    isleyici = logging.FileHandler(dosya, encoding="utf-8")
    konsol = logging.StreamHandler()
    for h in (isleyici, konsol):
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    kok = logging.getLogger()
    kok.setLevel(logging.INFO)
    kok.addHandler(isleyici)
    kok.addHandler(konsol)
    return dosya, (isleyici, konsol)


def main(argv=None, calistir=paket.calistir):
    argv = list(sys.argv[1:] if argv is None else argv)
    kuru, kodsuz = "--kuru" in argv, "--kodsuz" in argv
    dosya, isleyiciler = _log_ac()
    logger.info("Gönderim başlıyor (kuru=%s, kodsuz=%s); günlük: %s", kuru, kodsuz, dosya)

    try:
        a = None if kuru else ayar.oku()
        onceki = None if kuru else _sunucu_manifesti(a, calistir)
        sunucu_kod = (onceki or {}).get("kod_commit")
        logger.info("Sunucudaki son manifest: %s", "yok" if onceki is None else onceki.get("olusturma"))

        yol = paket.hazirla(CIKTI_KOK, onceki, sunucu_kod, calistir=calistir, kod_dahil=not kodsuz)
        logger.info("Paket hazır: %s", yol)

        if kuru:
            logger.info("--kuru: gönderilmedi")
            return 0

        uzak = ayar.uzak_yollar(a["dizin"])
        gelen = uzak["gelen"]
        _ssh(a, f"mkdir -p {shlex.quote(gelen)}", calistir)
        # Windows'ta "C:\..." scp'de sunucu adı sanıldığı için paket klasörü göreli (cwd) verilir
        calistir(["scp", "-r", *_ssh_secenekleri(a), yol.name, f"{a['ssh']}:{shlex.quote(gelen)}/"],
                 timeout=ZAMAN_ASIMI_SCP, cwd=yol.parent)
        logger.info("Paket sunucuya kopyalandı")

        _ssh(a, f"{shlex.quote(uzak['yukle'])} {shlex.quote(yol.name)}", calistir, timeout=ZAMAN_ASIMI_YUKLE)
        logger.info("Sunucuda yükleme başarılı")

        _eskileri_sil()
        _yedekleri_cek(a, calistir)
        return 0
    except ValueError as hata:
        logger.error("Ayar hatası: %s", hata)
        return 1
    except subprocess.CalledProcessError as hata:
        logger.error("Komut başarısız (çıkış %s): %s", hata.returncode, hata.cmd[0] if hata.cmd else "?")
        if hata.stderr:
            logger.error("%s", str(hata.stderr).strip()[-2000:])
        return 1
    except subprocess.TimeoutExpired as hata:
        logger.error("Komut zaman aşımına uğradı: %s", hata.cmd[0] if hata.cmd else "?")
        return 1
    except Exception:
        logger.exception("Beklenmeyen hata")
        return 1
    finally:
        kok = logging.getLogger()
        for h in isleyiciler:
            kok.removeHandler(h)
            h.close()


if __name__ == "__main__":
    sys.exit(main())
