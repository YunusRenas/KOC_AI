from datetime import date, timedelta

import pytest

from watchlist_routes import uyarilar


def satir(**kw):
    taban = dict(injury_raw=None, injury_until=None, contract_days=None, is_active=True,
                 market_value_eur=1_000_000, value_at_add=1_000_000)
    return {**taban, **kw}


def test_uyari_yok():
    assert uyarilar(satir()) == []


def test_sakatlik_sozlesme_ve_deger_uyarilari():
    u = uyarilar(satir(injury_raw="Knee injury", injury_until="2026-12-01", contract_days=90,
                       market_value_eur=1_500_000))
    anahtar = {x["key"]: x for x in u}

    assert anahtar["injured"]["until"] == "2026-12-01"
    assert anahtar["contract_ending"]["days"] == 90
    assert anahtar["value_up"]["pct"] == 50


def test_kucuk_deger_degisimi_ve_bitmis_sozlesme_uyari_degil():
    u = uyarilar(satir(market_value_eur=1_050_000, contract_days=-10))
    assert u == []


def test_deger_dususu():
    assert uyarilar(satir(market_value_eur=700_000)) == [{"key": "value_down", "pct": -30}]


@pytest.fixture
def izlenen_oyuncu():
    from db import get_connection

    conn = get_connection()

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO core.players (name, date_of_birth, position, is_active, market_value_eur, contract_until) "
            "VALUES ('Pytest İzleme', '2000-01-01', 'Attack', true, 2000000, %s) RETURNING id;",
            (date.today() + timedelta(days=60),),
        )
        pid = cur.fetchone()[0]
    conn.commit()

    yield pid

    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.players WHERE id = %s;", (pid,))
    conn.commit()
    conn.close()


@pytest.mark.db
def test_ekle_listele_guncelle_sil(client, izlenen_oyuncu):
    pid = izlenen_oyuncu

    assert client.put(f"/api/v2/watchlist/{pid}", json={"note": " sol bek adayı "}).json()["note"] == "sol bek adayı"
    assert pid in client.get("/api/v2/watchlist/ids").json()["ids"]

    o = next(x for x in client.get("/api/v2/watchlist").json()["players"] if x["id"] == pid)
    assert o["value_at_add"] == 2_000_000
    assert {"key": "contract_ending", "days": 60} in o["alerts"]

    # Tekrar eklemek notu günceller, eklenme değerini değiştirmez
    client.put(f"/api/v2/watchlist/{pid}", json={"note": None})
    o = next(x for x in client.get("/api/v2/watchlist").json()["players"] if x["id"] == pid)
    assert o["note"] is None and o["value_at_add"] == 2_000_000

    assert client.delete(f"/api/v2/watchlist/{pid}").status_code == 200
    assert client.delete(f"/api/v2/watchlist/{pid}").status_code == 404


@pytest.mark.db
def test_olmayan_oyuncu_eklenemez(client):
    assert client.put("/api/v2/watchlist/999999999", json={}).status_code == 404


def test_veride_olmayan_oyuncuya_uyari_yok():
    bos = dict(injury_raw=None, injury_until=None, contract_days=None, is_active=None,
               market_value_eur=None, value_at_add=1_000_000)
    assert uyarilar({**bos, "missing": True}) == []
