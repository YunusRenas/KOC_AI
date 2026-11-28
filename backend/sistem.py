"""Yönetici sistem sağlığı: son işler, hata günlüğü, disk, aktif hesap sayısı."""

import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from hesap import calisma

MANIFEST = "son_manifest.json"
OKUMA_SINIRI = 5 * 1024 * 1024      # her log dosyasından en fazla son ~5 MB
SON_HATA_SAYISI = 20
SATIR_SINIRI = 500
# log_ayari.py biçimi: "%(asctime)s %(levelname)s %(name)s: %(message)s" -> "2026-11-28 10:12:33,123 ERROR ..."
_SATIR = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:,\d+)? (ERROR|CRITICAL)\b")


def _dosyalar(log_dir: Path):
    return [log_dir / "api.log"] + [log_dir / f"api.log.{i}" for i in range(1, 6)]


def _son_kismi_oku(yol: Path) -> str:
    with open(yol, "rb") as f:
        f.seek(0, 2)
        boyut = f.tell()
        f.seek(max(0, boyut - OKUMA_SINIRI))
        ham = f.read()
    return ham.decode("utf-8", errors="replace")


def hatalar(log_dir: Path, simdi: datetime = None):
    """(son 24 saatteki ERROR/CRITICAL sayısı, en yeni 20 satır; en yeni önce)."""

    simdi = simdi or datetime.now()
    sinir = simdi - timedelta(hours=24)
    bulunan = []                                   # (zaman, sıra, satır)
    sira = 0
    for yol in _dosyalar(Path(log_dir)):
        try:
            metin = _son_kismi_oku(yol)
        except OSError:
            continue
        for satir in metin.splitlines():
            e = _SATIR.match(satir)
            if not e:
                continue
            try:
                zaman = datetime.strptime(e.group(1), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if sinir <= zaman <= simdi + timedelta(minutes=5):
                bulunan.append((zaman, sira, satir[:SATIR_SINIRI]))
                sira += 1
    bulunan.sort(key=lambda b: (b[0], b[1]), reverse=True)
    return len(bulunan), [b[2] for b in bulunan[:SON_HATA_SAYISI]]


def manifest(veri_dir: Path):
    try:
        return json.loads((Path(veri_dir) / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def disk(yol: Path) -> dict:
    kullanim = shutil.disk_usage(yol)
    return {"toplam": kullanim.total, "bos": kullanim.free,
            "yuzde": round(kullanim.used / kullanim.total * 100, 1) if kullanim.total else 0}


def _zaman(kayit):
    zaman = (kayit or {}).get("bitti") or (kayit or {}).get("basladi")
    return zaman.isoformat() if zaman else None


def _kart(kayit):
    """Son çalışma: zaman, durum ve ileti (ör. 'core_seviyesi_uyumsuz: ...', 'derleme: ...')."""

    if not kayit:
        return None
    return {"at": _zaman(kayit), "durum": kayit["durum"], "mesaj": kayit.get("mesaj")}


def ozet(cur, log_dir: Path, veri_dir: Path) -> dict:
    gonderim = _kart(calisma.son(cur, "gonderim"))
    hafif = _kart(calisma.son(cur, "hafif"))
    yedek = _kart(calisma.son(cur, "yedek"))
    if gonderim:
        # Son çalışma başarısızsa en son ne zaman başarıyla (ya da kısmen) yüklendiği de görünsün
        gonderim["son_basarili"] = _zaman(calisma.son(cur, "gonderim", sadece_basarili=True))
        m = manifest(veri_dir) or {}
        gonderim["tarama_tarihi"] = m.get("tarama_tarihi")
        gonderim["kod_commit"] = m.get("kod_commit")
    sayi, son_hatalar = hatalar(log_dir)
    cur.execute("SELECT count(*) FROM hesap.users WHERE is_active;")
    aktif = cur.fetchone()[0]
    return {
        "gonderim": gonderim,
        "hafif": hafif,
        "yedek": yedek,
        "hatalar_24s": sayi,
        "son_hatalar": son_hatalar,
        "disk": disk(veri_dir if Path(veri_dir).exists() else Path(".")),
        "aktif_hesap": aktif,
    }
