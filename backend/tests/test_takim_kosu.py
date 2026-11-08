import psycopg2.extensions
import pytest

from takim_kosu import mac_toplamlari


def _s(mac, takim, mesafe, sprint=None, sprint_m=None, tarih="2026-08-01", sezon=2026, lig="PYT1"):
    return (mac, tarih, sezon, lig, takim, mesafe, sprint, sprint_m)


def test_verisiz_mac_ve_oynamayan_yedek_toplami_bozmaz():
    satirlar = [_s(1, "fm:1", 10000.0, 10, 100.0), _s(1, "fm:1", 11000.0, 12, 200.0), _s(1, "fm:1", None),
                _s(2, "fm:1", None), _s(2, "fm:1", None)]
    (m,) = mac_toplamlari(satirlar)
    assert (m["match_id"], m["team_ref"], m["distance"], m["sprints"], m["sprint_distance"]) == (1, "fm:1", 21000.0, 22, 300.0)


# ---------------- veritabanı: tek işlem, sonda geri alınır ----------------

class _Imlec(psycopg2.extensions.cursor):
    pass


@pytest.fixture
def cur():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=_Imlec) as c:
            yield c
    finally:
        conn.rollback()
        conn.close()


def _kulup(cur, ad, fm):
    cur.execute("INSERT INTO core.clubs (name, fotmob_id) VALUES (%s, %s) RETURNING id;", (ad, fm))
    return cur.fetchone()[0]


def _mac(cur, mac, ev, dep, km_ev, km_dep, tarih="2026-08-01", sezon=2026, lig="PYT1"):
    """İki takımın maçı: her takıma 11 oyuncu, toplam km eşit bölünür; km None → verisiz maç."""

    for takim, rakip, km, evde in ((ev, dep, km_ev, True), (dep, ev, km_dep, False)):
        cur.execute("INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, team_name, opponent_name, "
                    "date, season, competition_ref, is_home) VALUES ('fotmob', %s, %s, %s, %s, %s, %s, %s, %s, %s);",
                    (mac, f"fm:{takim}", f"fm:{rakip}", f"T{takim}", f"T{rakip}", tarih, sezon, lig, evde))
        for i in range(11):
            cur.execute("INSERT INTO core.match_player_stats (source, match_id, team_ref, player_ref, date, season, "
                        "competition_ref, minutes, distance, sprints) VALUES ('fotmob', %s, %s, %s, %s, %s, %s, 90, %s, %s);",
                        (mac, f"fm:{takim}", f"fm:{takim}{i}", tarih, sezon, lig,
                         None if km is None else km * 1000 / 11, None if km is None else 2.0))


FM = (987640001, 987640002, 987640003)


def _lig(cur, n_mac=6, sezon=2026, baslangic=987641000):
    """3 takım: A 115 km, B 110, C 105 (her maçta); bir de verisiz maç."""
    a, b, c = (_kulup(cur, f"Pytest Kosu {i}", fm) for i, fm in enumerate(FM))
    km = {FM[0]: 115.0, FM[1]: 110.0, FM[2]: 105.0}
    eslesme = [(FM[0], FM[1]), (FM[1], FM[2]), (FM[2], FM[0])]
    for i in range(n_mac):
        ev, dep = eslesme[i % 3]
        _mac(cur, baslangic + i, ev, dep, km[ev], km[dep], tarih=f"{sezon}-09-{i + 1:02d}", sezon=sezon)
    _mac(cur, baslangic + 99, FM[0], FM[1], None, None, tarih=f"{sezon}-10-20", sezon=sezon)
    return a, b, c


@pytest.mark.db
def test_ortalama_sira_ve_verisiz_mac(cur):
    from takim_kosu import takim_kosu
    a, b, c = _lig(cur)
    s = takim_kosu(cur, a)
    assert s["km_per_match"] == 115.0 and s["matches"] == 4         # A 6 maçın 4'ünde; verisiz maç sayılmaz
    assert s["rank"] == 1 and s["league_teams"] == 3 and s["competition_ref"] == "PYT1"
    assert takim_kosu(cur, c)["rank"] == 3
    assert s["sprints_per_match"] == 22.0


@pytest.mark.db
def test_son5_rakip_km(cur):
    from takim_kosu import takim_kosu
    a, _, _ = _lig(cur)
    son = takim_kosu(cur, a)["last5"]
    assert len(son) == 4 and son[0]["date"] > son[-1]["date"]
    assert all(m["km"] == 115.0 and m["opponent_km"] in (110.0, 105.0) for m in son)
    assert son[0]["opponent"] in ("T987640002", "T987640003")


@pytest.mark.db
def test_lig_siralamasi(cur):
    from takim_kosu import lig_siralamasi
    a, b, c = _lig(cur)
    liste = lig_siralamasi(cur, "PYT1", 2026)
    assert [t["club_id"] for t in liste] == [a, b, c]
    assert [t["km_per_match"] for t in liste] == [115.0, 110.0, 105.0]


@pytest.mark.db
def test_sezon_basi_gecen_sezona_duser(cur):
    from takim_kosu import takim_kosu
    a, _, _ = _lig(cur, n_mac=30, sezon=2025, baslangic=987642000)
    _mac(cur, 987643000, FM[0], FM[1], 120.0, 100.0, tarih="2026-08-10", sezon=2026)
    s = takim_kosu(cur, a)
    assert s["season"] == 2025 and s["season_label"] == "2025/26"


@pytest.mark.db
def test_verisi_olmayan_takim_none(cur):
    from takim_kosu import takim_kosu
    k = _kulup(cur, "Pytest Kosu Yok", 987640009)
    _mac(cur, 987644000, 987640009, 987640008, None, None)
    assert takim_kosu(cur, k) is None


@pytest.mark.db
def test_opponent_physical_rota(client):
    assert client.get("/api/v2/opponent/2147483000/physical").status_code == 404


@pytest.mark.db
def test_opponent_physical_verisiz_kulup(client):
    from db import get_connection
    conn = get_connection()
    try:
        with conn.cursor() as c:
            c.execute("SELECT id FROM core.clubs WHERE fotmob_id IS NULL LIMIT 1;")
            kid = c.fetchone()[0]
    finally:
        conn.close()
    yanit = client.get(f"/api/v2/opponent/{kid}/physical", params={"mine": kid})
    assert yanit.status_code == 200 and yanit.json() == {"ok": True, "team": None, "mine": None}


def test_yuvarlanan_esitlikte_gercek_deger_siralar():
    from takim_kosu import _ortalamalar
    maclar = [{"team_ref": "fm:1", "distance": 119360.0, "sprints": 0.0, "sprint_distance": 0.0},
              {"team_ref": "fm:2", "distance": 119440.0, "sprints": 0.0, "sprint_distance": 0.0}]
    assert [t["team_ref"] for t in _ortalamalar(maclar)] == ["fm:2", "fm:1"]


@pytest.mark.db
def test_lig_bos_satirda_cokmez(cur):
    from takim_kosu import takim_kosu
    k = _kulup(cur, "Pytest Kosu Ligsiz", 987640020)
    cur.execute("INSERT INTO core.match_player_stats (source, match_id, team_ref, player_ref, minutes, distance) "
                "VALUES ('fotmob', 987645000, 'fm:987640020', 'fm:x1', 90, 10000);")       # lig ve tarih boş
    assert takim_kosu(cur, k) is None
