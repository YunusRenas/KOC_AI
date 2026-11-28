from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app_config import AppConfig
from briefing.okuma import kulubum
from db import get_connection
from hesap import kullanicilar, oturum, sifre
from hesap.bagimlilik import CEREZ_ADI, aktif_kullanici
from hesap.istemci import istemci_ip
from hesap.sinir import GirisSiniri

router = APIRouter(prefix="/api/v2", tags=["Hesap (v2)"])

_sinir = GirisSiniri()
# Çerez uzun yaşar (tarayıcı üst sınırı ~400 gün); oturumun geçerliliğini sunucudaki
# kayan 30 günlük expires_at belirler, böylece her kullanımda uzayan oturum çerez yüzünden düşmez.
_CEREZ_SURESI = 400 * 24 * 3600
_DILLER = {"tr", "en"}


class GirisIstegi(BaseModel):
    username: str
    password: str


class SifreIstegi(BaseModel):
    current: str
    new: str


class DilIstegi(BaseModel):
    lang: str


def _acik(kullanici: dict, conn) -> dict:
    """Yanıta yalnız güvenli alanlar çıkar (özet/anahtar asla) + hesabın kendi takımı."""
    acik = {k: kullanici.get(k) for k in ("id", "username", "role", "lang", "must_change_password")}
    with conn.cursor() as cur:
        acik["my_club"] = kulubum(cur, kullanici["id"])
    conn.rollback()     # yalnız okuma: bağlantı açık işlemde kalmasın
    return acik


@router.get("/health")
def saglik():
    return {"ok": True}


@router.post("/auth/login")
def giris(govde: GirisIstegi, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"      # oturum çerezi içeren yanıt önbelleğe girmesin
    ad = govde.username.strip()
    ip = istemci_ip(request)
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
        acik = _acik(kayit, conn)
    finally:
        conn.close()

    response.set_cookie(
        CEREZ_ADI, token, max_age=_CEREZ_SURESI, httponly=True,
        secure=AppConfig.KOC_SUNUCU, samesite="lax", path="/",
    )
    return {"user": acik}


@router.post("/auth/logout")
def cikis(request: Request, response: Response):
    token = request.cookies.get(CEREZ_ADI)
    if token:
        conn = get_connection()
        try:
            oturum.kapat(conn, token)
        finally:
            conn.close()
    # Silme, koyma ile aynı öznitelikleri taşır (secure çerez aynı nitelikle silinir)
    response.delete_cookie(CEREZ_ADI, path="/", secure=AppConfig.KOC_SUNUCU, httponly=True, samesite="lax")
    return {"ok": True}


@router.get("/auth/me")
def ben(kullanici: dict = Depends(aktif_kullanici)):
    conn = get_connection()
    try:
        return {"user": _acik(kullanici, conn)}
    finally:
        conn.close()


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
        return {"user": _acik({**kullanici, "lang": govde.lang}, conn)}
    finally:
        conn.close()
