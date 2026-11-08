import psycopg2.extensions
import pytest

from features.match_profile import ESIK_DAKIKA, izgara, ortalama, ozetle, p90, yuzdelik


def test_yuzdelik_ve_ters():
    assert yuzdelik(5, [1, 2, 3, 4, 5]) == 90
    assert yuzdelik(1, [1, 2, 3, 4, 5], ters=True) == 90


def test_izgara_sinirlar():
    g = izgara([0, 105, 104.9, -3], [0, 68, 34, 70])
    assert len(g) == 294 and sum(g) == 4
    # (0,0) → 0; (105,68) → son hücre; (104.9,34) → satır 7 son sütun; (-3,70) → kenara kırpılır
    assert g[0] == 1 and g[13 * 21 + 20] == 1 and g[7 * 21 + 20] == 1 and g[13 * 21 + 0] == 1


def test_p90_ve_ortalama():
    assert p90(9, 180) == 4.5 and p90(3, 0) is None
    assert ortalama([10, 20], [30, 40]) == {"x": 15.0, "y": 35.0} and ortalama([], []) is None


def test_mevki_grubu():
    from features.match_profile import mevki_grubu

    assert [mevki_grubu(p) for p in ("Goalkeeper", "Defender", "Midfield", "Attack", None, "?")] == \
        ["GK", "DEF", "MID", "ATT", None, None]


# ---------------- veritabanı: tek işlem, sonda geri alınır ----------------

LIG = "PYT1"


class _Imlec(psycopg2.extensions.cursor):
    club_id = None


@pytest.fixture
def cur():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=_Imlec) as c:
            c.execute("INSERT INTO core.clubs (name) VALUES ('Pytest Profil Kulup') RETURNING id;")
            c.club_id = c.fetchone()[0]
            yield c
    finally:
        conn.rollback()
        conn.close()


def _oyuncu(cur, ad, mevki="Midfield"):
    cur.execute("INSERT INTO core.players (name, position) VALUES (%s, %s) RETURNING id;", (f"Pytest {ad}", mevki))
    return cur.fetchone()[0]


def _stat(cur, oyuncu, mac, dakika=90.0, sezon=2026, lig=LIG, tarih="2026-08-01", **alanlar):
    alanlar = {"source": "pytest", "match_id": mac, "player_ref": f"pytest:{oyuncu}", "player_id": oyuncu,
               "club_id": cur.club_id, "date": tarih, "season": sezon, "competition_ref": lig,
               "minutes": dakika, **alanlar}
    sutunlar = ", ".join(alanlar)
    cur.execute(f"INSERT INTO core.match_player_stats ({sutunlar}) VALUES ({', '.join(['%s'] * len(alanlar))});",
                list(alanlar.values()))


def _nokta(cur, oyuncu, mac, xs, ys, sezon=2026, lig=LIG, tarih="2026-08-01"):
    cur.execute(
        "INSERT INTO core.match_player_touches (source, match_id, player_ref, player_id, club_id, date, season, "
        "competition_ref, xs, ys) VALUES ('pytest', %s, %s, %s, %s, %s, %s, %s, %s, %s);",
        (mac, f"pytest:{oyuncu}", oyuncu, cur.club_id, tarih, sezon, lig, xs, ys))


def _profiller(cur):
    cur.execute("SELECT player_id, season, competition_ref, position_group, matches, minutes, stats, peer_count, "
                "heat_season, heat_last5, avg_last5, heat_matches_season, heat_matches_last5 "
                "FROM core.player_match_profile WHERE competition_ref = %s;", (LIG,))
    kolonlar = [d[0] for d in cur.description]
    return [dict(zip(kolonlar, r)) for r in cur.fetchall()]


@pytest.mark.db
def test_ozet_esik_ve_grup(cur):
    oyuncular = [_oyuncu(cur, f"OS{i}") for i in range(6)]

    for i, o in enumerate(oyuncular[:5]):
        for m in range(5):
            _stat(cur, o, 9000 + m, tackles=float(i + 1))          # 450 dk
    for m in range(2):
        _stat(cur, oyuncular[5], 9000 + m, dakika=150.0, tackles=3.0)   # 300 dk

    assert ozetle(cur, [LIG]) == 6
    satir = {p["player_id"]: p for p in _profiller(cur)}

    assert satir[oyuncular[5]]["minutes"] == 300
    assert satir[oyuncular[5]]["stats"]["tackles"]["percentile"] is None
    assert satir[oyuncular[5]]["stats"]["tackles"]["p90"] == 1.8
    assert satir[oyuncular[4]]["stats"]["tackles"]["percentile"] == 90
    assert satir[oyuncular[0]]["stats"]["tackles"]["percentile"] == 10
    assert all(p["peer_count"] == 5 for p in satir.values()) and ESIK_DAKIKA == 450


@pytest.mark.db
def test_grupta_bes_kisiden_az(cur):
    for i in range(4):
        o = _oyuncu(cur, f"AZ{i}")
        for m in range(5):
            _stat(cur, o, 9100 + m, tackles=float(i))

    ozetle(cur, [LIG])
    profiller = _profiller(cur)

    assert len(profiller) == 4
    assert all(p["stats"]["tackles"]["percentile"] is None and p["stats"]["tackles"]["p90"] is not None
               for p in profiller)


@pytest.mark.db
def test_null_istatistik_ozette_null(cur):
    hep_null, kismi = _oyuncu(cur, "N1"), _oyuncu(cur, "N2")

    for m in range(4):
        _stat(cur, hep_null, 9200 + m, tackles=1.0)
        _stat(cur, kismi, 9200 + m, tackles=1.0, xg=(0.5 if m < 2 else None))

    ozetle(cur, [LIG])
    satir = {p["player_id"]: p for p in _profiller(cur)}

    assert satir[hep_null]["stats"]["xg"]["p90"] is None
    assert satir[kismi]["stats"]["xg"]["p90"] == 0.5          # 1.0 xG / 180 dk × 90
    assert satir[kismi]["stats"]["tackles"]["p90"] == 1.0


@pytest.mark.db
def test_kesirli_isabet_ve_yuzde(cur):
    o = _oyuncu(cur, "K1")
    _stat(cur, o, 9250, passes_ok=30.0, passes_total=40.0)
    _stat(cur, o, 9251, passes_ok=20.0, passes_total=30.0, dribbles_ok=0.0, dribbles_total=0.0)

    ozetle(cur, [LIG])
    stats = _profiller(cur)[0]["stats"]

    assert stats["passes"]["p90"] == 25.0 and stats["passes"]["pct"] == 71
    assert stats["dribbles"]["pct"] is None
    assert stats["dribbles"]["p90"] == 0.0 and stats["crosses"]["p90"] is None


@pytest.mark.db
def test_kesirli_yuzde_toplami_bos_maci_saymaz(cur):
    o = _oyuncu(cur, "K2")
    _stat(cur, o, 9260, passes_ok=5.0, passes_total=None)
    _stat(cur, o, 9261, passes_ok=3.0, passes_total=4.0)

    ozetle(cur, [LIG])

    assert _profiller(cur)[0]["stats"]["passes"]["pct"] == 75


@pytest.mark.db
def test_dakikasiz_ve_eslesmeyen_atlanir(cur):
    o = _oyuncu(cur, "D1")
    _stat(cur, o, 9300, tackles=2.0)
    _stat(cur, o, 9301, dakika=0.0, tackles=50.0)
    _stat(cur, o, 9302, dakika=None, tackles=50.0)
    cur.execute("INSERT INTO core.match_player_stats (source, match_id, player_ref, player_id, season, "
                "competition_ref, minutes, tackles) VALUES ('pytest', 9303, 'pytest:yok', NULL, 2026, %s, 90, 9);",
                (LIG,))
    cur.execute("INSERT INTO core.match_player_touches (source, match_id, player_ref, player_id, season, "
                "competition_ref, xs, ys) VALUES ('pytest', 9303, 'pytest:yok', NULL, 2026, %s, '{1}', '{2}');",
                (LIG,))

    assert ozetle(cur, [LIG]) == 1
    p = _profiller(cur)[0]

    assert p["matches"] == 1 and p["minutes"] == 90 and p["stats"]["tackles"]["p90"] == 2.0


@pytest.mark.db
def test_son5_ve_izgara(cur):
    o = _oyuncu(cur, "H1")

    for m in range(7):
        # i. maçta tek nokta: x = 10 + 10·m, y = 34
        _nokta(cur, o, 9400 + m, [10.0 + 10 * m], [34.0], tarih=f"2026-08-{m + 1:02d}")
    _stat(cur, o, 9400, tarih="2026-08-01")

    ozetle(cur, [LIG])
    p = _profiller(cur)[0]

    assert p["heat_matches_season"] == 7 and p["heat_matches_last5"] == 5
    assert len(p["heat_season"]) == 294 and sum(p["heat_season"]) == 7 and sum(p["heat_last5"]) == 5
    assert p["avg_last5"] == {"x": 50.0, "y": 34.0}          # maçlar 2..6 → x = 30..70


@pytest.mark.db
def test_transferli_iki_satir(cur):
    o = _oyuncu(cur, "T1")
    _stat(cur, o, 9500, tackles=1.0, lig=LIG)
    _stat(cur, o, 9501, tackles=1.0, lig="PYT2")

    try:
        ozetle(cur, [LIG, "PYT2"])
        cur.execute("SELECT competition_ref FROM core.player_match_profile WHERE player_id = %s ORDER BY 1;", (o,))
        assert [r[0] for r in cur.fetchall()] == [LIG, "PYT2"]
    finally:
        cur.connection.rollback()


@pytest.mark.db
def test_tarihsiz_nokta_satiri_hata_vermez(cur):
    o = _oyuncu(cur, "TS1")
    _nokta(cur, o, 9600, [10.0], [10.0], tarih="2026-08-01")
    _nokta(cur, o, 9601, [20.0], [20.0], tarih=None)

    assert ozetle(cur, [LIG]) == 1
    p = _profiller(cur)[0]

    assert p["heat_matches_season"] == 2 and p["heat_matches_last5"] == 2 and sum(p["heat_season"]) == 2


# ---------------- koşu (fiziksel) ----------------

@pytest.mark.db
def test_mesafe_90dk_yalniz_dolu_maclardan(cur):
    o = _oyuncu(cur, "KM1")
    for m in range(3):                                        # 270 dk koşu verisi (en az KOSU_EN_AZ_DAKIKA)
        _stat(cur, o, 9500 + m, distance=10000.0, sprints=12.0, running_distance=2000.0, sprint_distance=150.0, top_speed=30.0)
    _stat(cur, o, 9509)                                       # verisiz maç (null)
    ozetle(cur, [LIG])
    (p,) = _profiller(cur)
    assert p["stats"]["distance"]["p90"] == 10000 and p["stats"]["sprints"]["p90"] == 12
    assert p["stats"]["running_distance"]["p90"] == 2000 and p["stats"]["sprint_distance"]["p90"] == 150


@pytest.mark.db
def test_en_yuksek_hiz_en_buyuk(cur):
    o = _oyuncu(cur, "HZ1")
    for m, hiz in enumerate((30.1, 34.2, None)):
        _stat(cur, o, 9600 + m, distance=9000.0, top_speed=hiz)
    ozetle(cur, [LIG])
    (p,) = _profiller(cur)
    assert p["stats"]["top_speed"]["value"] == pytest.approx(34.2) and p["stats"]["top_speed"]["p90"] is None


@pytest.mark.db
def test_hiz_yuzdeligi_ve_az_dakika(cur):
    oyuncular = [_oyuncu(cur, f"HY{i}") for i in range(5)]
    for i, o in enumerate(oyuncular):
        for m in range(5):
            _stat(cur, o, 9700 + m, distance=9000.0, top_speed=30.0 + i)       # 450 dk
    az = _oyuncu(cur, "HYAZ")
    _stat(cur, az, 9700, dakika=200.0, distance=20000.0, top_speed=40.0)     # 200 dk
    ozetle(cur, [LIG])
    satir = {p["player_id"]: p for p in _profiller(cur)}
    assert satir[oyuncular[4]]["stats"]["top_speed"]["percentile"] == 90
    assert satir[oyuncular[0]]["stats"]["top_speed"]["percentile"] == 10
    assert satir[az]["stats"]["top_speed"]["percentile"] is None and satir[az]["stats"]["distance"]["percentile"] is None


@pytest.mark.db
def test_fiziksel_maclar_yalniz_verili(cur):
    from players_v2_routes import fiziksel_maclar
    o = _oyuncu(cur, "FM1")
    cur.execute("INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, opponent_name, date, season, "
                "competition_ref, is_home) VALUES ('pytest', 9800, 'pytest:t1', 'pytest:t2', 'Rakip FC', '2026-08-02', 2026, %s, true);",
                (LIG,))
    _stat(cur, o, 9800, tarih="2026-08-02", team_ref="pytest:t1", distance=10400.0, sprints=11.0, top_speed=32.5)
    _stat(cur, o, 9801, tarih="2026-08-09", team_ref="pytest:t1")                         # verisiz
    (m,) = fiziksel_maclar(cur, o, 5, kaynak="pytest")
    assert m["opponent"] == "Rakip FC" and m["distance"] == 10400 and m["sprints"] == 11
    assert m["top_speed"] == pytest.approx(32.5) and m["minutes"] == 90 and m["date"] == "2026-08-02"
