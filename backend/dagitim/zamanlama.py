"""Haftalık görev yardımcıları: başlama saati, ağ/şarj denetimi, zincir tamamlanma denetimi."""

import socket
import sys
from datetime import datetime, time, timedelta
from pathlib import Path


TAMAM_ISARETI = "Haftalık zincir tamamlandı"
BASLAMA_SAATI = time(8, 0)


def baslama_zamani(simdi: datetime) -> datetime:
    """00:00-08:00 arasıysa aynı günün 08:00'i (gece taraması yapılmaz), değilse simdi."""

    if simdi.time() < BASLAMA_SAATI:
        return simdi.replace(hour=8, minute=0, second=0, microsecond=0)
    return simdi


def son_cumartesi_1400(simdi: datetime) -> datetime:
    """simdi'den önceki (eşit dahil) en yakın cumartesi 14:00 (yerel saat)."""

    gun = simdi.replace(hour=14, minute=0, second=0, microsecond=0)
    gun -= timedelta(days=(simdi.weekday() - 5) % 7)
    if gun > simdi:
        gun -= timedelta(days=7)
    return gun


def zincirler_tamam(log_yollari: dict[str, Path]) -> bool:
    """tm ve fm loglarının ikisinde de tamamlanma satırı varsa True; log yoksa/eksikse False."""

    for kaynak in ("tm", "fm"):
        yol = log_yollari.get(kaynak)
        if yol is None:
            return False
        try:
            metin = Path(yol).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return False
        if TAMAM_ISARETI not in metin:
            return False
    return True


def ag_var_mi(adres="www.fotmob.com", port=443, sure=5) -> bool:
    try:
        with socket.create_connection((adres, port), timeout=sure):
            return True
    except OSError:
        return False


def sarjda_mi() -> bool | None:
    """Windows GetSystemPowerStatus: şarjdaysa True, pilde False; bilinmiyorsa None."""

    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class DurumYapisi(ctypes.Structure):
            _fields_ = [("ACLineStatus", wintypes.BYTE), ("BatteryFlag", wintypes.BYTE),
                        ("BatteryLifePercent", wintypes.BYTE), ("SystemStatusFlag", wintypes.BYTE),
                        ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]

        durum = DurumYapisi()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(durum)):
            return None
        if durum.ACLineStatus == 1:
            return True
        if durum.ACLineStatus == 0:
            return False
        return None
    except Exception:
        return None
