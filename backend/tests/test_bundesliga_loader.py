import json

import pytest

from ingest.bundesliga.loader import stats_satiri, yuzdelikleri_ekle, yukle


SAYFA = {"distance_km": 89.3, "sprints": 34, "intensive_runs": 318, "top_speed": 32.09, "matches": 9, "dfl_id": "DFL-OBJ-X"}


def test_stats_satiri_90_dk():
    s = stats_satiri(SAYFA, 810)
    assert s["physical_metrics_distance_covered"]["value"] == 89300
    assert s["physical_metrics_distance_covered"]["per90"] == pytest.approx(9922.2, abs=0.1)
    assert s["physical_metrics_number_of_sprints"]["per90"] == pytest.approx(3.78, abs=0.01)
    assert s["physical_metrics_intensive_runs"]["value"] == 318
    assert s["physical_metrics_topspeed"]["per90"] == 32.09 and s["physical_metrics_topspeed"]["value"] == 32.09
    assert s["matches_played"] == 9 and s["dfl_id"] == "DFL-OBJ-X"
    assert all(x["pct90"] is None for k, x in s.items() if k.startswith("physical_metrics"))


def test_az_dakikada_90_dk_yok():
    s = stats_satiri(SAYFA, 200)
    assert all(x["per90"] is None for k, x in s.items() if k.startswith("physical_metrics") and k != "physical_metrics_topspeed")
    assert stats_satiri(SAYFA, None)["physical_metrics_distance_covered"]["per90"] is None


def _satir(oid, km, dakika, mevki="Midfield", lig="GER1"):
    return {"player_id": oid, "league_ref": lig, "position": mevki, "minutes": dakika,
            "stats": stats_satiri({**SAYFA, "distance_km": km, "top_speed": 30 + km / 100}, dakika)}


def test_yuzdelik_grubu():
    satirlar = [_satir(i, 50 + 10 * i, 900) for i in range(5)] + [_satir(9, 200, 300)]
    yuzdelikleri_ekle(satirlar)
    assert satirlar[4]["stats"]["physical_metrics_distance_covered"]["pct90"] == 90
    assert satirlar[0]["stats"]["physical_metrics_distance_covered"]["pct90"] == 10
    assert satirlar[5]["stats"]["physical_metrics_distance_covered"]["pct90"] is None          # 300 dk
    assert satirlar[4]["stats"]["physical_metrics_topspeed"]["pct90"] == 90


def test_dort_kisilik_grupta_yuzdelik_yok():
    satirlar = [_satir(i, 50 + 10 * i, 900) for i in range(4)]
    yuzdelikleri_ekle(satirlar)
    assert all(s["stats"]["physical_metrics_distance_covered"]["pct90"] is None for s in satirlar)


@pytest.fixture
def cur():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as c:
            yield c
    finally:
        conn.rollback()
        conn.close()


@pytest.mark.db
def test_yukle_eskiyi_siler_fotmoba_dokunmaz(cur):
    cur.execute("INSERT INTO core.players (name) VALUES ('Pytest BL') RETURNING id;")
    oid = cur.fetchone()[0]
    cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                "VALUES (%s, 'fotmob', 'GER1', '2026/2027', 810, '{}');", (oid,))
    satir = {**_satir(oid, 89.3, 810), "season": "2026/2027"}
    assert yukle(cur, [satir]) == 1
    assert yukle(cur, [satir]) == 1                                   # ikinci çalıştırma: çift satır yok
    cur.execute("SELECT source, count(*) FROM core.player_season_stats WHERE player_id = %s GROUP BY 1 ORDER BY 1;", (oid,))
    assert cur.fetchall() == [("bundesliga", 1), ("fotmob", 1)]


@pytest.mark.db
def test_bos_sonuc_eski_veriyi_silmez(cur):
    cur.execute("INSERT INTO core.players (name) VALUES ('Pytest BL2') RETURNING id;")
    oid = cur.fetchone()[0]
    cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                "VALUES (%s, 'bundesliga', 'GER1', '2026/2027', 810, %s);", (oid, json.dumps({"x": 1})))
    assert yukle(cur, []) == 0
    cur.execute("SELECT count(*) FROM core.player_season_stats WHERE player_id = %s;", (oid,))
    assert cur.fetchone()[0] == 1


def test_dogrula_kapsam_esigi():
    from ingest.dogrula import bundesliga_degerlendir
    assert bundesliga_degerlendir({"GER1": {"aktif": 40, "eslesen": 30}})[0][0] == "warn"
    assert bundesliga_degerlendir({"GER1": {"aktif": 40, "eslesen": 38}})[0][0] == "info"


def test_parquet_nan_degerleri_atlanir():
    """Parquet'ten okunan boş değerler NaN gelir: JSON'a NaN yazılmaz, anahtar hiç eklenmez."""
    nan = float("nan")
    s = stats_satiri({**SAYFA, "intensive_runs": nan, "top_speed": nan, "matches": 9.0}, 810)
    assert "physical_metrics_intensive_runs" not in s and "physical_metrics_topspeed" not in s
    assert s["matches_played"] == 9
    json.dumps(s, allow_nan=False)                      # NaN kalmamalı


@pytest.mark.db
def test_kapsam_paydasi_bu_sezon_oynayanlar(cur):
    """Hiç oynamamış oyuncu (sayfası yok / 0 maç) eşleşme oranını düşürmesin."""
    from ingest.dogrula import bundesliga_kapsami
    once = bundesliga_kapsami(cur).get("GER1", {"aktif": 0, "eslesen": 0})
    cur.execute("SELECT id FROM core.clubs WHERE competition_key = 'GER1' LIMIT 1;")
    kulup = cur.fetchone()[0]
    cur.execute("INSERT INTO core.players (name, is_active, current_club_id) VALUES ('Pytest Oynamayan', true, %s);", (kulup,))
    sonra = bundesliga_kapsami(cur)["GER1"]
    assert sonra == once


def test_bizdeki_mac_sayisi_azsa_90_dk_yok():
    """FotMob maç verimiz geride kaldıysa (7 maç), 9 maçlık mesafe 7 maçın dakikasına bölünüp şişmesin."""
    s = stats_satiri(SAYFA, 535, maclar=7)
    assert s["physical_metrics_distance_covered"]["per90"] is None and s["physical_metrics_distance_covered"]["value"] == 89300
    assert stats_satiri(SAYFA, 810, maclar=9)["physical_metrics_distance_covered"]["per90"] == pytest.approx(9922.2, abs=0.1)


def test_sezonu_olmayan_satir_atlanir():
    # Final inceleme (2026-11-09): sezon yoksa sabit "2026/2027" yazılıyordu (gelecek sezon yanlış etiket)
    from ingest.bundesliga.loader import sezonlu
    ham = [{"player_id": 1, "season": "2026/2027"}, {"player_id": 2, "season": None}, {"player_id": 3}]
    assert [s["player_id"] for s in sezonlu(ham)] == [1]
