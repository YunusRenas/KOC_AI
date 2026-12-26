import os
import tempfile

import pytest


# API açılırken asistan modeli arka planda yüklenmesin (testler yavaşlamasın)
os.environ.setdefault("KOC_ASISTAN_ONYUKLE", "0")
# Testlerde brifing zamanlayıcısı ağdan veri çekmesin
os.environ.setdefault("KOC_BRIFING_ZAMANLAYICI", "0")
# API açılışı log dosyasını gerçek data_lake'e değil geçici klasöre yazsın
os.environ.setdefault("LOG_DIR", tempfile.mkdtemp(prefix="koc_log_"))


def _veritabani_var_mi():
    try:
        from db import get_connection

        conn = get_connection()
        conn.close()
        return True
    except Exception:
        return False


VERITABANI_VAR = _veritabani_var_mi()


# Hesap açan fixture'lar veritabanı ister; bunları kullanan testler de "db" işaretli sayılır
DB_FIXTURELARI = {"client", "gecici_kullanici", "koc_client_yap"}


def pytest_collection_modifyitems(config, items):
    if VERITABANI_VAR:
        return

    atla = pytest.mark.skip(reason="Veritabanı bağlantısı yok")

    for item in items:
        if "db" in item.keywords or DB_FIXTURELARI & set(item.fixturenames):
            item.add_marker(atla)


PYTEST_SIFRESI = "pytest-sifre-123456"


def _hesap_olustur(rol, gecici_kalsin=False):
    """Pytest kullanıcısı açar; gecici_kalsin değilse şifreyi değiştirip bayrağı temizler."""
    from uuid import uuid4

    from db import get_connection
    from hesap import kullanicilar

    ad = f"pytest-{rol}-{uuid4().hex[:8]}"
    conn = get_connection()
    try:
        user_id, gecici = kullanicilar.olustur(conn, ad, rol)
        if gecici_kalsin:
            return ad, user_id, gecici
        kullanicilar.sifre_degistir(conn, user_id, PYTEST_SIFRESI)
    finally:
        conn.close()
    return ad, user_id, PYTEST_SIFRESI


def _giris_yap(ad, sifre):
    from fastapi.testclient import TestClient

    import api

    c = TestClient(api.app)
    yanit = c.post("/api/v2/auth/login", json={"username": ad, "password": sifre})
    assert yanit.status_code == 200, yanit.text
    return c


@pytest.fixture(scope="session", autouse=True)
def _pytest_kullanicilarini_sil():
    """Oturum sonunda pytest-* kullanıcılarını (ve oturumlarını) siler."""
    yield

    if not VERITABANI_VAR:
        return

    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM hesap.users WHERE username LIKE 'pytest-%';")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="session")
def client():
    """Giriş yapmış yönetici istemcisi (mevcut testler bunu kullanır)."""
    ad, _, sifre = _hesap_olustur("yonetici")
    return _giris_yap(ad, sifre)


@pytest.fixture(scope="session")
def anonim_client():
    from fastapi.testclient import TestClient

    import api

    return TestClient(api.app)


@pytest.fixture
def gecici_kullanici():
    """Geçici koç kullanıcısının id'si; test sonunda silinir (kişisel satırları da kaskadla gider)."""
    from db import get_connection
    from hesap import kullanicilar

    _, user_id, _ = _hesap_olustur("koc", gecici_kalsin=True)
    yield user_id

    conn = get_connection()
    try:
        kullanicilar.sil(conn, user_id)
    finally:
        conn.close()


@pytest.fixture
def koc_client_yap():
    """Fabrika: koc_client_yap(gecici=False) -> (TestClient, user_id)."""

    def yap(gecici=False):
        ad, user_id, sifre = _hesap_olustur("koc", gecici_kalsin=gecici)
        return _giris_yap(ad, sifre), user_id

    return yap
