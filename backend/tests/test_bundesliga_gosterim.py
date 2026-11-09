"""Bundesliga sezon koşu toplamının profil ve 12 ay (karşılaştırma) uçlarında gösterilmesi."""

import contextlib
import json

import pytest

from db import get_connection


BL = {"physical_metrics_distance_covered": {"value": 89300.0, "per90": 9922.2, "pct90": 70},
      "physical_metrics_number_of_sprints": {"value": 34, "per90": 3.78, "pct90": 40},
      "physical_metrics_intensive_runs": {"value": 318, "per90": 35.3, "pct90": 55},
      "physical_metrics_topspeed": {"value": 32.09, "per90": 32.09, "pct90": 60},
      "matches_played": 9, "dfl_id": "DFL-OBJ-X"}
FM_KOSU = {"physical_metrics_distance_covered": {"value": 50000.0, "per90": 11000.0, "pct90": 80}}


AD = "Pytest BL Gosterim"


def _kalintilari_sil(cur):
    """Öldürülmüş eski bir test çalıştırmasının bıraktığı kayıtlar (commit ediliyorlar; API ayrı bağlantı kullanır)."""
    for tablo in ("player_profile_12m", "player_season_stats"):
        cur.execute(f"DELETE FROM core.{tablo} WHERE player_id IN (SELECT id FROM core.players WHERE name = %s);", (AD,))
    cur.execute("DELETE FROM core.players WHERE name = %s;", (AD,))


@contextlib.contextmanager
def _oyuncu(fotmob_stats, bundesliga_stats, profil_stats=None):
    conn = get_connection()
    oid = None
    try:
        with conn.cursor() as cur:
            _kalintilari_sil(cur)
            cur.execute("INSERT INTO core.players (name, position) VALUES (%s, 'Midfield') RETURNING id;", (AD,))
            oid = cur.fetchone()[0]
            cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                        "VALUES (%s, 'fotmob', 'GER1', '2026/2027', 810, %s);", (oid, json.dumps(fotmob_stats)))
            if bundesliga_stats is not None:
                cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                            "VALUES (%s, 'bundesliga', 'GER1', '2026/2027', 810, %s);", (oid, json.dumps(bundesliga_stats)))
            if profil_stats is not None:
                cur.execute("INSERT INTO core.player_profile_12m (player_id, window_start, window_end, competition_ref, "
                            "position_group, matches, minutes, leagues, stats, peer_count) VALUES "
                            "(%s, '2025-11-01', '2026-11-01', 'GER1', 'MID', 9, 810, '[]', %s, 20);", (oid, json.dumps(profil_stats)))
        conn.commit()
        yield oid
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            if oid:
                for tablo in ("player_profile_12m", "player_season_stats"):
                    cur.execute(f"DELETE FROM core.{tablo} WHERE player_id = %s;", (oid,))
                cur.execute("DELETE FROM core.players WHERE id = %s;", (oid,))
        conn.commit()
        conn.close()


@pytest.mark.db
def test_profil_bundesliga_kosusunu_ekler(client):
    with _oyuncu({"goals": {"value": 3}}, BL) as oid:
        s = client.get(f"/api/v2/players/{oid}").json()["player"]["current_season"]
    assert s["physical_source"] == "bundesliga"
    assert s["stats"]["physical_metrics_distance_covered"]["per90"] == 9922.2
    assert s["stats"]["physical_metrics_intensive_runs"]["value"] == 318 and s["stats"]["goals"]["value"] == 3


@pytest.mark.db
def test_profil_fotmob_kosusu_varsa_eklemez(client):
    with _oyuncu(FM_KOSU, BL) as oid:
        s = client.get(f"/api/v2/players/{oid}").json()["player"]["current_season"]
    assert "physical_source" not in s
    assert s["stats"]["physical_metrics_distance_covered"]["per90"] == 11000.0


PAS = {"passes": {"p90": 40.0, "pct": 85, "percentile": 60}}


@pytest.mark.db
def test_12_ay_bundesliga_kosusuna_duser(client):
    with _oyuncu({"goals": {"value": 3}}, BL, PAS) as oid:
        st = client.get(f"/api/v2/players/{oid}/profile-12m").json()["stats"]
    assert st["distance"] == {"p90": 9922.2, "percentile": 70, "source": "bundesliga"}
    assert st["top_speed"]["value"] == 32.09 and st["top_speed"]["p90"] is None and st["top_speed"]["source"] == "bundesliga"
    assert st["passes"]["p90"] == 40.0


@pytest.mark.db
def test_12_ay_mac_kosusu_varsa_eklemez(client):
    profil = {**PAS, "distance": {"p90": 10500.0, "pct": None, "percentile": 50, "minutes": 810}}
    with _oyuncu({"goals": {"value": 3}}, BL, profil) as oid:
        st = client.get(f"/api/v2/players/{oid}/profile-12m").json()["stats"]
    assert st["distance"]["p90"] == 10500.0 and "source" not in st["distance"]


@pytest.mark.db
def test_asistan_yolu_bundesliga_kosusu_eklemez():
    # 8.8 ölçüm dondurması: asistanın çağırdığı fonksiyonlar (doğrudan çağrı) Bundesliga koşusunu eklemez; yalnız web uçları
    from players_v2_routes import get_player, get_player_profile_12m
    with _oyuncu({"goals": {"value": 3}}, BL, PAS) as oid:
        s = get_player(oid)["player"]["current_season"]
        st = get_player_profile_12m(oid)["stats"]
    assert "physical_source" not in s and "physical_metrics_distance_covered" not in s["stats"]
    assert "distance" not in st and "top_speed" not in st
