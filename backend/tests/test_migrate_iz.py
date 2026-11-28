import pytest

import migrate
from db import get_connection


def _yaz(klasor, ad, ilk_satir=None):
    govde = "SELECT 1;\n"
    (klasor / ad).write_text((ilk_satir + "\n" if ilk_satir else "") + govde, encoding="utf-8")


def test_iz_basligi_okunur(tmp_path):
    _yaz(tmp_path, "001_a.sql", "-- iz: hesap")
    assert migrate.dosya_izi(tmp_path / "001_a.sql") == "hesap"


def test_varsayilan_core(tmp_path):
    _yaz(tmp_path, "001_a.sql", "-- yalnız bir açıklama")
    _yaz(tmp_path, "002_b.sql")
    assert migrate.dosya_izi(tmp_path / "001_a.sql") == "core"
    assert migrate.dosya_izi(tmp_path / "002_b.sql") == "core"


def test_kod_core_seviyesi(tmp_path):
    _yaz(tmp_path, "001_a.sql")
    _yaz(tmp_path, "002_b.sql")
    _yaz(tmp_path, "003_c.sql", "-- iz: hesap")
    assert migrate.kod_core_seviyesi(tmp_path) == "002_b"


@pytest.mark.db
def test_public_kayitlari_izlere_tasinir():
    conn = get_connection()
    try:
        migrate.migrate(conn)
        sayim = {}
        for tur in ("core", "hesap"):
            with conn.cursor() as cur:
                cur.execute(f"SELECT version FROM {tur}.schema_migrations ORDER BY version;")
                sayim[tur] = [r[0] for r in cur.fetchall()]
        assert len(sayim["core"]) >= 23 and "001_core_schema" in " ".join(sayim["core"])
        assert [v[:3] for v in sayim["hesap"]][:4] == ["024", "025", "026", "027"]
        assert not set(sayim["core"]) & set(sayim["hesap"])

        # İkinci çalıştırma: yeni bir şey uygulanmaz, kayıt sayıları değişmez
        assert migrate.migrate(conn) == []
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM core.schema_migrations;")
            assert cur.fetchone()[0] == len(sayim["core"])
            assert migrate.core_seviyesi(cur) == sayim["core"][-1]
    finally:
        conn.close()


@pytest.mark.db
def test_yalniz_hesap_izi_core_dosyasi_uygulamaz(tmp_path):
    _yaz(tmp_path, "900_x.sql", "-- iz: hesap")
    _yaz(tmp_path, "901_y.sql")
    # Gerçek DB'ye iz yazmamak için işlem içinde çalışıp geri alınır
    conn = get_connection()
    try:
        bekleyen = migrate.bekleyenler(conn, klasor=tmp_path, izler=("hesap",))
        assert [d.stem for d in bekleyen] == ["900_x"]
    finally:
        conn.close()
