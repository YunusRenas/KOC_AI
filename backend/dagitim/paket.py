"""Haftalık gönderim paketini hazırlar (ev tarafı).

Paket klasörü  data_lake/dagitim/<YYYYmmdd_HHMM>/ :
  core.dump       pg_dump -n core -Fc -Z 6
  dosyalar/       API'nin çalışırken okuduğu data_lake dosyaları (data_lake'e göre aynı yollarla)
  modeller/       models/ altında yalnız değişenler (önceki manifest'teki sha256'dan farklı olanlar)
  kod.tar.gz      yalnız HEAD sunucudaki son kod commit'inden farklıysa ve çalışma ağacı temizse
  manifest.json

API_DOSYALARI nasıl bulundu: çalışan API'nin (testler, legacy, ingest toplayıcıları ve ml eğitim
betikleri hariç) istek anında data_lake / models'tan okuduğu dosyalar tarandı:
  competition_names.py   parquet/kaggle_tm/competitions.parquet
  recommend_routes.py    parquet/features/player_features_current.parquet
  assistant/araclar.py   fotmob fikstür anlık görüntüleri  -> fikstur_dosyalari()
  ml/match_model.tahmin  yalnız models/match_model.json (modeller/ ile gider)
  assistant/niyet.py     models/intent_ml.joblib, intent_dl/**, intent_dl_embed/**
"""

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from dagitim import ayar
from ingest.paths import DATA_LAKE
from ml.common import MODEL_DIR


logger = logging.getLogger(__name__)

REPO_KOK = Path(__file__).resolve().parents[2]

# data_lake'e göre yollar; API istek anında okur.
API_DOSYALARI = (
    "parquet/kaggle_tm/competitions.parquet",
    "parquet/features/player_features_current.parquet",
)

MODEL_DESENLERI = ("*.json", "*.txt", "*.joblib")
MODEL_KLASORLERI = ("intent_dl", "intent_dl_embed")

# Kirlilik sayılmayan izsiz (untracked) yollar
YOKSAYILAN_IZSIZ = ("backend/data_lake/", ".superpowers/")

# Haftalık zincirin son adımları (ingest/pipeline.py haftalik): TM -> sakatlık geçmişi,
# FotMob -> maç detayları. 'players'/'squads' günlük zincirde de çalıştığı için seçilmedi.
TARAMA_ADIMLARI = (("transfermarkt", "injuries"), ("fotmob", "matches"))

ZAMAN_ASIMI_PG_DUMP = 3600
ZAMAN_ASIMI_GIT = 300


def konsolsuz_bayrak():
    """Konsolsuz (pythonw: haftalık görev) çalışırken açılan konsol programları (ssh, scp, pg_dump, git,
    zincir süreçleri) pencere açmasın: CREATE_NO_WINDOW. Konsoldan çalışırken 0 (çıktı konsolda kalır)."""

    if sys.platform == "win32" and sys.stdout is None:
        return subprocess.CREATE_NO_WINDOW
    return 0


def calistir(args, timeout=None, env=None, cwd=None, capture=False):
    """Tüm dış komutlar buradan geçer (testlerde sahtesi enjekte edilir)."""

    return subprocess.run(
        [str(a) for a in args], check=True, timeout=timeout, env=env, cwd=cwd,
        capture_output=capture, text=capture, encoding="utf-8" if capture else None,
        creationflags=konsolsuz_bayrak(),
    )


def sha256(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def fikstur_dosyalari():
    """Asistanın 'sonraki maç' aracının okuduğu en yeni FotMob fikstür anlık görüntüleri."""

    from ingest.fotmob.fixtures import hedefler
    from ingest.parquet_store import latest_snapshot

    return [y for k in hedefler() if (y := latest_snapshot("fotmob", "fixtures", k))]


def model_dosyalari():
    """models/ altında gönderilecek dosyalar: {models'e göre posix yol: Path}."""

    bulunan = {}
    for desen in MODEL_DESENLERI:
        for y in MODEL_DIR.glob(desen):
            bulunan[y.relative_to(MODEL_DIR).as_posix()] = y
    for klasor in MODEL_KLASORLERI:
        for y in (MODEL_DIR / klasor).rglob("*"):
            if y.is_file():
                bulunan[y.relative_to(MODEL_DIR).as_posix()] = y
    return dict(sorted(bulunan.items()))


def _db_anlik(dump_et):
    """Tek REPEATABLE READ transaction'da anlık görüntü dışa aktarır, dump_et(snapshot_id) ile dump'ı
    aldırır ve core_seviyesi / sayımlar / tarama_tarihi'ni AYNI anlık görüntüden okur.

    Böylece tarama sürerken bile manifest sayımları dump'taki satır sayılarıyla birebir tutar."""

    import migrate
    from db import get_connection

    conn = get_connection()
    try:
        conn.set_session(isolation_level="REPEATABLE READ")
        with conn.cursor() as cur:
            cur.execute("SELECT pg_export_snapshot();")
            snapshot = cur.fetchone()[0]
            dump_et(snapshot)

            seviye = migrate.core_seviyesi(cur)
            sayimlar = {}
            for tablo in ("players", "clubs", "competitions", "player_matches"):
                cur.execute(f"SELECT count(*) FROM core.{tablo};")
                sayimlar[tablo] = cur.fetchone()[0]

            zamanlar = []
            for kaynak, is_adi in TARAMA_ADIMLARI:
                cur.execute(
                    "SELECT max(finished_at) FROM core.ingest_runs "
                    "WHERE source = %s AND job = %s AND status IN ('ok', 'partial');",
                    (kaynak, is_adi),
                )
                zamanlar.append(cur.fetchone()[0])
    finally:
        conn.rollback()
        conn.close()

    # İki zincirden biri hiç bitmediyse "ikisinin küçüğü" tanımsızdır → null
    tarama = None if None in zamanlar else min(zamanlar).isoformat()
    return {"core_seviyesi": seviye, "sayimlar": sayimlar, "tarama_tarihi": tarama}


def _kirli_mi(komut):
    """Çalışma ağacı kirli mi? data_lake/.superpowers altındaki izsiz dosyalar sayılmaz."""

    cikti = komut(["git", "status", "--porcelain"], cwd=REPO_KOK, timeout=ZAMAN_ASIMI_GIT, capture=True).stdout
    for satir in cikti.splitlines():
        if not satir.strip():
            continue
        durum, yol = satir[:2], satir[3:].strip().strip('"').replace("\\", "/")
        if durum == "??" and yol.startswith(YOKSAYILAN_IZSIZ):
            continue
        return True
    return False


def _kod_arsivi(paket_yolu, onceki_sunucu_commit, komut):
    """kod.tar.gz'yi gerekiyorsa yazar; manifest'e girecek kod_commit'i döndürür."""

    head = komut(["git", "rev-parse", "HEAD"], cwd=REPO_KOK, timeout=ZAMAN_ASIMI_GIT, capture=True).stdout.strip()

    if head == onceki_sunucu_commit:
        logger.info("Kod: sunucu zaten %s sürümünde, kod.tar.gz eklenmedi", head[:10])
        return head

    if _kirli_mi(komut):
        logger.warning("Çalışma ağacı kirli: paket kodsuz hazırlandı (önce commit edin). Sunucuda kalan: %s",
                       onceki_sunucu_commit)
        return onceki_sunucu_commit

    # core.autocrlf=false: Windows'ta autocrlf=true olsa da arşivdeki dosyalar depodaki gibi LF kalır
    # (sunucu Linux; .gitattributes'taki açık eol kuralları yine uygulanır)
    komut(["git", "-c", "core.autocrlf=false", "archive", "--format=tar.gz", "-o", paket_yolu / "kod.tar.gz", "HEAD"],
          cwd=REPO_KOK, timeout=ZAMAN_ASIMI_GIT)
    logger.info("Kod: kod.tar.gz eklendi (%s)", head[:10])
    return head


def _pg_dump(hedef, komut, snapshot):
    from app_config import AppConfig

    env = {**os.environ, "PGPASSWORD": AppConfig.DB_PASSWORD}  # şifre komut satırına/loga girmez
    komut(
        [ayar.pg_dump_yolu(), "-h", AppConfig.DB_HOST, "-p", AppConfig.DB_PORT, "-U", AppConfig.DB_USER,
         "-d", AppConfig.DB_NAME, "-n", "core", "-Fc", "-Z", "6", f"--snapshot={snapshot}", "-f", hedef],
        env=env, timeout=ZAMAN_ASIMI_PG_DUMP,
    )


def hazirla(cikti_kok, onceki_manifest, sunucu_kod_commit, calistir=calistir, kod_dahil=True):
    """Paketi hazırlar, klasör yolunu döndürür. Hata olursa yarım klasörü siler.

    manifest.kod_commit: pakette kod varsa HEAD; yoksa sunucuda kalan sürüm (sunucu_kod_commit).
    """

    cikti_kok = Path(cikti_kok)
    yol = cikti_kok / datetime.now().strftime("%Y%m%d_%H%M")
    yol.mkdir(parents=True)

    try:
        onceki_modeller = (onceki_manifest or {}).get("modeller", {})

        logger.info("pg_dump (core şeması) başlıyor")
        db = _db_anlik(lambda snapshot: _pg_dump(yol / "core.dump", calistir, snapshot))
        logger.info("core.dump: %.1f MB", (yol / "core.dump").stat().st_size / 1e6)

        dosyalar = {}
        kaynaklar = [DATA_LAKE / d for d in API_DOSYALARI] + list(fikstur_dosyalari())
        for kaynak in kaynaklar:
            gorece = Path(kaynak).relative_to(DATA_LAKE).as_posix()
            hedef = yol / "dosyalar" / gorece
            hedef.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(kaynak, hedef)
            dosyalar[gorece] = sha256(hedef)

        modeller = {}
        for gorece, kaynak in model_dosyalari().items():
            modeller[gorece] = sha256(kaynak)
            if onceki_modeller.get(gorece) != modeller[gorece]:
                hedef = yol / "modeller" / gorece
                hedef.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(kaynak, hedef)
        logger.info("Modeller: %d dosyadan %d tanesi değişmiş",
                    len(modeller), sum(1 for g in modeller if onceki_modeller.get(g) != modeller[g]))

        kod_commit = _kod_arsivi(yol, sunucu_kod_commit, calistir) if kod_dahil else sunucu_kod_commit

        manifest = {
            "olusturma": datetime.now().astimezone().isoformat(timespec="seconds"),
            "tarama_tarihi": db["tarama_tarihi"],
            "core_seviyesi": db["core_seviyesi"],
            "kod_commit": kod_commit,
            "sayimlar": db["sayimlar"],
            "dosyalar": dosyalar,
            "modeller": modeller,
        }
        (yol / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    except BaseException:
        shutil.rmtree(yol, ignore_errors=True)
        raise

    return yol
