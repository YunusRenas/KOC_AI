from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel

import sistem
from assistant import kayit
from dagitim import ayar as dagitim_ayar
from db import get_connection
from hesap import kullanicilar
from hesap.bagimlilik import aktif_kullanici, yonetici_gerekli

# Yönetici denetimi uygulama düzeyinde (hesap/bagimlilik.py: /api/v2/admin* yalnız yönetici);
# router düzeyindeki bağımlılık ikinci kilit.
router = APIRouter(prefix="/api/v2/admin", tags=["Yönetici (v2)"], dependencies=[Depends(yonetici_gerekli)])

_ACIK_ALANLAR = ("id", "username", "role", "lang", "is_active", "must_change_password", "created_at", "last_login_at")


class YeniHesap(BaseModel):
    username: str
    role: str


class SilmeOnayi(BaseModel):
    confirm_username: str


def _acik(k: dict) -> dict:
    return {a: k.get(a) for a in _ACIK_ALANLAR}


def _bul_ya_da_404(cur, user_id: int) -> dict:
    bulunan = kullanicilar.bul(cur, user_id)
    if bulunan is None:
        raise HTTPException(status_code=404, detail="user_not_found")
    return bulunan


def _kaldirilabilir_mi(cur, user_id: int, ben: dict) -> None:
    """Kapatma/silme öncesi: kendini ve son aktif yöneticiyi koru (önce kendisi)."""
    if user_id == ben["id"]:
        raise HTTPException(status_code=409, detail="cannot_remove_self")
    if kullanicilar.son_aktif_yonetici_mi(cur, user_id):
        raise HTTPException(status_code=409, detail="cannot_remove_last_admin")


def _yaz(islem):
    """Yazma işlemini çalıştırır; hesap araya girip silinmişse 404 döner."""
    try:
        return islem()
    except ValueError as e:
        if str(e) == "user_not_found":
            raise HTTPException(status_code=404, detail="user_not_found")
        raise


@router.get("/users")
def hesaplar():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            return [_acik(k) for k in kullanicilar.listele(cur)]
    finally:
        conn.close()


@router.post("/users", status_code=201)
def hesap_ac(govde: YeniHesap, response: Response):
    response.headers["Cache-Control"] = "no-store"      # geçici şifre içerir
    conn = get_connection()
    try:
        try:
            user_id, gecici = kullanicilar.olustur(conn, govde.username, govde.role)
        except ValueError as e:
            kod = str(e)
            raise HTTPException(status_code=409 if kod == "username_taken" else 400, detail=kod)
        with conn.cursor() as cur:
            yeni = _bul_ya_da_404(cur, user_id)
    finally:
        conn.close()
    return {"user": _acik(yeni), "temp_password": gecici}


@router.post("/users/{user_id}/close")
def hesap_kapat(user_id: int, ben: dict = Depends(aktif_kullanici)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            _bul_ya_da_404(cur, user_id)
            _kaldirilabilir_mi(cur, user_id, ben)
        _yaz(lambda: kullanicilar.durum_yaz(conn, user_id, False))
    finally:
        conn.close()
    return {"ok": True}


@router.post("/users/{user_id}/open")
def hesap_yeniden_ac(user_id: int):
    conn = get_connection()
    try:
        _yaz(lambda: kullanicilar.durum_yaz(conn, user_id, True))
    finally:
        conn.close()
    return {"ok": True}


@router.post("/users/{user_id}/reset-password")
def sifre_sifirla(user_id: int, response: Response, ben: dict = Depends(aktif_kullanici)):
    response.headers["Cache-Control"] = "no-store"      # geçici şifre içerir
    # Kendi şifresini sıfırlayan yönetici oturumunu kaybeder ve geçici şifreyi göremeden kilitlenir
    if user_id == ben["id"]:
        raise HTTPException(status_code=409, detail="cannot_reset_self")
    conn = get_connection()
    try:
        gecici = _yaz(lambda: kullanicilar.sifre_sifirla(conn, user_id))  # oturumları da siler
    finally:
        conn.close()
    return {"temp_password": gecici}


@router.delete("/users/{user_id}")
def hesap_sil(user_id: int, govde: SilmeOnayi, ben: dict = Depends(aktif_kullanici)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            hedef = _bul_ya_da_404(cur, user_id)
            _kaldirilabilir_mi(cur, user_id, ben)
        if govde.confirm_username.strip().lower() != hedef["username"].lower():
            raise HTTPException(status_code=400, detail="confirm_mismatch")
        _yaz(lambda: kullanicilar.sil(conn, user_id))
    finally:
        conn.close()
    return {"ok": True}


@router.get("/questions")
def sorular(
    user_id: Optional[int] = None,
    status: Optional[str] = None,
    rating: Optional[int] = None,
    days: int = Query(30, ge=1, le=365),
    limit: int = Query(200, ge=1, le=1000),
):
    durumlar = [s.strip() for s in status.split(",") if s.strip()] if status else None
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            return kayit.listele(cur, user_id, durumlar, rating, days, limit)
    finally:
        conn.close()


@router.get("/system")
def sistem_ozeti():
    from ingest.paths import DATA_LAKE
    from log_ayari import log_dizini

    # Sunucuda /veri; evde yoksa DATA_LAKE
    veri = dagitim_ayar.veri_dizini()
    if not veri.exists():
        veri = DATA_LAKE
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            return sistem.ozet(cur, log_dizini(), veri)
    finally:
        conn.close()
