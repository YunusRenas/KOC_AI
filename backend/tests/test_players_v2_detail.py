from datetime import date, timedelta

import pytest


@pytest.fixture
def profil_oyuncusu():
    """Detay verileri dolu geçici bir oyuncu; test sonunda silinir (CASCADE)."""

    from db import get_connection

    conn = get_connection()
    bugun = date.today()

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO core.players (name, date_of_birth, position, is_active, last_seen_date) "
            "VALUES ('Pytest Profil', '2001-02-01', 'Defender', true, current_date) RETURNING id;"
        )
        pid = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO core.player_injuries (player_id, injury_raw, date_from, date_until, days_out) "
            "VALUES (%s, 'Hamstring injury', %s, %s, 20), (%s, 'Knee injury', '2024-01-01', '2024-02-01', 31);",
            (pid, bugun - timedelta(days=5), bugun + timedelta(days=10), pid),
        )
        cur.execute(
            "INSERT INTO core.player_market_values (player_id, date, value_eur) "
            "VALUES (%s, '2025-01-01', 500000), (%s, '2026-01-01', 800000);",
            (pid, pid),
        )
        cur.execute(
            "INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
            "VALUES (%s, 'fotmob', 'BUL1', '2026/2027', 384, '{\"goals\": {\"value\": 1}}'), "
            "       (%s, 'kaggle_tm', 'tm:XX', '2025/2026', 1500, '{\"goals\": {\"value\": 2}}');",
            (pid, pid),
        )
        cur.execute(
            "INSERT INTO core.player_matches (player_id, source, match_id, date, minutes, rating) "
            "VALUES (%s, 'fotmob', 1, '2026-10-01', 90, 7.1), (%s, 'fotmob', 2, '2026-10-08', 0, NULL);",
            (pid, pid),
        )
        cur.execute(
            "INSERT INTO core.player_positions (player_id, position, label, matches, is_main, pitch_x, pitch_y) "
            "VALUES (%s, 'rightback', 'Right Back', 8, true, 0.83, 0.74);",
            (pid,),
        )
    conn.commit()

    yield pid

    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.players WHERE id = %s;", (pid,))
    conn.commit()
    conn.close()


@pytest.mark.db
def test_profil(client, profil_oyuncusu):
    p = client.get(f"/api/v2/players/{profil_oyuncusu}").json()["player"]

    assert p["name"] == "Pytest Profil"
    assert p["positions"][0]["position"] == "rightback"
    assert p["current_season"]["season"] == "2026/2027"
    assert p["current_injury"]["injury_raw"] == "Hamstring injury"  # bitmemiş sakatlık


@pytest.mark.db
def test_gecmis_siralari(client, profil_oyuncusu):
    h = client.get(f"/api/v2/players/{profil_oyuncusu}/history").json()

    assert [d["value_eur"] for d in h["market_values"]] == [500000, 800000]  # eskiden yeniye
    assert [s["season"] for s in h["seasons"]] == ["2026/2027", "2025/2026"]  # yeniden eskiye
    assert h["seasons"][0]["league"] is not None  # takip edilen lig adı eklenir
    assert len(h["injuries"]) == 2


@pytest.mark.db
def test_maclar_yeniden_eskiye_ve_bos_reyting(client, profil_oyuncusu):
    maclar = client.get(f"/api/v2/players/{profil_oyuncusu}/matches").json()["matches"]

    assert [m["match_id"] for m in maclar] == [2, 1]
    assert maclar[0]["rating"] is None


@pytest.mark.db
@pytest.mark.parametrize("yol", ["", "/history", "/matches", "/shots"])
def test_olmayan_oyuncu_404(client, yol):
    assert client.get(f"/api/v2/players/987654321{yol}").status_code == 404


@pytest.mark.db
def test_lig_listesi(client):
    ligler = client.get("/api/v2/competitions").json()["competitions"]

    assert len(ligler) >= 30
    assert ligler[0]["region"] == "turkey"  # Türk ligleri başta
