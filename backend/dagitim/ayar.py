"""Gönderim ve yükleme ayarları (.env): sunucu adresi, dizinler, ssh anahtarı, pg_dump/pg_restore yolları.

Sunucu yerleşimi (tek yerde; Task 4 compose dosyası buna uyar):

  ana makine /srv/kocai/
    veri/               backend konteynerine /veri olarak OKUMA-YAZMA bağlı (yalnız bu klasör)
      gelen/<paket>/    ev tarafının scp ile gönderdiği paketler (konteynerde /veri/gelen/<paket>)
      data_lake/        DATA_LAKE (konteynerde DATA_LAKE_DIR=/veri/data_lake)
      son_manifest.json son başarılı yüklemenin manifest'i (ev tarafı okur)
    yedek/              yalnız yedek servisi yazar; ev tarafı buradan çeker
    deploy/yukle.sh     ana makinede çalışır (gonder.py ssh ile çağırır)
    kod.gelen/<paket>/  kod.tar.gz buraya kopyalanır, sha256'sı denetlenir ve açılır (veri/ içinde açılmaz)
    kod/                derleme bağlamı (denetlenen kod buraya taşınır)
    loglar/             yükleme günlükleri: yukle_<paket>.log
    compose.sunucu.yml, .env
  deploy/, kod.gelen/, kod/, loglar/, yedek/, compose.sunucu.yml ve .env backend konteynerine BAĞLANMAZ.
  Konteynerde ayrıca /modeller = MODEL_DIR. Konteyner saat dilimi: TZ=Europe/Istanbul.
"""

import os
import sys
from pathlib import Path

import app_config  # noqa: F401  (.env değerlerini yükler)


WINDOWS_PG_BIN = r"C:\Program Files\PostgreSQL\17\bin"
WINDOWS_PG_DUMP = WINDOWS_PG_BIN + r"\pg_dump.exe"

SUNUCU_DIZIN = "/srv/kocai"        # sunucu ana makinesindeki kök (SUNUCU_DIZIN ile değişir)
SUNUCU_VERI = "veri"               # kökün altında konteynere bağlanan klasör
SUNUCU_YEDEK = "yedek"
SUNUCU_YUKLE = "deploy/yukle.sh"
VERI_DIZIN = "/veri"               # SUNUCU_VERI'nin konteynerde bağlandığı yer (KOC_VERI_DIR)
GELEN = "gelen"
SON_MANIFEST = "son_manifest.json"
SCRATCH_DB = "koc_yukleme"         # dump'ı core_yeni'ye çevirmek için aynı sunucudaki ara veritabanı


def _pg_araci(ad, ortam_degiskeni):
    varsayilan = WINDOWS_PG_BIN + rf"\{ad}.exe" if sys.platform == "win32" else ad
    return os.getenv(ortam_degiskeni, "").strip() or varsayilan


def pg_dump_yolu():
    return _pg_araci("pg_dump", "PG_DUMP")


def pg_restore_yolu():
    return _pg_araci("pg_restore", "PG_RESTORE")


def uzak_yollar(dizin):
    """Ana makinedeki yollar (gonder.py ssh/scp ile kullanır)."""

    veri = f"{dizin}/{SUNUCU_VERI}"
    return {"gelen": f"{veri}/{GELEN}", "son_manifest": f"{veri}/{SON_MANIFEST}",
            "yedek": f"{dizin}/{SUNUCU_YEDEK}", "yukle": f"{dizin}/{SUNUCU_YUKLE}"}


def veri_dizini():
    """Konteynerin gördüğü sunucu kökü: gelen paketler ve son_manifest.json burada."""

    return Path(os.getenv("KOC_VERI_DIR", "").strip() or VERI_DIZIN)


def son_manifest_yolu():
    return veri_dizini() / SON_MANIFEST


def gunluk_sunucuda():
    """GUNLUK_SUNUCUDA=1: sunucu sitelere erişebiliyor, günlük hafif güncelleme sunucuda çalışır."""

    return os.getenv("GUNLUK_SUNUCUDA", "0").strip().lower() in ("1", "true", "evet", "yes")


def scratch_dsn():
    """Ara veritabanının bağlantı dizesi (şifresiz; şifre ortamdan / password= ile geçer)."""

    from app_config import AppConfig

    return (f"host={AppConfig.DB_HOST} port={AppConfig.DB_PORT} dbname={SCRATCH_DB} "
            f"user={AppConfig.DB_USER}")


def oku():
    """Sunucu ayarlarını döndürür; SUNUCU_SSH yoksa ValueError."""

    ssh = os.getenv("SUNUCU_SSH", "").strip()
    if not ssh:
        raise ValueError("SUNUCU_SSH tanımlı değil")

    anahtar = os.getenv("SUNUCU_SSH_ANAHTAR", "").strip() or "~/.ssh/kocai_ed25519"
    return {
        "ssh": ssh,
        "dizin": (os.getenv("SUNUCU_DIZIN", "").strip() or SUNUCU_DIZIN).rstrip("/"),
        "anahtar": str(Path(anahtar).expanduser()),
    }
