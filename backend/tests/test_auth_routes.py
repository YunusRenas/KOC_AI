from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import api
from app_config import AppConfig
from db import get_connection
from hesap import kullanicilar

from tests.conftest import PYTEST_SIFRESI, _hesap_olustur

pytestmark = pytest.mark.db


def _giris(ad, sifre):
    c = TestClient(api.app)
    return c, c.post("/api/v2/auth/login", json={"username": ad, "password": sifre})


def test_girissiz_401(anonim_client):
    yanit = anonim_client.get("/api/v2/players/search?q=ab")
    assert yanit.status_code == 401
    assert yanit.json()["detail"] == "not_authenticated"


def test_health_acik(anonim_client):
    assert anonim_client.get("/api/v2/health").json() == {"ok": True}


def test_login_ve_me():
    ad, _, sifre = _hesap_olustur("koc")
    c, yanit = _giris(ad, sifre)
    assert yanit.status_code == 200
    kullanici = yanit.json()["user"]
    assert kullanici["username"] == ad and kullanici["role"] == "koc"
    assert set(kullanici) == {"id", "username", "role", "lang", "must_change_password", "my_club"}
    assert kullanici["my_club"] is None
    assert "koc_oturum" in c.cookies
    assert c.get("/api/v2/auth/me").json()["user"]["id"] == kullanici["id"]


def test_yanlis_sifre_ve_pasif_ayni_mesaj():
    ad, uid, sifre = _hesap_olustur("koc")
    _, yanlis = _giris(ad, "yanlis-sifre-xyz")
    _, yok = _giris("pytest-yok-" + uuid4().hex[:8], "x")
    conn = get_connection()
    try:
        kullanicilar.durum_yaz(conn, uid, False)
    finally:
        conn.close()
    _, pasif = _giris(ad, sifre)
    assert yanlis.status_code == yok.status_code == pasif.status_code == 401
    assert yanlis.json() == yok.json() == pasif.json() == {"detail": "invalid_credentials"}


def test_giris_siniri_429():
    ad, _, _ = _hesap_olustur("koc")
    c = TestClient(api.app)
    for _ in range(10):
        assert c.post("/api/v2/auth/login", json={"username": ad, "password": "yanlis"}).status_code == 401
    yanit = c.post("/api/v2/auth/login", json={"username": ad, "password": "yanlis"})
    assert yanit.status_code == 429
    assert yanit.json()["detail"] == "too_many_attempts"


def test_gecici_sifreyle_403(koc_client_yap):
    c, _ = koc_client_yap(gecici=True)
    yanit = c.get("/api/v2/players/search?q=ab")
    assert yanit.status_code == 403
    assert yanit.json()["detail"] == "password_change_required"
    assert c.get("/api/v2/auth/me").status_code == 200


def test_sifre_degistir_kurallari():
    ad, _, sifre = _hesap_olustur("koc")
    c, _ = _giris(ad, sifre)
    diger, _ = _giris(ad, sifre)

    def degistir(mevcut, yeni):
        return c.post("/api/v2/auth/password", json={"current": mevcut, "new": yeni})

    assert degistir("yanlis", "yeni-sifre-1234").json()["detail"] == "wrong_password"
    assert degistir(sifre, "kisa").json()["detail"] == "too_short"
    assert degistir(sifre, sifre).json()["detail"] == "same_password"
    assert degistir(sifre, "yeni-sifre-1234").status_code == 200

    assert c.get("/api/v2/auth/me").json()["user"]["must_change_password"] is False
    assert diger.get("/api/v2/auth/me").status_code == 401


def test_koc_yonetici_ucuna_403(koc_client_yap):
    c, _ = koc_client_yap()
    yanit = c.get("/api/v2/data/health")
    assert yanit.status_code == 403
    assert yanit.json()["detail"] == "admin_only"


def test_eski_uc_bayrak(client, monkeypatch):
    monkeypatch.setattr(AppConfig, "ESKI_ARAYUZ", False)
    assert client.get("/api/v1/info").status_code == 404
    monkeypatch.setattr(AppConfig, "ESKI_ARAYUZ", True)
    assert client.get("/api/v1/info").status_code == 200


def test_cikis():
    ad, _, sifre = _hesap_olustur("koc")
    c, _ = _giris(ad, sifre)
    assert c.get("/api/v2/auth/me").status_code == 200
    token = c.cookies.get("koc_oturum")
    assert c.post("/api/v2/auth/logout").status_code == 200
    assert c.get("/api/v2/auth/me").status_code == 401
    c.cookies.set("koc_oturum", token)
    assert c.get("/api/v2/auth/me").status_code == 401


def test_cerez_uzun_omurlu_gecerlilik_sunucuda():
    """Çerez 400 gün yaşar; geçerliliği sunucudaki kayan 30 günlük expires_at belirler."""
    ad, _, sifre = _hesap_olustur("koc")
    _, yanit = _giris(ad, sifre)
    cerez = yanit.headers["set-cookie"]
    assert "Max-Age=34560000" in cerez and "HttpOnly" in cerez


def test_giris_suresi_dolmus_oturumlari_siler():
    ad, uid, sifre = _hesap_olustur("koc")
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO hesap.sessions (token_hash, user_id, expires_at) "
                        "VALUES (%s, %s, now() - interval '1 day');", ("pytest-eski-" + uuid4().hex, uid))
        conn.commit()
        _giris(ad, sifre)
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM hesap.sessions WHERE expires_at < now();")
            assert cur.fetchone()[0] == 0
    finally:
        conn.close()


def test_cereziz_istek_veritabanina_gitmeden_401(anonim_client, monkeypatch):
    from hesap import bagimlilik

    def patla():
        raise AssertionError("çerez yokken veritabanı açılmamalı")

    monkeypatch.setattr(bagimlilik, "get_connection", patla)
    yanit = anonim_client.get("/api/v2/players/search?q=ab")
    assert yanit.status_code == 401 and yanit.json()["detail"] == "not_authenticated"


def test_gecici_sifreyle_dil_yazilabilir(koc_client_yap):
    c, _ = koc_client_yap(gecici=True)
    yanit = c.put("/api/v2/auth/me/lang", json={"lang": "en"})
    assert yanit.status_code == 200 and yanit.json()["user"]["lang"] == "en"
    assert c.get("/api/v2/auth/me").json()["user"]["lang"] == "en"


def test_gecici_sifre_no_store(client):
    from tests.test_admin_routes import _hesap_ac, _sil, ONEK
    ad, uid, _ = _hesap_ac(client)
    try:
        yanit = client.post(f"{ONEK}/users/{uid}/reset-password")
        assert yanit.headers["cache-control"] == "no-store"
        acma = client.post(f"{ONEK}/users", json={"username": "pytest-ns-" + ad[-6:], "role": "koc"})
        assert acma.status_code == 201
        assert acma.headers["cache-control"] == "no-store"
        _sil(acma.json()["user"]["id"])
    finally:
        _sil(uid)


def test_giris_no_store_ve_cikis_cerez_nitelikleri():
    ad, _, sifre = _hesap_olustur("koc")
    c, yanit = _giris(ad, sifre)
    assert yanit.headers["cache-control"] == "no-store"
    cikis = c.post("/api/v2/auth/logout")
    sc = cikis.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc


def test_cikis_cerezi_sunucu_kipinde_secure(monkeypatch):
    ad, _, sifre = _hesap_olustur("koc")
    c, _ = _giris(ad, sifre)           # secure çerez http test istemcisinde geri gönderilmez: girişten sonra aç
    monkeypatch.setattr(AppConfig, "KOC_SUNUCU", True)
    sc = c.post("/api/v2/auth/logout").headers["set-cookie"].lower()
    assert "secure" in sc and "httponly" in sc
