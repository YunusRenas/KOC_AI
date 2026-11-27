from fastapi import HTTPException, Request

from app_config import AppConfig
from db import get_connection
from hesap import oturum

CEREZ_ADI = "koc_oturum"

ACIK_YOLLAR = {"/api/v2/auth/login", "/api/v2/health"}
# Geçici şifreyle yalnız bunlar: hesabı oku, şifreyi değiştir, çık, ilk girişte dili seç
SIFRE_DEGISTIRME_YOLLARI = {"/api/v2/auth/me", "/api/v2/auth/password", "/api/v2/auth/logout",
                            "/api/v2/auth/me/lang"}
YONETICI_ONEKLERI = ("/api/v2/admin", "/api/v2/data")
ESKI_ONEKLER = ("/api/v1/", "/sportmonks/")


def oturum_denetle(request: Request) -> None:
    """Uygulama düzeyi, varsayılan-kapalı denetim: her uç oturum ister."""
    yol = request.url.path

    if not AppConfig.ESKI_ARAYUZ and yol.startswith(ESKI_ONEKLER):
        raise HTTPException(status_code=404, detail="Not Found")

    if yol in ACIK_YOLLAR:
        return

    # Çerez yoksa veritabanına hiç gitme
    anahtar = request.cookies.get(CEREZ_ADI)
    if not anahtar:
        raise HTTPException(status_code=401, detail="not_authenticated")

    conn = get_connection()
    try:
        kullanici = oturum.kullanici(conn, anahtar)
    finally:
        conn.close()

    if kullanici is None:
        raise HTTPException(status_code=401, detail="not_authenticated")

    if kullanici["must_change_password"] and yol not in SIFRE_DEGISTIRME_YOLLARI:
        raise HTTPException(status_code=403, detail="password_change_required")

    if yol.startswith(YONETICI_ONEKLERI) and kullanici["role"] != "yonetici":
        raise HTTPException(status_code=403, detail="admin_only")

    request.state.kullanici = kullanici


def aktif_kullanici(request: Request) -> dict:
    return request.state.kullanici


def yonetici_gerekli(request: Request) -> None:
    """Router düzeyi ikinci kilit: yol denetimi bir gün atlansa da yönetici uçları koça kapalı kalır."""
    kullanici = getattr(request.state, "kullanici", None)
    if kullanici is None:
        raise HTTPException(status_code=401, detail="not_authenticated")
    if kullanici["role"] != "yonetici":
        raise HTTPException(status_code=403, detail="admin_only")
