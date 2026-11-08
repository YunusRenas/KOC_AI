import contextlib
import json

import pytest

from db import get_connection
from players_v2_routes import sezon_etiketi


MEVKI = {"Goalkeeper": "GK", "Midfield": "MID"}


def _istatistik(anahtar, p90, pct=None, percentile=None):
    return {anahtar: {"p90": p90, "pct": pct, "percentile": percentile}}


@contextlib.contextmanager
def _gecici_oyuncu(position, profiller, kulup_lig="PYT1", ligin_son_sezonu=2026, sezon_stats=None):
    """Geçici kulüp + oyuncu + özet satırları ekler (commit), çıkışta siler."""

    conn = get_connection()
    kulup_id = oyuncu_id = None

    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO core.competitions (key, name, country, tier, region) "
                "VALUES (%s, 'Pytest Lig', 'Pytest', 1, 'pytest');",
                (kulup_lig,),
            )
            cur.execute(
                "INSERT INTO core.clubs (name, competition_key) VALUES ('Pytest Kulüp', %s) RETURNING id;",
                (kulup_lig,),
            )
            kulup_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, date, season, "
                "competition_ref, is_home) VALUES ('fotmob', 987600001, 'fm:987600001', 'fm:987600002', "
                "'2026-08-01', %s, %s, true);",
                (ligin_son_sezonu, kulup_lig),
            )
            cur.execute(
                "INSERT INTO core.players (name, position, current_club_id) "
                "VALUES ('Pytest Oyuncu', %s, %s) RETURNING id;",
                (position, kulup_id),
            )
            oyuncu_id = cur.fetchone()[0]

            for p in profiller:
                cur.execute(
                    "INSERT INTO core.player_match_profile (player_id, season, competition_ref, club_id, "
                    "position_group, matches, minutes, stats, peer_count, heat_season, avg_season, "
                    "heat_matches_season, heat_matches_last5) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 30, %s, %s, %s, 0);",
                    (
                        oyuncu_id, p["sezon"], p["lig"], kulup_id, MEVKI[position], p.get("mac", 10), p["dakika"],
                        json.dumps(p["stats"]), p.get("isi"),
                        json.dumps(p["ort"]) if p.get("ort") else None, p.get("isi_mac", 0),
                    ),
                )

            if sezon_stats is not None:
                cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                            "VALUES (%s, 'fotmob', %s, '2026/2027', 900, %s);", (oyuncu_id, kulup_lig, json.dumps(sezon_stats)))

        conn.commit()
        yield oyuncu_id
    finally:
        conn.rollback()

        with conn.cursor() as cur:
            if oyuncu_id:
                cur.execute("DELETE FROM core.player_match_profile WHERE player_id = %s;", (oyuncu_id,))
                cur.execute("DELETE FROM core.player_season_stats WHERE player_id = %s;", (oyuncu_id,))
                cur.execute("DELETE FROM core.players WHERE id = %s;", (oyuncu_id,))
            if kulup_id:
                cur.execute("DELETE FROM core.clubs WHERE id = %s;", (kulup_id,))

            cur.execute("DELETE FROM core.team_matches WHERE source = 'fotmob' AND competition_ref = %s;", (kulup_lig,))
            cur.execute("DELETE FROM core.competitions WHERE key = %s;", (kulup_lig,))

        conn.commit()
        conn.close()


def _istek(client, oyuncu_id):
    yanit = client.get(f"/api/v2/players/{oyuncu_id}/match-profile")
    assert yanit.status_code == 200
    return yanit.json()


@pytest.mark.db
def test_orta_saha_bicim_ve_grup_sirasi(client):
    stats = {
        **_istatistik("passes", 48.3, 86, 88),
        **_istatistik("tackles", 2.1, None, 40),
        **_istatistik("xg", None),
        **_istatistik("saves", None),
    }
    profil = {
        "sezon": 2026, "lig": "PYT1", "dakika": 900, "stats": stats,
        "isi": [1] * 294, "ort": {"x": 61.2, "y": 30.4}, "isi_mac": 9,
    }

    with _gecici_oyuncu("Midfield", [profil]) as oid:
        veri = _istek(client, oid)

    assert veri["ok"] is True
    assert veri["coverage"] == {"stats": True, "heatmap": True}
    assert (veri["season"], veri["competition"], veri["position_group"]) == (2026, "PYT1", "MID")
    assert veri["season_label"] == "2026/27"
    assert (veri["matches"], veri["minutes"], veri["peer_count"], veri["min_minutes"]) == (10, 900, 30, 450)
    assert veri["current"] is True and veri["competition_name"]
    assert [g["key"] for g in veri["groups"]] == ["passing", "defense"]
    assert veri["groups"][0]["stats"] == [{"key": "passes", "p90": 48.3, "pct": 86, "percentile": 88}]
    assert veri["heatmap"]["season"]["cols"] == 21 and veri["heatmap"]["season"]["rows"] == 14
    assert len(veri["heatmap"]["season"]["grid"]) == 294
    assert veri["heatmap"]["season"]["avg"] == {"x": 61.2, "y": 30.4}
    assert veri["heatmap"]["season"]["matches"] == 9


@pytest.mark.db
def test_eski_sezon_satiri_guncel_degil(client):
    profil = {"sezon": 2025, "lig": "PYT1", "dakika": 900, "stats": _istatistik("passes", 10.0)}

    with _gecici_oyuncu("Midfield", [profil]) as oid:
        veri = _istek(client, oid)

    assert veri["season"] == 2025 and veri["current"] is False


@pytest.mark.db
def test_kaleci_grup_sirasi(client):
    stats = {**_istatistik("saves", 3.0, None, 70), **_istatistik("passes", 30.0, 70, 50)}

    with _gecici_oyuncu("Goalkeeper", [{"sezon": 2026, "lig": "PYT1", "dakika": 900, "stats": stats}]) as oid:
        veri = _istek(client, oid)

    assert [g["key"] for g in veri["groups"]] == ["goalkeeping", "passing"]


@pytest.mark.db
def test_transferli_oyuncuda_kulubun_liginin_satiri_secilir(client):
    eski = {"sezon": 2026, "lig": "PYT2", "dakika": 1500, "stats": _istatistik("passes", 10.0)}
    yeni = {"sezon": 2026, "lig": "PYT1", "dakika": 300, "stats": _istatistik("passes", 20.0)}

    with _gecici_oyuncu("Midfield", [eski, yeni]) as oid:
        veri = _istek(client, oid)

    assert veri["competition"] == "PYT1"
    assert veri["groups"][0]["stats"][0]["p90"] == 20.0


@pytest.mark.db
def test_kulup_ligi_yoksa_en_yeni_sezonda_en_cok_dakikali_satir(client):
    a = {"sezon": 2026, "lig": "PYT2", "dakika": 400, "stats": _istatistik("passes", 11.0)}
    b = {"sezon": 2026, "lig": "PYT3", "dakika": 800, "stats": _istatistik("passes", 22.0)}
    c = {"sezon": 2025, "lig": "PYT2", "dakika": 3000, "stats": _istatistik("passes", 33.0)}

    with _gecici_oyuncu("Midfield", [a, b, c]) as oid:
        veri = _istek(client, oid)

    assert (veri["season"], veri["competition"]) == (2026, "PYT3")


@pytest.mark.db
def test_dokunus_olmayan_ve_dakikasiz_satir_kapsami(client):
    profil = {"sezon": 2026, "lig": "PYT1", "dakika": 0, "mac": 0, "stats": _istatistik("passes", None)}

    with _gecici_oyuncu("Midfield", [profil]) as oid:
        veri = _istek(client, oid)

    assert veri["coverage"] == {"stats": False, "heatmap": False}
    assert veri["heatmap"] is None
    assert veri["groups"] == []


@pytest.mark.db
def test_ozet_yoksa_kapsam_iki_false(client):
    with _gecici_oyuncu("Midfield", []) as oid:
        veri = _istek(client, oid)

    assert veri["ok"] is True
    assert veri["coverage"] == {"stats": False, "heatmap": False}
    assert veri["season"] is None and veri["season_label"] is None and veri["groups"] is None and veri["heatmap"] is None


@pytest.mark.db
def test_olmayan_oyuncu_404(client):
    assert client.get("/api/v2/players/2147483000/match-profile").status_code == 404


@pytest.mark.parametrize("lig, sezon, beklenen", [
    ("TUR1", 2026, "2026/27"),
    ("BRA1", 2025, "2026"),
    ("ENG1", 2009, "2009/10"),
    ("XXX9", 2026, "2026/27"),
    ("TUR1", None, None),
])
def test_sezon_etiketi(lig, sezon, beklenen):
    assert sezon_etiketi(sezon, lig) == beklenen


FIZ = {"distance": {"p90": 10432.0, "pct": None, "percentile": 70},
       "top_speed": {"p90": None, "value": 33.4, "pct": None, "percentile": 55}}


@pytest.mark.db
def test_fiziksel_grup_sezonda_yoksa_gorunur(client):
    profil = {"sezon": 2026, "lig": "PYT1", "dakika": 900, "stats": {**_istatistik("passes", 48.3, 86, 88), **FIZ}}
    with _gecici_oyuncu("Midfield", [profil]) as oid:
        veri = _istek(client, oid)
    fiz = veri["groups"][-1]
    assert fiz["key"] == "physical"
    assert [s["key"] for s in fiz["stats"]] == ["distance", "top_speed"]
    assert fiz["stats"][1]["value"] == 33.4 and fiz["stats"][1]["p90"] is None


@pytest.mark.db
def test_fiziksel_grup_sezonda_varsa_gizli(client):
    profil = {"sezon": 2026, "lig": "PYT1", "dakika": 900, "stats": {**_istatistik("passes", 48.3, 86, 88), **FIZ}}
    sezon = {"physical_metrics_distance_covered": {"value": 50915.0, "per90": 11659.9, "pct90": 70.2}}
    with _gecici_oyuncu("Midfield", [profil], sezon_stats=sezon) as oid:
        veri = _istek(client, oid)
    assert "physical" not in [g["key"] for g in veri["groups"]]


@pytest.mark.db
def test_fiziksel_gizleme_profilin_gosterdigi_sezon_satirina_bakar(client):
    """Profil en yeni FotMob satırını gösterir; koşu başka (eski) bir satırdaysa maç profilindeki fiziksel grup gizlenmez."""
    profil = {"sezon": 2026, "lig": "PYT1", "dakika": 900, "stats": {**_istatistik("passes", 48.3, 86, 88), **FIZ}}
    with _gecici_oyuncu("Midfield", [profil], sezon_stats={"goals": {"value": 1}}) as oid:
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats, updated_at) "
                            "VALUES (%s, 'fotmob', 'PYT9', '2026/2027', 90, %s, now() - interval '30 days');",
                            (oid, json.dumps({"physical_metrics_distance_covered": {"value": 9000.0}})))
            conn.commit()
        finally:
            conn.close()
        veri = _istek(client, oid)
    assert "physical" in [g["key"] for g in veri["groups"]]
