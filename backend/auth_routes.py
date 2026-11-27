from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app_config import AppConfig
from db import get_connection
from hesap import kullanicilar, oturum, sifre
from hesap.bagimlilik import CEREZ_ADI, aktif_kullanici
from hesap.sinir import GirisSiniri

router = APIRouter(prefix="/api/v2", tags=["Hesap (v2)"])

_sinir = GirisSiniri()
_CEREZ_SURESI = 30 * 24 * 3600
_DILLER = {"tr", "en"}


class GirisIstegi(BaseModel):
    username: str
    password: str


class SifreIstegi(BaseModel):
    current: str
    new: str


class DilIstegi(BaseModel):
    lang: str


def _acik(kullanici: dict) -> dict:
    """Yanıta yalnız güvenli alanlar çıkar (özet/anahtar asla)."""
    return {k: kullanici.get(k) for k in ("id", "username", "role", "lang", "must_change_password")}


@router.get("/health")
def saglik():
    return {"ok": True}


@router.post("/auth/login")
def giris(govde: GirisIstegi, request: Request, response: Response):
    ad = govde.username.strip()
    ip = request.client.host if request.client else "?"
    anahtar = f"{ad.lower()}|{ip}"

    if _sinir.engelli_mi(anahtar):
        raise HTTPException(status_code=429, detail="too_many_attempts")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            kayit = kullanicilar.bul_ad(cur, ad)

        if (kayit is None or not kayit["is_active"]
                or not sifre.dogru_mu(govde.password, kayit["password_hash"])):
            _sinir.hatali(anahtar)
            raise HTTPException(status_code=401, detail="invalid_credentials")

        _sinir.temizle(anahtar)
        token = oturum.ac(conn, kayit["id"])
    finally:
        conn.close()

    response.set_cookie(
        CEREZ_ADI, token, max_age=_CEREZ_SURESI, httponly=True,
        secure=AppConfig.KOC_SUNUCU, samesite="lax", path="/",
    )
    return {"user": _acik(kayit)}


@router.post("/auth/logout")
def cikis(request: Request, response: Response):
    token = request.cookies.get(CEREZ_ADI)
    if token:
        conn = get_connection()
        try:
            oturum.kapat(conn, token)
        finally:
            conn.close()
    response.delete_cookie(CEREZ_ADI, path="/")
    return {"ok": True}


@router.get("/auth/me")
def ben(kullanici: dict = Depends(aktif_kullanici)):
    return {"user": _acik(kullanici)}


@router.post("/auth/password")
def sifre_degistir(govde: SifreIstegi, request: Request, kullanici: dict = Depends(aktif_kullanici)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            kayit = kullanicilar.bul(cur, kullanici["id"])

        if kayit is None or not sifre.dogru_mu(govde.current, kayit["password_hash"]):
            raise HTTPException(status_code=400, detail="wrong_password")

        hata = sifre.kural_hatasi(govde.new)
        if hata:
            raise HTTPException(status_code=400, detail=hata)

        if govde.new == govde.current:
            raise HTTPException(status_code=400, detail="same_password")

        kullanicilar.sifre_degistir(conn, kullanici["id"], govde.new)
        oturum.hepsini_kapat(conn, kullanici["id"], haric_anahtar=request.cookies.get(CEREZ_ADI))
    finally:
        conn.close()

    return {"ok": True}


@router.put("/auth/me/lang")
def dil_degistir(govde: DilIstegi, kullanici: dict = Depends(aktif_kullanici)):
    if govde.lang not in _DILLER:
        raise HTTPException(status_code=400, detail="invalid_lang")

    conn = get_connection()
    try:
        kullanicilar.dil_yaz(conn, kullanici["id"], govde.lang)
    finally:
        conn.close()

    return {"user": _acik({**kullanici, "lang": govde.lang})}
