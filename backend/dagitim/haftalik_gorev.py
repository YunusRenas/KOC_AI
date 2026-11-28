"""Ev bilgisayarında otomatik haftalık görev (Windows Görev Zamanlayıcı çağırır; bkz. kur_gorev.ps1).

Akış: başlama saatini bekle -> ağı bekle -> TM ve FotMob zincirlerini paralel başlat -> bitmelerini bekle
-> iki zincir de tamamsa gonder.main([]); yarımsa gönderme. Günlük: data_lake/logs/haftalik_gorev_<ts>.log
Kullanım: python -m dagitim.haftalik_gorev   (çalışma klasörü backend; görev pythonw.exe ile, konsolsuz çalıştırır)

İşaretler (son cumartesi 14:00'ten yeniyse "bu hafta"):
  data_lake/haftalik_gorev.son         iki zincir tamamlandı
  data_lake/haftalik_gorev.gonderildi  gönderim başarılı
Tarama bu hafta tamam ama gönderim başarısız/yapılmamışsa (ör. sunucuya ulaşılamadı) sonraki oturum
açılışında tarama atlanır, yalnız gönderim yeniden denenir.
"""

import logging
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from dagitim import gonder, paket, zamanlama
from ingest.paths import DATA_LAKE


logger = logging.getLogger(__name__)

LOG_DIZINI = DATA_LAKE / "logs"
KILIT = DATA_LAKE / "haftalik_gorev.kilit"
ISARET = DATA_LAKE / "haftalik_gorev.son"   # iki zincir tamamlanınca ISO zaman damgası
ISARET_GONDERIM = DATA_LAKE / "haftalik_gorev.gonderildi"   # gönderim başarılı olunca ISO zaman damgası
KAYNAKLAR = ("tm", "fm")
AG_DENEME_ARASI = 5 * 60
AG_EN_COK = 6 * 3600


def pid_canli_mi(pid: int) -> bool:
    """Süreç yaşıyor mu. Windows'ta os.kill(pid, 0) süreci öldürebileceği için ctypes kullanılır."""

    if sys.platform == "win32":
        import ctypes
        SORGU, BEKLIYOR = 0x1000, 259
        tutamac = ctypes.windll.kernel32.OpenProcess(SORGU, False, pid)
        if not tutamac:
            return False
        try:
            kod = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(tutamac, ctypes.byref(kod)):
                return False
            return kod.value == BEKLIYOR
        finally:
            ctypes.windll.kernel32.CloseHandle(tutamac)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def kilit_al(yol=KILIT, pid_canli=pid_canli_mi, pid=None) -> bool:
    """Kilidi PID ile alır. Canlı PID'li kilit varsa False; ölü PID'li kilit silinip alınır."""

    pid = os.getpid() if pid is None else pid
    yol.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            with open(yol, "x", encoding="utf-8") as f:
                f.write(str(pid))
            return True
        except FileExistsError:
            try:
                eski = int(yol.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                eski = None
            if eski is not None and pid_canli(eski):
                return False
            logger.warning("Ölü/bozuk kilit siliniyor (PID %s)", eski)
            yol.unlink(missing_ok=True)
    return False


def kilit_birak(yol=KILIT, pid=None):
    pid = os.getpid() if pid is None else pid
    try:
        if yol.read_text(encoding="utf-8").strip() == str(pid):
            yol.unlink(missing_ok=True)
    except OSError:
        pass


def _konsollu_python():
    """Görev pythonw.exe ile çalışır; zincirler python.exe ile (gizli konsolda) başlatılır ki alt süreçleri de
    o konsolu paylaşsın, pencere açmasın."""

    yol = Path(sys.executable)
    if yol.name.lower() == "pythonw.exe" and yol.with_name("python.exe").exists():
        return str(yol.with_name("python.exe"))
    return sys.executable


def _baslat(kaynak):
    ortam = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.Popen([_konsollu_python(), "-m", "ingest.pipeline", "haftalik", "--kaynak", kaynak], env=ortam,
                            creationflags=paket.konsolsuz_bayrak())


def _yeni_log(kaynak, baslangic: float, dizin=LOG_DIZINI):
    """Süreç başlatıldığı andan sonra yazılmış en yeni pipeline_haftalik_<kaynak>_*.log; yoksa None."""

    adaylar = [(d.stat().st_mtime, d) for d in dizin.glob(f"pipeline_haftalik_{kaynak}_*.log")]
    adaylar = [(m, d) for m, d in adaylar if m >= baslangic]
    return max(adaylar)[1] if adaylar else None


def _log_ac():
    LOG_DIZINI.mkdir(parents=True, exist_ok=True)
    dosya = LOG_DIZINI / f"haftalik_gorev_{datetime.now():%Y%m%d_%H%M}.log"
    isleyici = logging.FileHandler(dosya, encoding="utf-8")
    isleyici.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    kok = logging.getLogger()
    kok.setLevel(logging.INFO)
    kok.addHandler(isleyici)
    return isleyici


def _bu_hafta_tamam(isaret, simdi) -> bool:
    try:
        yazilan = datetime.fromisoformat(isaret.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    return yazilan >= zamanlama.son_cumartesi_1400(simdi)


def _ag_bekle(ag_var_mi, uyu) -> bool:
    gecen = 0
    while not ag_var_mi():
        if gecen >= AG_EN_COK:
            logger.error("Ağ 6 saat içinde gelmedi; görev vazgeçti")
            return False
        logger.warning("Ağ yok; 5 dk sonra tekrar denenecek")
        uyu(AG_DENEME_ARASI)
        gecen += AG_DENEME_ARASI
    return True


def _gonder(gonder_main, gonderildi, simdi) -> int:
    kod = gonder_main([])
    if kod == 0:
        logger.info("Gönderim bitti (çıkış 0)")
        try:
            gonderildi.write_text(simdi().isoformat(), encoding="utf-8")
        except OSError:
            logger.exception("Gönderim işareti yazılamadı")
    else:
        logger.error("Gönderim başarısız (çıkış %s); sonraki oturum açılışında yalnız gönderim yeniden denenecek "
                     "(ayrıntı: data_lake/logs/gonderim_*.log)", kod)
    return kod


def calistir(*, simdi=datetime.now, uyu=time.sleep, ag_var_mi=zamanlama.ag_var_mi,
             sarjda_mi=zamanlama.sarjda_mi, baslat=_baslat, yeni_log=_yeni_log,
             gonder_main=gonder.main, zaman=time.time, isaret=ISARET, gonderildi=ISARET_GONDERIM) -> int:
    if _bu_hafta_tamam(isaret, simdi()):
        if _bu_hafta_tamam(gonderildi, simdi()):
            logger.info("bu haftanın taraması ve gönderimi zaten tamam")
            return 0
        logger.info("bu haftanın taraması tamam, gönderim yapılmamış; yalnız gönderim deneniyor")
        if not _ag_bekle(ag_var_mi, uyu):
            return 1
        return _gonder(gonder_main, gonderildi, simdi)

    hedef = zamanlama.baslama_zamani(simdi())
    bekleme = (hedef - simdi()).total_seconds()
    if bekleme > 0:
        logger.info("Başlama saati bekleniyor: %s", hedef)
        uyu(bekleme)

    if not _ag_bekle(ag_var_mi, uyu):
        return 1

    if sarjda_mi() is False:
        logger.warning("Bilgisayar şarjda değil; uzun tarama pili bitirebilir")

    baslangic = zaman()
    surecler = {}
    for kaynak in KAYNAKLAR:
        surecler[kaynak] = baslat(kaynak)
        logger.info("Zincir başlatıldı: %s", kaynak)
    for kaynak, surec in surecler.items():
        kod = surec.wait()
        logger.info("Zincir bitti: %s (çıkış %s)", kaynak, kod)

    loglar = {k: yeni_log(k, baslangic) for k in KAYNAKLAR}
    loglar = {k: v for k, v in loglar.items() if v is not None}
    if not zamanlama.zincirler_tamam(loglar):
        logger.error("gönderim yapılmadı: zincir yarım (loglar: %s)", {k: str(v) for k, v in loglar.items()})
        return 1

    try:
        isaret.write_text(simdi().isoformat(), encoding="utf-8")
    except OSError:
        logger.exception("Tamamlanma işareti yazılamadı")

    logger.info("İki zincir tamam; gönderim başlıyor")
    return _gonder(gonder_main, gonderildi, simdi)


def main(kilit=KILIT, **enjekte) -> int:
    isleyici = _log_ac()
    try:
        if not kilit_al(kilit):
            logger.error("Başka bir haftalık görev çalışıyor; çıkılıyor")
            return 1
        try:
            return calistir(**enjekte)
        finally:
            kilit_birak(kilit)
    except Exception:
        logger.exception("Beklenmeyen hata")
        return 1
    finally:
        logging.getLogger().removeHandler(isleyici)
        isleyici.close()


if __name__ == "__main__":
    sys.exit(main())
