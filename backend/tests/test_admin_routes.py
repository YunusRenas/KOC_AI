from uuid import uuid4

import pytest

from db import get_connection
from hesap import kullanicilar

pytestmark = pytest.mark.db

ONEK = "/api/v2/admin"


def _ad():
    return f"pytest-adm-{uuid4().hex[:8]}"


def _kendi_id(c):
    return c.get("/api/v2/auth/me").json()["user"]["id"]


def _hesap_ac(client, rol="koc"):
    ad = _ad()
    yanit = client.post(f"{ONEK}/users", json={"username": ad, "role": rol})
    assert yanit.status_code == 201, yanit.text
    govde = yanit.json()
    return ad, govde["user"]["id"], govde["temp_password"]


def _sil(user_id):
    conn = get_connection()
    try:
        kullanicilar.sil(conn, user_id)
    except ValueError:
        pass  # test zaten sildi
    finally:
        conn.close()


def _giris(ad, sifre):
    from fastapi.testclient import TestClient

    import api

    c = TestClient(api.app)
    return c, c.post("/api/v2/auth/login", json={"username": ad, "password": sifre})


def _soru_ekle(user_id, soru, status="ok", rating=None):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO hesap.assistant_log (user_id, question, lang, page, intent, confidence, status, tool, ms, rating) "
                "VALUES (%s, %s, 'tr', 'p', 'i', 0.5, %s, 't', 1, %s);",
                (user_id, soru, status, rating),
            )
        conn.commit()
    finally:
        conn.close()


def test_hesap_ac_listele(client):
    ad, uid, gecici = _hesap_ac(client)
    try:
        assert gecici
        liste = client.get(f"{ONEK}/users").json()
        satir = next(u for u in liste if u["id"] == uid)
        assert satir["username"] == ad and satir["role"] == "koc" and satir["is_active"] is True
        assert satir["must_change_password"] is True
        assert "password_hash" not in satir
        assert {"lang", "created_at", "last_login_at"} <= set(satir)
    finally:
        _sil(uid)


def test_gecersiz_ad_ve_rol(client):
    assert client.post(f"{ONEK}/users", json={"username": "boş ad!", "role": "koc"}).status_code == 400
    y = client.post(f"{ONEK}/users", json={"username": _ad(), "role": "patron"})
    assert y.status_code == 400 and y.json()["detail"] == "invalid_role"
    # rol hatası bağlantıyı bozmamalı
    assert client.get(f"{ONEK}/users").status_code == 200


def test_ayni_ad_409(client):
    ad, uid, _ = _hesap_ac(client)
    try:
        y = client.post(f"{ONEK}/users", json={"username": ad, "role": "koc"})
        assert y.status_code == 409 and y.json()["detail"] == "username_taken"
    finally:
        _sil(uid)


def test_kapat_oturum_duser(client):
    ad, uid, gecici = _hesap_ac(client)
    try:
        koc, y = _giris(ad, gecici)
        assert y.status_code == 200
        assert koc.get("/api/v2/auth/me").status_code == 200

        assert client.post(f"{ONEK}/users/{uid}/close").status_code == 200
        assert koc.get("/api/v2/auth/me").status_code == 401
        assert _giris(ad, gecici)[1].status_code == 401

        assert client.post(f"{ONEK}/users/{uid}/open").status_code == 200
        assert _giris(ad, gecici)[1].status_code == 200
    finally:
        _sil(uid)


def test_sil_oturum_duser_ve_veri_gider(client):
    ad, uid, gecici = _hesap_ac(client)
    koc, _ = _giris(ad, gecici)
    _soru_ekle(uid, "silinecek soru")
    try:
        y = client.request("DELETE", f"{ONEK}/users/{uid}", json={"confirm_username": ad})
        assert y.status_code == 200, y.text
        assert koc.get("/api/v2/auth/me").status_code == 401
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM hesap.assistant_log WHERE user_id = %s;", (uid,))
                assert cur.fetchone()[0] == 0
                cur.execute("SELECT count(*) FROM hesap.users WHERE id = %s;", (uid,))
                assert cur.fetchone()[0] == 0
        finally:
            conn.close()
    finally:
        _sil(uid)


def test_sifirla_eski_sifre_gecmez_ve_403(client):
    ad, uid, gecici = _hesap_ac(client)
    try:
        koc, _ = _giris(ad, gecici)
        yeni = client.post(f"{ONEK}/users/{uid}/reset-password").json()["temp_password"]
        assert yeni != gecici
        assert koc.get("/api/v2/auth/me").status_code == 401
        assert _giris(ad, gecici)[1].status_code == 401

        koc2, y = _giris(ad, yeni)
        assert y.status_code == 200
        # geçici şifreyle yalnız şifre değiştirme serbest
        assert koc2.get("/api/v2/watchlist").status_code == 403
    finally:
        _sil(uid)


def test_bilinmeyen_kullanici_404(client):
    for yol, yontem in (("close", "post"), ("open", "post"), ("reset-password", "post")):
        y = client.post(f"{ONEK}/users/999999999/{yol}")
        assert y.status_code == 404 and y.json()["detail"] == "user_not_found"
    y = client.request("DELETE", f"{ONEK}/users/999999999", json={"confirm_username": "x"})
    assert y.status_code == 404 and y.json()["detail"] == "user_not_found"


def test_kendini_ve_son_yoneticiyi_kaldiramaz(client, monkeypatch):
    benim = _kendi_id(client)
    ben = client.get("/api/v2/auth/me").json()["user"]["username"]

    y = client.post(f"{ONEK}/users/{benim}/close")
    assert y.status_code == 409 and y.json()["detail"] == "cannot_remove_self"
    y = client.request("DELETE", f"{ONEK}/users/{benim}", json={"confirm_username": ben})
    assert y.status_code == 409 and y.json()["detail"] == "cannot_remove_self"

    # Son aktif yönetici: gerçek hesaplara dokunmadan, sayımı denetimli yaparak
    import admin_routes

    ad, uid, _ = _hesap_ac(client, "yonetici")
    try:
        monkeypatch.setattr(admin_routes.kullanicilar, "son_aktif_yonetici_mi", lambda cur, i: True)
        y = client.post(f"{ONEK}/users/{uid}/close")
        assert y.status_code == 409 and y.json()["detail"] == "cannot_remove_last_admin"
        y = client.request("DELETE", f"{ONEK}/users/{uid}", json={"confirm_username": ad})
        assert y.status_code == 409 and y.json()["detail"] == "cannot_remove_last_admin"
        monkeypatch.undo()
        # ikinci yönetici varken kapatılabilir
        assert client.post(f"{ONEK}/users/{uid}/close").status_code == 200
    finally:
        _sil(uid)


def test_son_aktif_yonetici_sayimi():
    ad1, ad2 = _ad(), _ad()
    conn = get_connection()
    try:
        id1, _ = kullanicilar.olustur(conn, ad1, "yonetici")
        id2, _ = kullanicilar.olustur(conn, ad2, "koc")
    finally:
        conn.close()
    try:
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                assert kullanicilar.son_aktif_yonetici_mi(cur, id2) is False  # koç hiçbir zaman
                # aktif yönetici sayısı >= 2 (pytest yöneticisi + bu) -> son değil
                assert kullanicilar.son_aktif_yonetici_mi(cur, id1) is False
        finally:
            conn.close()
    finally:
        _sil(id1)
        _sil(id2)


def test_silme_onayi(client):
    ad, uid, _ = _hesap_ac(client)
    try:
        y = client.request("DELETE", f"{ONEK}/users/{uid}", json={"confirm_username": "yanlis"})
        assert y.status_code == 400 and y.json()["detail"] == "confirm_mismatch"
        assert any(u["id"] == uid for u in client.get(f"{ONEK}/users").json())
    finally:
        _sil(uid)


def test_sorular_tum_koclar_ve_suzgec(client):
    ad1, u1, _ = _hesap_ac(client)
    ad2, u2, _ = _hesap_ac(client)
    try:
        _soru_ekle(u1, "birinci soru", status="ok", rating=-1)
        _soru_ekle(u2, "ikinci soru", status="unclear")
        _soru_ekle(u2, "ucuncu soru", status="need_entity")

        tum = client.get(f"{ONEK}/questions?limit=1000").json()
        mevcut = {s["question"]: s for s in tum}
        assert mevcut["birinci soru"]["username"] == ad1
        assert mevcut["ikinci soru"]["username"] == ad2
        assert tum == sorted(tum, key=lambda s: (s["created_at"], s["id"]), reverse=True)

        yalniz = client.get(f"{ONEK}/questions?user_id={u2}").json()
        assert {s["question"] for s in yalniz} == {"ikinci soru", "ucuncu soru"}

        belirsiz = client.get(f"{ONEK}/questions?user_id={u2}&status=unclear").json()
        assert [s["question"] for s in belirsiz] == ["ikinci soru"]

        liste = client.get(f"{ONEK}/questions?user_id={u2}&status=unclear,need_entity").json()
        assert len(liste) == 2

        puan = client.get(f"{ONEK}/questions?rating=-1&user_id={u1}").json()
        assert [s["question"] for s in puan] == ["birinci soru"]

        assert client.get(f"{ONEK}/questions?user_id={u1}&status=unclear").json() == []
        assert client.get(f"{ONEK}/questions?days=0").status_code == 422
        assert client.get(f"{ONEK}/questions?limit=1001").status_code == 422
    finally:
        _sil(u1)
        _sil(u2)


def test_koc_admin_ucuna_403(koc_client_yap):
    koc, _ = koc_client_yap()
    assert koc.get(f"{ONEK}/users").status_code == 403
    assert koc.get(f"{ONEK}/questions").status_code == 403
    assert koc.post(f"{ONEK}/users", json={"username": _ad(), "role": "koc"}).status_code == 403


def test_kendi_sifresini_sifirlayamaz(client):
    y = client.post(f"{ONEK}/users/{_kendi_id(client)}/reset-password")
    assert y.status_code == 409 and y.json()["detail"] == "cannot_reset_self"
    assert client.get("/api/v2/auth/me").status_code == 200       # oturum düşmedi


def test_yonetici_routerlari_kendi_denetimini_tasir():
    """Yol denetimi atlansa bile router düzeyindeki bağımlılık koçu reddeder."""
    from types import SimpleNamespace

    from fastapi import HTTPException

    import admin_routes
    import data_health_routes
    from hesap.bagimlilik import yonetici_gerekli

    for router in (admin_routes.router, data_health_routes.router):
        assert any(d.dependency is yonetici_gerekli for d in router.dependencies)

    def istek(kullanici):
        return SimpleNamespace(state=SimpleNamespace(kullanici=kullanici) if kullanici else SimpleNamespace())

    with pytest.raises(HTTPException) as hata:
        yonetici_gerekli(istek({"id": 1, "role": "koc"}))
    assert hata.value.status_code == 403 and hata.value.detail == "admin_only"
    with pytest.raises(HTTPException) as hata:
        yonetici_gerekli(istek(None))
    assert hata.value.status_code == 401
    yonetici_gerekli(istek({"id": 1, "role": "yonetici"}))
