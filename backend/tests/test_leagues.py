import pytest

from ingest.leagues import BY_KEY, LEAGUES


def test_anahtarlar_ve_kodlar_benzersiz():
    assert len(BY_KEY) == len(LEAGUES)

    tm = [lg.tm_code for lg in LEAGUES if lg.tm_code]
    fm = [lg.fotmob_id for lg in LEAGUES if lg.fotmob_id]

    assert len(tm) == len(set(tm))
    assert len(fm) == len(set(fm))


def test_alanlar_gecerli():
    for lg in LEAGUES:
        assert lg.tier in (1, 2)
        assert lg.region in {"top5", "turkey", "europe2", "balkans", "south_america"}
        assert lg.data_level in ("A", "B", "C", None)


def test_kullanicinin_istedigi_bolgeler_kapsamda():
    bolgeler = {lg.region for lg in LEAGUES}

    assert {"top5", "turkey", "europe2", "balkans", "south_america"} <= bolgeler


@pytest.mark.db
def test_competitions_tablosuna_senkron():
    from db import get_connection
    from ingest.leagues import sync_competitions

    conn = get_connection()

    try:
        sync_competitions(conn)
        sync_competitions(conn)  # ikinci kez çalıştırmak çoğaltmamalı

        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM core.competitions;")
            assert cur.fetchone()[0] == len(LEAGUES)
    finally:
        conn.close()
