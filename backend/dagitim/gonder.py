"""Haftalık paketi sunucuya gönderir.

Kullanım:  python -m dagitim.gonder             paketi hazırla, gönder, yükle, yedekleri çek
           python -m dagitim.gonder --kodsuz    kod.tar.gz eklenmez
           python -m dagitim.gonder --kuru      yalnız paketi hazırla (ağ yok, SUNUCU_* gerekmez)

Adımlar: sunucudaki son_manifest.json -> paket hazırla -> scp -> deploy/yukle.sh <ad> [<kod.tar.gz sha256>]
-> sunucu yedeklerini data_lake/sunucu_yedek/ içine çek -> eski yerel paketleri sil (son 2 kalır).
Başarısız adımda çıkış kodu 1. Günlük: data_lake/logs/gonderim_<YYYYmmdd_HHMM>.log (sunucudaki yükleme
çıktısı da buraya yazılır; sunucuda ayrıca /srv/kocai/loglar/yukle_<ad>.log).

kod.tar.gz'nin sha256'sı ssh argümanı olarak (ev tarafından) verilir: sunucu arşivi, konteynerin yazabildiği
veri/ klasöründen ana makineye özel bir klasöre kopyalayıp bu değerle denetler, sonra açar.
scp yarıda kalırsa sunucudaki yarım paket klasörü silinir.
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
SUNUCU_CIKTI_SINIRI = 50_000       # günlüğe yazılan sunucu çıktısının en çok son bu kadar karakteri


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


def _metin(deger):
    if isinstance(deger, bytes):
        return deger.decode("utf-8", errors="replace")
    return deger or ""


def _ciktiyi_yaz(seviye, baslik, *parcalar):
    """Uzak komutun stdout/stderr'ini günlüğe yazar (uzunsa sonu kalır)."""

    metin = "\n".join(m for m in (_metin(p).strip() for p in parcalar) if m)
    if not metin:
        return
    if len(metin) > SUNUCU_CIKTI_SINIRI:
        metin = "...(baştan kısaltıldı)\n" + metin[-SUNUCU_CIKTI_SINIRI:]
    logger.log(seviye, "%s:\n%s", baslik, metin)


def _paketi_kopyala(a, yol, gelen, calistir):
    """Paket klasörünü scp ile gelen/ altına kopyalar; başarısızsa sunucudaki yarım klasörü siler."""

    try:
        # Windows'ta "C:\..." scp'de sunucu adı sanıldığı için paket klasörü göreli (cwd) verilir
        calistir(["scp", "-r", *_ssh_secenekleri(a), yol.name, f"{a['ssh']}:{shlex.quote(gelen)}/"],
                 timeout=ZAMAN_ASIMI_SCP, cwd=yol.parent)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        try:
            _ssh(a, f"rm -rf -- {shlex.quote(gelen + '/' + yol.name)}", calistir)
            logger.info("Sunucudaki yarım paket silindi: %s", yol.name)
        except Exception:
            logger.warning("Sunucudaki yarım paket silinemedi: %s/%s", gelen, yol.name)
        raise


def _eskileri_sil():
    paketler = sorted(d for d in CIKTI_KOK.iterdir() if d.is_dir() and PAKET_ADI.match(d.name))
    for eski in paketler[:-SAKLANAN_PAKET]:
        shutil.rmtree(eski, ignore_errors=True)
        logger.info("Eski paket silindi: %s", eski.name)


def _log_ac():
    LOG_DIZINI.mkdir(parents=True, exist_ok=True)
    dosya = LOG_DIZINI / f"gonderim_{datetime.now():%Y%m%d_%H%M}.log"
    isleyiciler = [logging.FileHandler(dosya, encoding="utf-8")]
    if sys.stderr is not None:          # pythonw (görev zamanlayıcı) ile konsol yok
        isleyiciler.append(logging.StreamHandler())
    kok = logging.getLogger()
    kok.setLevel(logging.INFO)
    for h in isleyiciler:
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        kok.addHandler(h)
    return dosya, isleyiciler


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
        _paketi_kopyala(a, yol, gelen, calistir)
        logger.info("Paket sunucuya kopyalandı")

        yukle_komutu = [uzak["yukle"], yol.name]
        if (yol / "kod.tar.gz").is_file():
            yukle_komutu.append(paket.sha256(yol / "kod.tar.gz"))
        yukle_sonuc = _ssh(a, " ".join(map(shlex.quote, yukle_komutu)), calistir, timeout=ZAMAN_ASIMI_YUKLE)
        _ciktiyi_yaz(logging.INFO, "Sunucu çıktısı", yukle_sonuc.stdout, yukle_sonuc.stderr)
        logger.info("Sunucuda yükleme başarılı")

        _eskileri_sil()
        _yedekleri_cek(a, calistir)
        return 0
    except ValueError as hata:
        logger.error("Ayar hatası: %s", hata)
        return 1
    except subprocess.CalledProcessError as hata:
        logger.error("Komut başarısız (çıkış %s): %s", hata.returncode, hata.cmd[0] if hata.cmd else "?")
        _ciktiyi_yaz(logging.ERROR, "Komut çıktısı", hata.stdout, hata.stderr)
        return 1
    except subprocess.TimeoutExpired as hata:
        logger.error("Komut zaman aşımına uğradı: %s", hata.cmd[0] if hata.cmd else "?")
        _ciktiyi_yaz(logging.ERROR, "Komut çıktısı (zaman aşımına kadar)", hata.stdout, hata.stderr)
        logger.error("Sunucudaki yükleme bağlantı koptuktan sonra da sürer; sonucu Sistem sayfasında ya da "
                     "sunucuda <SUNUCU_DIZIN>/loglar/yukle_<paket>.log içinde görün")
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
