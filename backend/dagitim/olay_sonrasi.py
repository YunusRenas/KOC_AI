"""Yüklemeden sonra olay üretimi (deploy/yukle.sh çağırır; backend konteynerinde).

Kullanım:  python -m dagitim.olay_sonrasi <manifest.json>

Sahte olay koruması: sunucudaki günlük hafif güncelleme bazı oyuncuların fotoğrafını haftalık tarama
günü ya da sonrasında çekmiş olabilir. Yeni core o oyuncular için daha eski veridir; karşılaştırılırsa
sakatlık "döndü", kulüp "değişti" gibi sahte olaylar çıkar. Bu yüzden her kipte
uret(conn, atla_yeni_tarih=tarama_tarihi) çağrılır (tarama tarihi null ise düz uret(conn)):
  GUNLUK_SUNUCUDA=1 (sunucu sitelere erişebiliyor): önce hafif_guncelle() izlenen oyuncuları tazeler ve
                    kendisi karşılaştırır; sonraki uret bu oyuncuları (bugünkü fotoğraf) zaten atlar,
                    bugün tazelenemeyen ama fotoğrafı taramadan yeni olanları da korur
  aksi halde ya da günlük güncelleme başarısızsa: yalnız korumalı uret
hesap.calisma'ya tur='uret' kaydı yazılır.
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

from dagitim import ayar


logger = logging.getLogger(__name__)


def _tarama_tarihi(manifest):
    deger = manifest.get("tarama_tarihi")
    return datetime.fromisoformat(deger) if deger else None


def calistir(conn, manifest, hafif=None, uret=None):
    """Olayları üretir; uret raporuna 'kip' eklenmiş hâlini döndürür."""

    if hafif is None:
        from briefing.guncelle import hafif_guncelle as hafif
    if uret is None:
        from briefing.uretici import uret

    kip = "koruma"
    if ayar.gunluk_sunucuda():
        try:
            sonuc = hafif()
        except Exception:
            logger.exception("Günlük güncelleme başarısız; yalnız korumalı üretim")
        else:
            if "atlandi" in sonuc:
                logger.warning("Günlük güncelleme atlandı (%s); yalnız korumalı üretim", sonuc["atlandi"])
            else:
                kip = "hafif+koruma"

    tarama = _tarama_tarihi(manifest)
    if tarama is None:
        logger.warning("Manifest'te tarama_tarihi yok: koruma uygulanmadan üretiliyor")
        return {**uret(conn), "kip": kip.replace("koruma", "duz")}
    return {**uret(conn, atla_yeni_tarih=tarama), "kip": kip}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if len(argv) != 1:
        print(__doc__)
        return 2

    from db import get_connection
    from hesap import calisma

    conn = get_connection()
    try:
        manifest = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
        with calisma.kaydet(conn, "uret") as kayit:
            rapor = calistir(conn, manifest)
            kayit.ayrinti = rapor
            if rapor.get("atlanan_turler"):
                kayit.durum = "partial"
                kayit.mesaj = f"güvenlik kontrolü: {', '.join(rapor['atlanan_turler'])} olayları yazılmadı"
        logger.info("Olay üretimi: %s", rapor)
        return 0
    except Exception:
        logger.exception("Olay üretimi başarısız")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
