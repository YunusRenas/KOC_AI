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


# ---------------- Bundesliga sezon toplamından takım koşusu (2026-11-09) ----------------
# Kural (kullanıcı onayı 2026-11-09): oyuncunun dakika başı koşusu (sezon toplamı ÷ FotMob lig dakikası) × o takımda
# oynadığı dakika; koşusu olmayan oyuncuların dakikası takımın kapsanan ortalamasıyla tamamlanır; kapsam < %80 → yok.

FID = 987660000


def _bl_kulup(cur, ad, lig="PYT1", fid=None):
    cur.execute("INSERT INTO core.clubs (name, competition_key, fotmob_id) VALUES (%s, %s, %s) RETURNING id;", (ad, lig, fid))
    return cur.fetchone()[0]


def _bl_oyuncu(cur, kulup, metre, sprint, mac_kaynak=4):
    import json
    cur.execute("INSERT INTO core.players (name, current_club_id) VALUES ('Pytest BL Takim', %s) RETURNING id;", (kulup,))
    oid = cur.fetchone()[0]
    stats = {"physical_metrics_distance_covered": {"value": metre}, "physical_metrics_number_of_sprints": {"value": sprint},
             "matches_played": mac_kaynak}
    cur.execute("INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) "
                "VALUES (%s, 'bundesliga', 'PYT1', '2026/2027', 360, %s);", (oid, json.dumps(stats)))
    return oid


def _bl_dakika(cur, oyuncu, fid, maclar, dakika=90):
    """Oyuncunun FotMob maç satırları (takım fm:<fid>, PYT1, 2026)."""
    for m in maclar:
        cur.execute("INSERT INTO core.match_player_stats (source, match_id, team_ref, player_ref, player_id, minutes, "
                    "competition_ref, season) VALUES ('fotmob', %s, %s, %s, %s, %s, 'PYT1', 2026);",
                    (m, f"fm:{fid}", f"fm:p{oyuncu}", oyuncu, dakika))


def _bl_maclar(cur, kulup, fid, n, baslangic):
    for i in range(n):
        cur.execute("INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, club_id, date, season, "
                    "competition_ref, is_home, goals_for, goals_against) "
                    "VALUES ('fotmob', %s, %s, 'fm:rakip', %s, '2026-09-01', 2026, 'PYT1', true, 1, 0);",
                    (baslangic + i, f"fm:{fid}", kulup))


@pytest.fixture
def bl_lig(cur, monkeypatch):
    import takim_kosu
    monkeypatch.setattr(takim_kosu, "SEZON_KOSU_LIGLERI", {"PYT1"})
    cur.execute("INSERT INTO core.competitions (key, name, country, tier, region) VALUES ('PYT1', 'Pytest Lig', 'Pytest', 1, 'pytest');")
    kulupler = []
    for i in range(3):                                     # kulüp başına 2 oyuncu, 4 maç × 90 dk
        k = _bl_kulup(cur, f"Pytest BL {i}", fid=FID + i)
        maclar = [987650000 + 10 * i + j for j in range(4)]
        for _ in range(2):
            o = _bl_oyuncu(cur, k, 220000.0 + 10000 * i, 200)
            _bl_dakika(cur, o, FID + i, maclar)
        _bl_maclar(cur, k, FID + i, 4, 987650000 + 10 * i)
        kulupler.append(k)
    return kulupler


@pytest.mark.db
def test_sezon_toplamindan_takim_kosusu(cur, bl_lig):
    from takim_kosu import takim_kosu
    a, b, c = bl_lig
    s = takim_kosu(cur, c, sezon_toplami=True)
    assert s["km_per_match"] == 120.0 and s["sprints_per_match"] == 100.0       # (2×240 km)/4, (2×200)/4
    assert s["rank"] == 1 and s["league_teams"] == 3 and s["last5"] == [] and s["basis"] == "season_totals"
    assert s["coverage"] == 1.0
    assert takim_kosu(cur, a, sezon_toplami=True)["rank"] == 3


@pytest.mark.db
def test_sezon_toplami_siralamasi(cur, bl_lig):
    from takim_kosu import sezon_toplami_siralamasi
    a, b, c = bl_lig
    assert [t["club_id"] for t in sezon_toplami_siralamasi(cur, "PYT1")] == [c, b, a]


@pytest.mark.db
def test_kosu_oynadigi_takima_sayilir(cur, bl_lig):
    # Veritabanında şu anki kulübü başka görünse de dakikalarını c'de oynadıysa koşusu c'ye yazılır
    from takim_kosu import takim_kosu
    a, b, c = bl_lig
    cur.execute("UPDATE core.players SET current_club_id = %s WHERE id IN (SELECT player_id FROM core.match_player_stats "
                "WHERE team_ref = %s);", (a, f"fm:{FID + 2}"))
    assert takim_kosu(cur, c, sezon_toplami=True)["km_per_match"] == 120.0
    assert takim_kosu(cur, a, sezon_toplami=True)["km_per_match"] == 110.0


@pytest.mark.db
def test_kosusu_olmayan_oyuncu_ortalamayla_tamamlanir(cur, bl_lig):
    # c'de 3. oyuncu 1 × 90 dk oynadı, koşu satırı yok: kapsam 720/810, toplam 480 km × 810/720 = 540 km / 4 maç
    from takim_kosu import takim_kosu
    a, b, c = bl_lig
    cur.execute("INSERT INTO core.players (name, current_club_id) VALUES ('Pytest BL Eksik', %s) RETURNING id;", (c,))
    _bl_dakika(cur, cur.fetchone()[0], FID + 2, [987650020])
    s = takim_kosu(cur, c, sezon_toplami=True)
    assert s["km_per_match"] == 135.0 and s["coverage"] == 0.89


@pytest.mark.db
def test_kapsam_dusukse_takim_yok(cur, bl_lig):
    # a'da koşusuz 1 oyuncu 4 × 360 dk (kapsam 720 / 2160 = %33) → a sıralamada yok
    from takim_kosu import sezon_toplami_siralamasi, takim_kosu
    a, b, c = bl_lig
    cur.execute("INSERT INTO core.players (name, current_club_id) VALUES ('Pytest BL Eksik', %s) RETURNING id;", (a,))
    _bl_dakika(cur, cur.fetchone()[0], FID, [987650000 + j for j in range(4)], dakika=360)
    assert takim_kosu(cur, a, sezon_toplami=True) is None
    assert [t["club_id"] for t in sezon_toplami_siralamasi(cur, "PYT1")] == [c, b]


@pytest.mark.db
def test_mac_verisi_eksik_oyuncu_kapsam_disi(cur, bl_lig):
    # Kaynak 6 maç diyor, bizde 4 maç var: dakika eksik → oranı yok, dakikası kapsanmayan sayılır (kapsam %50 → yok)
    from takim_kosu import sezon_toplami_siralamasi, takim_kosu
    a, b, c = bl_lig
    cur.execute("UPDATE core.player_season_stats SET stats = jsonb_set(stats, '{matches_played}', '6') WHERE player_id = "
                "(SELECT player_id FROM core.match_player_stats WHERE team_ref = %s LIMIT 1);", (f"fm:{FID + 2}",))
    assert takim_kosu(cur, c, sezon_toplami=True) is None
    assert [t["club_id"] for t in sezon_toplami_siralamasi(cur, "PYT1")] == [b, a]


@pytest.mark.db
def test_satiri_olmayan_kulup_none(cur, bl_lig):
    from takim_kosu import takim_kosu
    bos = _bl_kulup(cur, "Pytest BL Bos")
    assert takim_kosu(cur, bos, sezon_toplami=True) is None


@pytest.mark.db
def test_varsayilan_sezon_toplami_kullanmaz(cur, bl_lig):
    # 8.8 ölçüm dondurması: asistan takim_kosu(cur, id) çağırır → Bundesliga'da eskisi gibi None; rakip ucu True geçer
    from takim_kosu import takim_kosu
    a, b, c = bl_lig
    assert takim_kosu(cur, c) is None
