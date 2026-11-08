import contextlib
import json

import pytest

from db import get_connection


@contextlib.contextmanager
def _gecici_oyuncu(satir=None, maclar=()):
    """Geçici lig + kulüp + oyuncu (+ 12 ay satırı, maç satırları) ekler (commit), çıkışta siler."""

    conn = get_connection()
    kulup_id = oyuncu_id = None
    ligler = ("PYT1", "PYT2")

    try:
        with conn.cursor() as cur:
            for anahtar in ligler:
                cur.execute(
                    "INSERT INTO core.competitions (key, name, country, tier, region) "
                    "VALUES (%s, 'Pytest Lig', 'Pytest', 1, 'pytest');",
                    (anahtar,),
                )
            cur.execute("INSERT INTO core.clubs (name, competition_key) VALUES ('Pytest Kulüp', 'PYT1') RETURNING id;")
            kulup_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO core.players (name, position, current_club_id) "
                "VALUES ('Pytest Oyuncu', 'Midfield', %s) RETURNING id;",
                (kulup_id,),
            )
            oyuncu_id = cur.fetchone()[0]

            if satir is not None:
                cur.execute(
                    "INSERT INTO core.player_profile_12m (player_id, window_start, window_end, competition_ref, "
                    "club_id, position_group, matches, minutes, leagues, stats, peer_count, heat, heat_matches, zones) "
                    "VALUES (%s, '2025-11-01', '2026-10-31', 'PYT1', %s, 'MID', 20, 630, %s, %s, 40, %s, %s, %s);",
                    (
                        oyuncu_id, kulup_id,
                        json.dumps([
                            {"competition_ref": "PYT1", "minutes": 450, "matches": 14},
                            {"competition_ref": "PYT2", "minutes": 180, "matches": 6},
                        ]),
                        json.dumps(satir["stats"]),
                        satir.get("heat"), satir.get("heat_mac", 0),
                        json.dumps(satir["zones"]) if satir.get("zones") else None,
                    ),
                )

            for i, tarih in enumerate(maclar):
                cur.execute(
                    "INSERT INTO core.match_player_stats (source, match_id, player_ref, player_id, date, "
                    "competition_ref, minutes) VALUES ('fotmob', %s, %s, %s, %s, 'PYT1', 90);",
                    (987600100 + i, f"pytest:{oyuncu_id}:{i}", oyuncu_id, tarih),
                )

        conn.commit()
        yield oyuncu_id
    finally:
        conn.rollback()

        with conn.cursor() as cur:
            if oyuncu_id:
                cur.execute("DELETE FROM core.match_player_stats WHERE source = 'fotmob' AND player_id = %s;", (oyuncu_id,))
                cur.execute("DELETE FROM core.player_profile_12m WHERE player_id = %s;", (oyuncu_id,))
                cur.execute("DELETE FROM core.players WHERE id = %s;", (oyuncu_id,))
            if kulup_id:
                cur.execute("DELETE FROM core.clubs WHERE id = %s;", (kulup_id,))

            cur.execute("DELETE FROM core.competitions WHERE key = ANY(%s);", (list(ligler),))

        conn.commit()
        conn.close()


def _istek(client, oyuncu_id):
    yanit = client.get(f"/api/v2/players/{oyuncu_id}/profile-12m")
    assert yanit.status_code == 200
    return yanit.json()


STATS = {
    "passes": {"p90": 48.3, "pct": 86, "percentile": 88},
    "xg": {"p90": None, "pct": None, "percentile": None},
}
ZONES = {"lanes": {"left": 30, "center": 40, "right": 30}, "thirds": {"own": 20, "middle": 50, "final": 30}}


@pytest.mark.db
def test_dolu_profil_bicimi(client):
    satir = {"stats": STATS, "heat": [1] * 294, "heat_mac": 18, "zones": ZONES}

    with _gecici_oyuncu(satir, maclar=("2026-08-01", "2026-09-01")) as oid:
        veri = _istek(client, oid)

    assert veri["ok"] is True
    assert veri["player"] == {"id": oid, "name": "Pytest Oyuncu"}
    assert veri["coverage"] == {"stats": True, "heatmap": True}
    assert veri["window"] == {"start": "2025-11-01", "end": "2026-10-31"}
    assert veri["competition"] == "PYT1" and veri["competition_name"]
    assert veri["club"]["name"] == "Pytest Kulüp"
    assert (veri["position_group"], veri["matches"], veri["minutes"], veri["peer_count"], veri["min_minutes"]) == (
        "MID", 20, 630, 40, 450)
    assert veri["leagues"][0]["competition_ref"] == "PYT1" and veri["leagues"][0]["competition_name"]
    assert [g["competition_ref"] for g in veri["leagues"]] == ["PYT1", "PYT2"]
    assert veri["stats"] == {"passes": {"p90": 48.3, "pct": 86, "percentile": 88}}
    assert veri["heat"]["cols"] == 21 and veri["heat"]["rows"] == 14
    assert len(veri["heat"]["grid"]) == 294 and veri["heat"]["matches"] == 18
    assert sum(veri["zones"]["lanes"].values()) == 100
    assert [m["date"] for m in veri["recent"]] == ["2026-09-01", "2026-08-01"]
    assert all(m["competition_name"] for m in veri["recent"])


@pytest.mark.db
def test_isi_haritasi_yok(client):
    with _gecici_oyuncu({"stats": STATS}) as oid:
        veri = _istek(client, oid)

    assert veri["coverage"]["heatmap"] is False
    assert veri["heat"] is None and veri["zones"] is None


@pytest.mark.db
def test_satir_yoksa_bos_kapsam(client):
    with _gecici_oyuncu() as oid:
        veri = _istek(client, oid)

    assert veri["ok"] is True
    assert veri["coverage"] == {"stats": False, "heatmap": False}
    assert veri["leagues"] == [] and veri["recent"] == []
    assert veri["window"] is None and veri["min_minutes"] == 450


@pytest.mark.db
def test_olmayan_oyuncu_404(client):
    assert client.get("/api/v2/players/2147483000/profile-12m").status_code == 404


@pytest.mark.db
def test_en_yuksek_hiz_value_ile_gelir(client):
    stats = {**STATS, "top_speed": {"p90": None, "value": 33.4, "pct": None, "percentile": 55}}
    with _gecici_oyuncu({"stats": stats}) as oid:
        veri = _istek(client, oid)
    assert veri["stats"]["top_speed"]["value"] == 33.4
