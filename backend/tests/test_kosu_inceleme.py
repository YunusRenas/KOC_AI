"""Koşu verisi son inceleme bulguları (2026-11-09): veri dakikası, lig değiştiren oyuncu/takım, bölge süzmesi,
sezon başı sıralaması, doğrulama satırı, ev/deplasman süzmesinde koşu cümlesi."""

import psycopg2.extensions
import pytest

from assistant.cevap import KOSU_YOK, _kosu, _takim_olcum


class _Imlec(psycopg2.extensions.cursor):
    club_id = None


@pytest.fixture
def cur():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=_Imlec) as c:
            c.execute("INSERT INTO core.clubs (name) VALUES ('Pytest Kosu Inceleme') RETURNING id;")
            c.club_id = c.fetchone()[0]
            yield c
    finally:
        conn.rollback()
        conn.close()


def _oyuncu(cur, ad, mevki="Midfield"):
    cur.execute("INSERT INTO core.players (name, position) VALUES (%s, %s) RETURNING id;", (f"Pytest {ad}", mevki))
    return cur.fetchone()[0]


def _stat(cur, oyuncu, mac, dakika=90.0, lig="PYT1", sezon=2026, tarih="2026-08-01", **alanlar):
    alanlar = {"source": "pytest", "match_id": mac, "player_ref": f"pytest:{oyuncu}", "player_id": oyuncu,
               "club_id": cur.club_id, "date": tarih, "season": sezon, "competition_ref": lig, "minutes": dakika, **alanlar}
    cur.execute(f"INSERT INTO core.match_player_stats ({', '.join(alanlar)}) VALUES ({', '.join(['%s'] * len(alanlar))});",
                list(alanlar.values()))


def _profil(cur, oyuncu, lig="PYT1"):
    cur.execute("SELECT stats FROM core.player_match_profile WHERE player_id = %s AND competition_ref = %s;", (oyuncu, lig))
    return cur.fetchone()[0]


# ---------------- 1: veri dakikası (Critical) ----------------

@pytest.mark.db
def test_kisa_sureli_giris_ve_az_veri_dakikasi_90_dk_degeri_vermez(cur):
    from features.match_profile import ozetle
    kisa = _oyuncu(cur, "KISA")
    _stat(cur, kisa, 9900, dakika=1.0, distance=1600.0, sprints=1.0, top_speed=29.0)      # uzatma dakikası girişi
    az = _oyuncu(cur, "AZ")
    _stat(cur, az, 9901, dakika=120.0, distance=13000.0, sprints=10.0)                     # 270 dk altı veri
    ozetle(cur, ["PYT1"])
    assert _profil(cur, kisa)["distance"]["p90"] is None
    assert _profil(cur, az)["distance"]["p90"] is None


@pytest.mark.db
def test_yuzdelik_grubu_veri_dakikasiyla_secilir(cur):
    from features.match_profile import ozetle
    akranlar = [_oyuncu(cur, f"AK{i}") for i in range(5)]
    for i, o in enumerate(akranlar):
        for m in range(5):
            _stat(cur, o, 9910 + m, distance=9000.0 + 100 * i)
    karma = _oyuncu(cur, "KARMA")                         # 900 dk oynadı, yalnız 1 maçta koşu verisi
    for m in range(10):
        _stat(cur, karma, 9910 + m, distance=14000.0 if m == 0 else None)
    ozetle(cur, ["PYT1"])
    assert _profil(cur, karma)["distance"]["percentile"] is None
    assert _profil(cur, akranlar[4])["distance"]["percentile"] == 90        # karma gruba girmedi: 5 kişi


@pytest.mark.db
def test_12_ayda_lig_degistiren_oyuncunun_kisa_pl_verisi_sayilmaz(cur):
    from features.profile_12m import ozetle
    o = _oyuncu(cur, "LIGDEG")
    for m in range(25):
        _stat(cur, o, 9920 + m, lig="PYT2", tarih="2026-08-02")
    _stat(cur, o, 9950, dakika=1.0, lig="PYT1", distance=1600.0, tarih="2026-08-03")
    ozetle(cur, [o])
    cur.execute("SELECT stats FROM core.player_profile_12m WHERE player_id = %s;", (o,))
    s = cur.fetchone()[0]
    assert (s.get("distance") or {}).get("p90") is None


# ---------------- 2: bölge süzmesi ----------------

def test_kosu_listesi_bolge_ve_lig_suzmesi():
    from assistant.asistan import kosu_listesi
    hiz = "physical_metrics_topspeed"
    assert kosu_listesi({"regions": ["south_america"], "sort_stat": hiz}) is None
    assert kosu_listesi({"competitions": ["TUR1"], "sort_stat": hiz}) is None
    assert kosu_listesi({"regions": ["top5"], "sort_stat": hiz}) == {"competitions": ["ENG1"], "sort_stat": hiz}
    assert kosu_listesi({"sort_stat": hiz, "position": "Defender"}) == {"competitions": ["ENG1"], "sort_stat": hiz,
                                                                          "position": "Defender"}
    assert kosu_listesi({"competitions": ["TUR1"], "sort_stat": "goals"}) == {"competitions": ["TUR1"], "sort_stat": "goals"}


# ---------------- 3: lig değiştiren oyuncu ----------------

SON = [{"date": "2026-05-24", "opponent": "Chelsea", "minutes": 90.0, "distance": 10400.0, "sprints": 12.0, "top_speed": 33.1}]


def test_lig_degistiren_oyuncuda_son_mac_denmez():
    r = {"player": {"id": 1, "name": "Vitor Reis"}, "physical": SON, "physical_profile": None, "physical_current": False}
    metin = _kosu(r, "tr", "Vitor Reis", "/oyuncular/1")["text"]
    assert KOSU_YOK["tr"] in metin and "son maçta" not in metin and "Premier Lig'deki son maçı" in metin


def test_pl_oyuncusunda_kosu_verisi_olan_son_mac():
    r = {"player": {"id": 1, "name": "Saka"}, "physical": SON, "physical_profile": None, "physical_current": True}
    metin = _kosu(r, "tr", "Saka", "/oyuncular/1")["text"]
    assert "koşu verisi olan son maçında" in metin and KOSU_YOK["tr"] not in metin


@pytest.mark.db
def test_arac_guncel_lig_bilgisi():
    from assistant.araclar import calistir
    assert calistir("player_match_profile", {"player": 1297, "topic": "kosu"})["physical_current"] is True
    assert calistir("player_match_profile", {"player": 3988, "topic": "kosu"})["physical_current"] is False


# ---------------- 4 ve 5: küme düşen takım, sezon başı lig sıralaması ----------------

def _mac(cur, mac, ev, dep, km, tarih, sezon, lig="PYT1"):
    for takim, rakip, evde in ((ev, dep, True), (dep, ev, False)):
        cur.execute("INSERT INTO core.team_matches (source, match_id, team_ref, opponent_ref, team_name, opponent_name, "
                    "date, season, competition_ref, is_home) VALUES ('fotmob', %s, %s, %s, %s, %s, %s, %s, %s, %s);",
                    (mac, f"fm:{takim}", f"fm:{rakip}", f"T{takim}", f"T{rakip}", tarih, sezon, lig, evde))
        cur.execute("INSERT INTO core.match_player_stats (source, match_id, team_ref, player_ref, date, season, "
                    "competition_ref, minutes, distance) VALUES ('fotmob', %s, %s, %s, %s, %s, %s, 90, %s);",
                    (mac, f"fm:{takim}", f"fm:{takim}x", tarih, sezon, lig, km * 1000))


@pytest.mark.db
def test_kume_dusen_takim_eski_lig_verisini_gostermez(cur):
    from takim_kosu import takim_kosu
    for lig in ("PYT1", "PYT2"):
        cur.execute("INSERT INTO core.competitions (key, name, country, tier, region) VALUES (%s, 'Pytest Lig', 'Pytest', 1, 'pytest');", (lig,))
    cur.execute("INSERT INTO core.clubs (name, fotmob_id, competition_key) VALUES ('Pytest Dusen', 987630001, 'PYT2') RETURNING id;")
    dusen = cur.fetchone()[0]
    cur.execute("INSERT INTO core.clubs (name, fotmob_id, competition_key) VALUES ('Pytest Kalan', 987630002, 'PYT1') RETURNING id;")
    kalan = cur.fetchone()[0]
    for i in range(6):
        _mac(cur, 987631000 + i, 987630001, 987630002, 110.0, f"2025-09-{i + 1:02d}", 2025)
    assert takim_kosu(cur, dusen) is None
    s = takim_kosu(cur, kalan)
    assert s is not None and s["competition_ref"] == "PYT1" and "competition_name" in s


@pytest.mark.db
def test_lig_sezonu_sezon_basinda_gecen_sezon(cur):
    from takim_kosu import lig_sezonu
    for i in range(6):
        _mac(cur, 987632000 + i, 987630011, 987630012, 110.0, f"2025-09-{i + 1:02d}", 2025)
    _mac(cur, 987632100, 987630011, 987630012, 110.0, "2026-08-10", 2026)
    assert lig_sezonu(cur, "PYT1") == 2025
    for i in range(5):
        _mac(cur, 987632200 + i, 987630011, 987630012, 110.0, f"2026-08-{i + 11:02d}", 2026)
    assert lig_sezonu(cur, "PYT1") == 2026


# ---------------- 6: doğrulama raporu ----------------

@pytest.mark.db
def test_dogrula_raporunda_kosu_satiri(capsys):
    from ingest import dogrula
    try:
        dogrula.main()
    except SystemExit:
        pass
    assert "koşu verisi: ENG1" in capsys.readouterr().out


# ---------------- 7: takım ölçümünde ev/deplasman ve dönem ----------------

KOSU = {"km_per_match": 119.4, "rank": 2, "league_teams": 20, "sprints_per_match": 108.2, "season_label": "2026/27", "matches": 10}
TOPLAM = {"matches": 10, "w": 7, "d": 2, "l": 1, "points": 23, "goals_for": 20, "goals_against": 6, "running": KOSU}


def test_ev_deplasman_ayrimi_koşuyu_gosterir():
    r = {"club": {"id": 44, "name": "Arsenal"}, "metrics": ["running"], "totals": TOPLAM, "rank": None,
         "scope": {"last": 10, "season": None, "season_label": None, "venue": "both"},
         "home": {k: v for k, v in TOPLAM.items() if k != "running"}, "away": {k: v for k, v in TOPLAM.items() if k != "running"}}
    metin = _takim_olcum(r, "tr")["text"]
    assert "119,4 km" in metin and KOSU_YOK["tr"] not in metin and "süzme" in metin


def test_donem_secilince_kosu_kendi_sezonunu_soyler():
    r = {"club": {"id": 44, "name": "Arsenal"}, "metrics": ["running"], "totals": TOPLAM, "rank": None,
         "scope": {"last": None, "season": 2025, "season_label": "2025/26", "venue": None}}
    metin = _takim_olcum(r, "tr")["text"]
    assert "119,4 km" in metin and "süzme" in metin
