from datetime import date

import pytest


@pytest.fixture
def test_oyunculari():
    """Biri aktif biri emekli iki geçici oyuncu ekler, test sonunda siler."""

    from db import get_connection

    conn = get_connection()

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO core.players
                (name, date_of_birth, position, is_active, market_value_eur, last_seen_date)
            VALUES ('Pytestović Đorđe Aktif', %s, 'Attack', true, 1000, current_date),
                   ('Pytestović Emekli', %s, 'Attack', false, 1000, '2019-05-01')
            RETURNING id;
            """,
            (date(2004, 1, 1), date(1980, 1, 1)),
        )
        idler = [r[0] for r in cur.fetchall()]
    conn.commit()

    yield idler

    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.players WHERE id = ANY(%s);", (idler,))
    conn.commit()
    conn.close()


def isimler(cevap):
    return [p["name"] for p in cevap.json()["players"]]


@pytest.mark.db
def test_emekli_oyuncu_varsayilan_aramada_cikmaz(client, test_oyunculari):
    varsayilan = client.get("/api/v2/players/search", params={"q": "pytestovic"})
    hepsi = client.get("/api/v2/players/search", params={"q": "pytestovic", "include_inactive": True})

    assert varsayilan.status_code == 200
    assert isimler(varsayilan) == ["Pytestović Đorđe Aktif"]
    assert set(isimler(hepsi)) == {"Pytestović Đorđe Aktif", "Pytestović Emekli"}


@pytest.mark.db
def test_aksan_duyarsiz_arama(client, test_oyunculari):
    cevap = client.get("/api/v2/players/search", params={"q": "djordje pytestovic"})

    assert "Pytestović Đorđe Aktif" in isimler(cevap)


@pytest.mark.db
def test_yas_filtresi(client, test_oyunculari):
    genc = client.get("/api/v2/players/search", params={"q": "pytestovic", "age_max": 23})

    assert all(p["age"] <= 23 for p in genc.json()["players"])


def test_gecersiz_pozisyon_reddedilir(client):
    assert client.get("/api/v2/players/search", params={"position": "Kaleci"}).status_code == 422
