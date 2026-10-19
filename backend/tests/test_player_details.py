import gzip
from pathlib import Path

import pandas as pd
import pytest

from ingest.fotmob.parsers import parse_player
from ingest.kaggle_loader import ozet_istatistik_json


FIXTURES = Path(__file__).parent / "fixtures"
SAHTE_FOTMOB_ID = -292462  # gerçek bir oyuncuyla çakışmasın


def test_kaggle_sezon_ozeti_per90():
    stats = ozet_istatistik_json(
        {"appearances": 30, "minutes": 1800, "goals": 10, "assists": 5, "yellow_cards": 3, "red_cards": 0}
    )

    assert stats["goals"] == {"value": 10.0, "per90": 0.5}
    assert stats["assists"]["per90"] == 0.25
    assert stats["appearances"]["value"] == 30.0


def test_kaggle_sezon_ozeti_dakikasiz_per90_bos():
    stats = ozet_istatistik_json(
        {"appearances": 1, "minutes": 0, "goals": 0, "assists": 0, "yellow_cards": 0, "red_cards": 0}
    )

    assert stats["goals"]["per90"] is None


@pytest.fixture
def sahte_oyuncu():
    from db import get_connection

    conn = get_connection()

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO core.players (name, fotmob_id) VALUES ('Pytest Detay', %s) RETURNING id;",
            (SAHTE_FOTMOB_ID,),
        )
        pid = cur.fetchone()[0]
    conn.commit()

    yield conn, pid

    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.players WHERE id = %s;", (pid,))
    conn.commit()
    conn.close()


@pytest.mark.db
def test_fotmob_detaylari_yuklenir_ve_tekrar_yuklemede_cogalmaz(sahte_oyuncu):
    from ingest.loader import load_fotmob_details

    conn, pid = sahte_oyuncu

    with gzip.open(FIXTURES / "fm_player_292462.html.gz", "rt", encoding="utf-8") as f:
        oyuncu = parse_player(f.read())

    def df(satirlar):
        return pd.DataFrame(satirlar).assign(fotmob_id=SAHTE_FOTMOB_ID)

    veriler = dict(
        matches=df(oyuncu["matches"]),
        shots=df(oyuncu["shots"]),
        positions=df(oyuncu["positions"]),
        stats=df([{k: v for k, v in oyuncu["season_stats"].items() if k != "stats"}]),
    )

    with conn.cursor() as cur:
        rapor = load_fotmob_details(cur, **veriler)
        load_fotmob_details(cur, **veriler)  # ikinci kez

        cur.execute("SELECT count(*) FROM core.player_matches WHERE player_id = %s;", (pid,))
        assert cur.fetchone()[0] == len(oyuncu["matches"]) == rapor["mac"]

        cur.execute("SELECT count(*), max(season), count(*) FILTER (WHERE xg IS NOT NULL) "
                    "FROM core.player_shots WHERE player_id = %s;", (pid,))
        assert cur.fetchone() == (20, "2026/2027", 20)

        cur.execute("SELECT position FROM core.player_positions WHERE player_id = %s AND is_main;", (pid,))
        assert cur.fetchone()[0] == "rightwinger"

        cur.execute("SELECT league_ref FROM core.player_matches WHERE player_id = %s AND league_ref = 'TUR1' LIMIT 1;",
                    (pid,))
        assert cur.fetchone() is not None  # FotMob lig 71 → bizim anahtarımız TUR1

    conn.rollback()
