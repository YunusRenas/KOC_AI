import pytest

from players_v2_routes import ayni_seviyede


HAALAND = {"league_elo": 1720.0, "market_value_eur": 180_000_000}


def aday(elo, deger):
    return {"league_elo": elo, "market_value_eur": deger}


def test_lig_gucu_cok_farkli_olan_elenir():
    assert not ayni_seviyede(HAALAND, aday(1480.0, 80_000_000))      # ör. Kolombiya ligi


def test_deger_dort_kattan_fazla_farkliysa_elenir():
    assert not ayni_seviyede(HAALAND, aday(1700.0, 40_000_000))      # 180 / 4 = 45 mn altı
    assert not ayni_seviyede({"league_elo": 1500.0, "market_value_eur": 1_000_000}, aday(1500.0, 5_000_000))


def test_ayni_seviyedeki_kalir():
    assert ayni_seviyede(HAALAND, aday(1640.0, 60_000_000))
    assert ayni_seviyede(HAALAND, aday(1820.0, 45_000_000))          # sınırlar dahil


def test_bilgisi_eksik_aday_elenmez():
    assert ayni_seviyede(HAALAND, aday(None, 60_000_000))
    assert ayni_seviyede(HAALAND, aday(1700.0, None))
    assert ayni_seviyede({"league_elo": None, "market_value_eur": None}, aday(1200.0, 1))


@pytest.mark.db
def test_uc_nokta_ayni_seviyede_sadece_uygunlari_dondurur(client):
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT player_id FROM core.player_similar GROUP BY player_id ORDER BY player_id LIMIT 1;")
            satir = cur.fetchone()
    finally:
        conn.close()
    if satir is None:
        pytest.skip("benzerlik tablosu boş")

    ayni = client.get(f"/api/v2/players/{satir[0]}/similar?level=same&limit=50").json()
    hepsi = client.get(f"/api/v2/players/{satir[0]}/similar?level=all&limit=50").json()

    assert ayni["level"] == "same" and hepsi["level"] == "all"
    assert len(hepsi["players"]) == hepsi["candidates"] >= len(ayni["players"])
    assert {p["id"] for p in ayni["players"]} <= {p["id"] for p in hepsi["players"]}
    assert all("league_elo" in p and "market_value_eur" in p for p in hepsi["players"])
