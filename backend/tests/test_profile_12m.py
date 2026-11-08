from datetime import date

import psycopg2.extensions
import pytest

from features.profile_12m import ana_lig, ozetle, pencere

BITIS = date(2026, 11, 1)
L1, L2 = "PYT1", "PYT2"


def test_ana_lig_en_cok_dakika_esitlikte_son_mac():
    assert ana_lig([{"competition_ref": "A", "minutes": 900, "matches": 10, "son_tarih": date(2026, 1, 1)},
                    {"competition_ref": "B", "minutes": 400, "matches": 5, "son_tarih": date(2026, 10, 1)}]) == "A"
    assert ana_lig([{"competition_ref": "A", "minutes": 450, "matches": 5, "son_tarih": date(2026, 1, 1)},
                    {"competition_ref": "B", "minutes": 450, "matches": 5, "son_tarih": date(2026, 10, 1)}]) == "B"


# ---------------- veritabanı: tek işlem, sonda geri alınır ----------------

class _Imlec(psycopg2.extensions.cursor):
    club_id = None


@pytest.fixture
def cur():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=_Imlec) as c:
            c.execute("INSERT INTO core.clubs (name) VALUES ('Pytest 12 Ay Kulup') RETURNING id;")
            c.club_id = c.fetchone()[0]
            yield c
    finally:
        conn.rollback()
        conn.close()


def _oyuncu(cur, ad, mevki="Midfield"):
    cur.execute("INSERT INTO core.players (name, position) VALUES (%s, %s) RETURNING id;", (f"Pytest {ad}", mevki))
    return cur.fetchone()[0]


def _kulup(cur, ad):
    cur.execute("INSERT INTO core.clubs (name) VALUES (%s) RETURNING id;", (ad,))
    return cur.fetchone()[0]


def _stat(cur, oyuncu, mac, dakika=90.0, lig=L1, tarih="2026-08-01", club_id=None, **alanlar):
    alanlar = {"source": "pytest", "match_id": mac, "player_ref": f"pytest:{oyuncu}", "player_id": oyuncu,
               "club_id": club_id or cur.club_id, "date": tarih, "season": 2026, "competition_ref": lig,
               "minutes": dakika, **alanlar}
    sutunlar = ", ".join(alanlar)
    cur.execute(f"INSERT INTO core.match_player_stats ({sutunlar}) VALUES ({', '.join(['%s'] * len(alanlar))});",
                list(alanlar.values()))


def _nokta(cur, oyuncu, mac, xs, ys, lig=L1, tarih="2026-08-01"):
    cur.execute(
        "INSERT INTO core.match_player_touches (source, match_id, player_ref, player_id, club_id, date, season, "
        "competition_ref, xs, ys) VALUES ('pytest', %s, %s, %s, %s, %s, 2026, %s, %s, %s);",
        (mac, f"pytest:{oyuncu}", oyuncu, cur.club_id, tarih, lig, xs, ys))


def _satirlar(cur, oyuncular):
    cur.execute("SELECT player_id, window_start, window_end, competition_ref, club_id, position_group, matches, "
                "minutes, leagues, stats, peer_count, heat, heat_matches, zones "
                "FROM core.player_profile_12m WHERE player_id = ANY(%s);", (oyuncular,))
    kolonlar = [d[0] for d in cur.description]
    return {r[0]: dict(zip(kolonlar, r)) for r in cur.fetchall()}


def _akranlar(cur, n=5, dakika_mac=5, lig=L1, baslangic_mac=70000):
    """n akran, her biri dakika_mac × 90 dk; tackles 1..n."""

    sonuc = [_oyuncu(cur, f"AK{lig}{i}") for i in range(n)]

    for i, o in enumerate(sonuc):
        for m in range(dakika_mac):
            _stat(cur, o, baslangic_mac + m, lig=lig, tackles=float(i + 1))

    return sonuc


@pytest.mark.db
def test_pencere_sinirlari(cur):
    o = _oyuncu(cur, "PS")
    _stat(cur, o, 71000, tarih="2025-11-01")
    _stat(cur, o, 71001, tarih="2025-10-31")

    assert ozetle(cur, oyuncular=[o], bitis=BITIS) == 1
    s = _satirlar(cur, [o])[o]

    assert s["matches"] == 1 and s["minutes"] == 90
    assert s["window_start"] == date(2025, 11, 1) and s["window_end"] == BITIS


@pytest.mark.db
def test_pencere_sonu_en_son_mac(cur):
    o = _oyuncu(cur, "PE")
    _stat(cur, o, 71100, tarih="2026-03-10")
    _stat(cur, o, 71101, tarih="2026-09-20")

    assert pencere(cur, oyuncular=[o]) == (date(2025, 9, 20), date(2026, 9, 20))
    ozetle(cur, oyuncular=[o])
    s = _satirlar(cur, [o])[o]

    assert s["window_end"] == date(2026, 9, 20) and s["matches"] == 2


@pytest.mark.db
def test_pencere_sonu_dakikasiz_satiri_saymaz(cur):
    o = _oyuncu(cur, "PD")
    _stat(cur, o, 71200, tarih="2026-03-10")
    _stat(cur, o, 71201, dakika=0.0, tarih="2026-10-01")
    _stat(cur, o, 71202, dakika=None, tarih="2026-10-15")

    assert pencere(cur, oyuncular=[o]) == (date(2025, 3, 10), date(2026, 3, 10))


@pytest.mark.db
def test_lig_degistiren_oyuncu(cur):
    akranlar = _akranlar(cur, 5)
    x = _oyuncu(cur, "LD")
    son_kulup = _kulup(cur, "Pytest Son Kulup")

    for m in range(5):
        _stat(cur, x, 72000 + m, lig=L1, tarih=f"2026-05-{m + 1:02d}", tackles=4.0 / 5,
              club_id=son_kulup if m == 4 else None)
    for m in range(2):
        _stat(cur, x, 72100 + m, lig=L2, tarih=f"2026-02-{m + 1:02d}", tackles=0.0)

    ozetle(cur, oyuncular=akranlar + [x], bitis=BITIS)
    s = _satirlar(cur, akranlar + [x])[x]

    assert s["competition_ref"] == L1 and s["minutes"] == 630 and s["matches"] == 7
    assert s["leagues"] == [{"competition_ref": L1, "minutes": 450, "matches": 5},
                            {"competition_ref": L2, "minutes": 180, "matches": 2}]
    assert s["stats"]["tackles"]["p90"] == round(4 / 630 * 90, 2)
    assert s["peer_count"] == 6 and s["club_id"] == son_kulup
    # yüzdelik yalnız PYT1 akranlarına göre: 0,57 p90 → en düşük
    assert s["stats"]["tackles"]["percentile"] == 8


@pytest.mark.db
def test_esit_dakikada_son_macin_ligi(cur):
    o = _oyuncu(cur, "ED")
    for m in range(2):
        _stat(cur, o, 73000 + m, lig=L1, tarih="2026-03-01")
        _stat(cur, o, 73100 + m, lig=L2, tarih="2026-09-01")

    ozetle(cur, oyuncular=[o], bitis=BITIS)

    assert _satirlar(cur, [o])[o]["competition_ref"] == L2


@pytest.mark.db
def test_esik_alti_satir_yazilir_yuzdelik_yok(cur):
    akranlar = _akranlar(cur, 5)
    az = _oyuncu(cur, "AZ")
    for m in range(2):
        _stat(cur, az, 74000 + m, dakika=150.0, tackles=3.0)

    ozetle(cur, oyuncular=akranlar + [az], bitis=BITIS)
    satir = _satirlar(cur, akranlar + [az])

    assert satir[az]["minutes"] == 300 and satir[az]["stats"]["tackles"]["p90"] == 1.8
    assert satir[az]["stats"]["tackles"]["percentile"] is None and satir[az]["peer_count"] == 5
    assert satir[akranlar[4]]["stats"]["tackles"]["percentile"] == 90


@pytest.mark.db
def test_grupta_bes_kisiden_az(cur):
    akranlar = _akranlar(cur, 4)

    ozetle(cur, oyuncular=akranlar, bitis=BITIS)

    assert all(s["stats"]["tackles"]["percentile"] is None and s["stats"]["tackles"]["p90"] is not None
               for s in _satirlar(cur, akranlar).values())


@pytest.mark.db
def test_isi_haritasi_kismi_ve_yok(cur):
    x, y = _oyuncu(cur, "IX"), _oyuncu(cur, "IY")

    for m in range(2):
        _stat(cur, x, 75000 + m, lig=L1)
        _nokta(cur, x, 75000 + m, [10.0, 20.0, 30.0], [5.0, 5.0, 5.0], lig=L1)
    for m in range(3):
        _stat(cur, x, 75100 + m, lig=L2)
    _stat(cur, y, 75200)

    ozetle(cur, oyuncular=[x, y], bitis=BITIS)
    satir = _satirlar(cur, [x, y])

    assert satir[x]["heat_matches"] == 2 and sum(satir[x]["heat"]) == 6 and len(satir[x]["heat"]) == 294
    assert satir[x]["zones"]["lanes"]["left"] == 100
    assert satir[y]["heat"] is None and satir[y]["zones"] is None and satir[y]["heat_matches"] == 0


@pytest.mark.db
def test_yeniden_calisinca_satirlar_tekrar_yazilir(cur):
    akranlar = _akranlar(cur, 5)

    assert ozetle(cur, oyuncular=akranlar, bitis=BITIS) == 5
    assert ozetle(cur, oyuncular=akranlar, bitis=BITIS) == 5

    cur.execute("SELECT count(*) FROM core.player_profile_12m WHERE player_id = ANY(%s);", (akranlar,))
    assert cur.fetchone()[0] == 5


@pytest.mark.db
def test_kesirli_istatistik_iki_ligde_toplanir(cur):
    """passes_ok / passes_total: pct = toplam ok / toplam total, p90 = toplam ok / toplam dakika × 90."""

    x = _oyuncu(cur, "KS")
    _stat(cur, x, 75000, lig=L1, tarih="2026-05-01", passes_ok=30, passes_total=40)
    _stat(cur, x, 75001, lig=L1, tarih="2026-05-08", passes_ok=20, passes_total=30)
    _stat(cur, x, 75100, lig=L2, tarih="2026-02-01", passes_ok=10, passes_total=30)

    ozetle(cur, oyuncular=[x], bitis=BITIS)
    s = _satirlar(cur, [x])[x]

    assert s["minutes"] == 270 and len(s["leagues"]) == 2
    # lig başına yüzdelerin ortalaması (71 ve 33 → 52) değil: 60 / 100
    assert s["stats"]["passes"]["pct"] == 60
    assert s["stats"]["passes"]["p90"] == round(60 / 270 * 90, 2)


@pytest.mark.db
def test_en_yuksek_hiz_iki_ligin_en_buyugu(cur):
    o = _oyuncu(cur, "HZ12")
    for m in range(2):                                        # iki ligde 360 dk koşu verisi
        _stat(cur, o, 71000 + m, lig=L1, distance=9000.0, top_speed=31.0)
        _stat(cur, o, 71010 + m, lig=L2, tarih="2026-08-05", distance=9500.0, top_speed=33.5)
    ozetle(cur, [o])
    s = _satirlar(cur, [o])[o]["stats"]
    assert s["top_speed"]["value"] == pytest.approx(33.5)
    assert s["distance"]["p90"] == 9250
