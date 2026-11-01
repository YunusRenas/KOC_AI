"""GET /api/v2/opponent/{club_id}/play (8.7b): biçim, kapsam bayrakları, based_on, zayıf halka profil ligi."""

import contextlib
import json

import pytest

from db import get_connection


LIG, BASKA_LIG = "PYT1", "PYT2"
TAKIM = 987700001
MACLAR = [987700011, 987700012, 987700013]
TM_MAC = 987700014


def _ist_satiri(mac, oyuncu_id, ref, takim=f"fm:{TAKIM}", dakika=90):
    return (mac, takim, ref, oyuncu_id, f"Oyuncu {ref}", False, "2026-10-01", 2026, LIG, dakika, 2.0, 5.0, 0.2,
            40.0, 50.0)


@contextlib.contextmanager
def _gecici_takim(istatistik=True, dokunus=True, tm_mac=False, profil_ligi=LIG, ayrildi=False):
    """Geçici lig + kulüp + oyuncu + 3 FotMob maçı (+ isteğe bağlı 1 Transfermarkt maçı); çıkışta siler."""

    conn = get_connection()
    kulup_id = oyuncu_id = None

    try:
        with conn.cursor() as cur:
            for anahtar in (LIG, BASKA_LIG):
                cur.execute("INSERT INTO core.competitions (key, name, country, tier, region) "
                            "VALUES (%s, 'Pytest Lig', 'Pytest', 1, 'pytest');", (anahtar,))
            cur.execute("INSERT INTO core.clubs (name, competition_key) VALUES ('Pytest Kulüp', %s) RETURNING id;",
                        (LIG,))
            kulup_id = cur.fetchone()[0]
            cur.execute("INSERT INTO core.players (name, position, current_club_id) "
                        "VALUES ('Pytest Stoper', 'Defender', %s) RETURNING id;", (kulup_id,))
            oyuncu_id = cur.fetchone()[0]
            if ayrildi:
                cur.execute("UPDATE core.players SET current_club_id = NULL WHERE id = %s;", (oyuncu_id,))

            for i, mac in enumerate(MACLAR):
                cur.execute(
                    "INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, club_id, date, season, "
                    "competition_ref, is_home, goals_for, goals_against) "
                    "VALUES ('fotmob', %s, %s, 'fm:987700099', %s, %s, 2026, %s, true, 1, 0);",
                    (mac, f"fm:{TAKIM}", kulup_id, f"2026-10-0{i + 1}", LIG),
                )
            if tm_mac:
                cur.execute(
                    "INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, club_id, date, season, "
                    "competition_ref, is_home, goals_for, goals_against) "
                    "VALUES ('kaggle_tm', %s, 'tm:1', 'tm:2', %s, '2026-10-20', 2026, %s, true, 0, 0);",
                    (TM_MAC, kulup_id, LIG),
                )

            if istatistik:
                for mac in MACLAR:
                    for satir in (_ist_satiri(mac, oyuncu_id, "fm:1001"),
                                  _ist_satiri(mac, None, "fm:9001", takim="fm:987700099")):
                        cur.execute(
                            "INSERT INTO core.match_player_stats (match_id, team_ref, player_ref, player_id, name, "
                            "is_goalkeeper, date, season, competition_ref, minutes, chances_created, "
                            "passes_final_third, xa, passes_ok, passes_total) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);",
                            satir,
                        )
            if dokunus:
                for mac in MACLAR:
                    cur.execute(
                        "INSERT INTO core.match_player_touches (match_id, team_ref, player_ref, player_id, date, "
                        "season, competition_ref, xs, ys) VALUES (%s, %s, 'fm:1001', %s, '2026-10-01', 2026, %s, "
                        "%s, %s);",
                        (mac, f"fm:{TAKIM}", oyuncu_id, LIG, [30.0] * 20, [10.0] * 20),
                    )

            stats = {"dribbled_past": {"p90": 3.0, "pct": None, "percentile": 8},
                     "dispossessed": {"p90": 0.5, "pct": None, "percentile": 70}}
            cur.execute(
                "INSERT INTO core.player_match_profile (player_id, season, competition_ref, club_id, position_group, "
                "matches, minutes, stats, peer_count, heat_matches_season, heat_matches_last5) "
                "VALUES (%s, 2026, %s, %s, 'DEF', 10, 900, %s, 30, 0, 0);",
                (oyuncu_id, profil_ligi, kulup_id, json.dumps(stats)),
            )

        conn.commit()
        yield kulup_id, oyuncu_id
    finally:
        conn.rollback()

        with conn.cursor() as cur:
            hepsi = MACLAR + [TM_MAC]
            cur.execute("DELETE FROM core.match_player_touches WHERE match_id = ANY(%s);", (hepsi,))
            cur.execute("DELETE FROM core.match_player_stats WHERE match_id = ANY(%s);", (hepsi,))
            cur.execute("DELETE FROM core.team_matches WHERE match_id = ANY(%s);", (hepsi,))
            if oyuncu_id:
                cur.execute("DELETE FROM core.player_match_profile WHERE player_id = %s;", (oyuncu_id,))
                cur.execute("DELETE FROM core.players WHERE id = %s;", (oyuncu_id,))
            if kulup_id:
                cur.execute("DELETE FROM core.clubs WHERE id = %s;", (kulup_id,))
            cur.execute("DELETE FROM core.competitions WHERE key = ANY(%s);", ([LIG, BASKA_LIG],))

        conn.commit()
        conn.close()


def _istek(client, kulup_id, last=10):
    yanit = client.get(f"/api/v2/opponent/{kulup_id}/play", params={"last": last})
    assert yanit.status_code == 200, yanit.text
    return yanit.json()


@pytest.mark.db
def test_bicim(client):
    with _gecici_takim() as (kid, oid):
        v = _istek(client, kid)

    assert set(v) == {"ok", "coverage", "based_on", "average_shape", "zones", "playmakers", "weak_links"}
    assert v["ok"] is True and v["coverage"] == {"stats": True, "touches": True}
    assert v["based_on"] == {"stats": 3, "touches": 3, "requested": 10}
    assert v["zones"]["lanes"] == {"left": 100, "center": 0, "right": 0}
    assert v["zones"]["thirds"] == {"own": 100, "middle": 0, "final": 0}
    assert len(v["zones"]["grid"]) == 294
    assert [p["player_id"] for p in v["playmakers"]] == [oid]          # karşı takım oyuncusu yok
    assert v["playmakers"][0]["pass_share"] == 100
    # Adlar iki listede de bizim kayıttan (muhtemel 11 / FotMob yazımı değil)
    assert v["playmakers"][0]["name"] == "Pytest Stoper"
    assert v["weak_links"] == [{"player_id": oid, "name": "Pytest Stoper", "position_group": "DEF",
                                "signal": "dribbled_past", "percentile": 8, "season_minutes": 900}]


@pytest.mark.db
def test_404(client):
    assert client.get("/api/v2/opponent/999999999/play").status_code == 404


@pytest.mark.db
def test_istatistiksiz_lig(client):
    with _gecici_takim(istatistik=False, dokunus=False) as (kid, _):
        v = _istek(client, kid)

    assert v["coverage"] == {"stats": False, "touches": False}
    assert v["playmakers"] == [] and v["weak_links"] == [] and v["zones"] is None


@pytest.mark.db
def test_dokunussuz_lig(client):
    with _gecici_takim(dokunus=False) as (kid, _):
        v = _istek(client, kid)

    assert v["coverage"] == {"stats": True, "touches": False}
    assert v["zones"] is None and v["average_shape"] is None and v["playmakers"]


@pytest.mark.db
def test_based_on_karisik_kaynak(client):
    with _gecici_takim(tm_mac=True) as (kid, _):
        v = _istek(client, kid, last=4)

    assert v["based_on"] == {"stats": 3, "touches": 3, "requested": 4}


@pytest.mark.db
def test_zayif_halka_baska_lig_satiri(client):
    with _gecici_takim(profil_ligi=BASKA_LIG) as (kid, _):
        v = _istek(client, kid)

    assert v["weak_links"] == []


@pytest.mark.db
def test_last_sinirlari(client):
    assert client.get("/api/v2/opponent/1/play", params={"last": 2}).status_code == 422
    assert client.get("/api/v2/opponent/1/play", params={"last": 61}).status_code == 422


@pytest.mark.db
def test_ayrilan_oyuncu_listelerde_yok(client):
    with _gecici_takim(ayrildi=True) as (kid, _):
        v = _istek(client, kid)

    assert v["coverage"]["stats"] is True
    assert v["playmakers"] == [] and v["weak_links"] == []
