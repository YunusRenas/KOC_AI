from uuid import uuid4

import pytest

from hesap import kullanicilar, oturum, sifre

pytestmark = pytest.mark.db


@pytest.fixture
def ortam():
    from db import get_connection

    conn = get_connection()
    onek = f"pytest-{uuid4().hex[:8]}"

    def yeni(ek="", role="koc"):
        return kullanicilar.olustur(conn, f"{onek}{ek}", role)

    yield type("Ortam", (), {"conn": conn, "onek": onek, "yeni": staticmethod(yeni)})

    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM hesap.users WHERE username ILIKE %s;", (onek + "%",))
    conn.commit()
    conn.close()


def _oturum_sayisi(conn, uid):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM hesap.sessions WHERE user_id = %s;", (uid,))
        return cur.fetchone()[0]


def test_olustur_ve_giris(ortam):
    uid, gecici = ortam.yeni()
    with ortam.conn.cursor() as cur:
        k = kullanicilar.bul(cur, uid)
    assert sifre.dogru_mu(gecici, k["password_hash"])
    assert k["must_change_password"] is True
    assert k["role"] == "koc" and k["lang"] == "tr" and k["is_active"] is True


def test_ad_harf_ve_bosluk(ortam):
    uid, _ = kullanicilar.olustur(ortam.conn, f"PyTest-{ortam.onek[7:]} ", "koc")
    with ortam.conn.cursor() as cur:
        assert kullanicilar.bul_ad(cur, ortam.onek)["id"] == uid
        liste = kullanicilar.listele(cur)
    assert uid in [k["id"] for k in liste]
    assert all("password_hash" not in k for k in liste)
    with pytest.raises(ValueError, match="username_taken"):
        kullanicilar.olustur(ortam.conn, ortam.onek, "koc")


def test_gecersiz_ad(ortam):
    for ad in ("a b", "", "   ", "a" * 33):
        with pytest.raises(ValueError, match="invalid_username"):
            kullanicilar.olustur(ortam.conn, ad, "koc")
    # 32 karakter geçerli
    kullanicilar.olustur(ortam.conn, ortam.onek + "x" * (32 - len(ortam.onek)), "koc")


def test_oturum_ac_kapat(ortam):
    uid, _ = ortam.yeni()
    anahtar = oturum.ac(ortam.conn, uid)
    assert oturum.kullanici(ortam.conn, anahtar)["id"] == uid
    with ortam.conn.cursor() as cur:
        assert kullanicilar.bul(cur, uid)["last_login_at"] is not None
    oturum.kapat(ortam.conn, anahtar)
    assert oturum.kullanici(ortam.conn, anahtar) is None
    assert oturum.kullanici(ortam.conn, "yok") is None


def test_oturum_suresi_dolar_ve_uzar(ortam):
    uid, _ = ortam.yeni()
    anahtar = oturum.ac(ortam.conn, uid)
    with ortam.conn.cursor() as cur:
        cur.execute("UPDATE hesap.sessions SET expires_at = now() - interval '1 minute' WHERE user_id = %s;", (uid,))
    ortam.conn.commit()
    assert oturum.kullanici(ortam.conn, anahtar) is None
    oturum.hepsini_kapat(ortam.conn, uid)

    anahtar = oturum.ac(ortam.conn, uid)
    with ortam.conn.cursor() as cur:
        cur.execute("UPDATE hesap.sessions SET expires_at = now() + interval '5 days' WHERE user_id = %s;", (uid,))
    ortam.conn.commit()
    assert oturum.kullanici(ortam.conn, anahtar)["id"] == uid
    with ortam.conn.cursor() as cur:
        cur.execute("SELECT expires_at > now() + interval '29 days' FROM hesap.sessions WHERE user_id = %s;", (uid,))
        assert cur.fetchone()[0] is True


def test_kapatilan_hesabin_oturumu_duser(ortam):
    uid, _ = ortam.yeni()
    anahtar = oturum.ac(ortam.conn, uid)
    kullanicilar.durum_yaz(ortam.conn, uid, False)
    assert oturum.kullanici(ortam.conn, anahtar) is None
    assert _oturum_sayisi(ortam.conn, uid) == 0


def test_sifre_sifirla_oturumlari_kapatir(ortam):
    uid, _ = ortam.yeni()
    kullanicilar.sifre_degistir(ortam.conn, uid, "yeni-sifre-12")
    anahtar = oturum.ac(ortam.conn, uid)
    yeni = kullanicilar.sifre_sifirla(ortam.conn, uid)
    assert oturum.kullanici(ortam.conn, anahtar) is None
    with ortam.conn.cursor() as cur:
        k = kullanicilar.bul(cur, uid)
    assert k["must_change_password"] is True
    assert sifre.dogru_mu(yeni, k["password_hash"])


def test_sifre_degistir_ve_dil(ortam):
    uid, _ = ortam.yeni()
    kullanicilar.sifre_degistir(ortam.conn, uid, "yeni-sifre-12")
    kullanicilar.dil_yaz(ortam.conn, uid, "en")
    with ortam.conn.cursor() as cur:
        k = kullanicilar.bul(cur, uid)
    assert k["must_change_password"] is False and k["lang"] == "en"
    assert sifre.dogru_mu("yeni-sifre-12", k["password_hash"])


def test_hepsini_kapat_haric_anahtar(ortam):
    uid, _ = ortam.yeni()
    a, b, c = (oturum.ac(ortam.conn, uid) for _ in range(3))
    oturum.hepsini_kapat(ortam.conn, uid, haric_anahtar=b)
    assert oturum.kullanici(ortam.conn, b)["id"] == uid
    assert oturum.kullanici(ortam.conn, a) is None and oturum.kullanici(ortam.conn, c) is None
    oturum.hepsini_kapat(ortam.conn, uid)
    assert _oturum_sayisi(ortam.conn, uid) == 0


def test_sil_kaskad(ortam):
    uid, _ = ortam.yeni()
    oturum.ac(ortam.conn, uid)
    kullanicilar.sil(ortam.conn, uid)
    assert _oturum_sayisi(ortam.conn, uid) == 0
    with ortam.conn.cursor() as cur:
        assert kullanicilar.bul(cur, uid) is None
