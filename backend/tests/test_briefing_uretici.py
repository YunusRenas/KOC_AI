from datetime import date, timedelta

import pytest

from briefing.uretici import uret


pytestmark = pytest.mark.db

B = date(2026, 10, 30)


@pytest.fixture
def ortam():
    """Geçici iki kulüp ve oyuncu ekleyen yardımcı; test sonunda hepsi silinir."""

    from db import get_connection

    conn = get_connection()
    kulupler, oyuncular = [], []

    with conn.cursor() as cur:
        for ad in ("Pytest FK", "Pytest SK"):
            cur.execute("INSERT INTO core.clubs (name) VALUES (%s) RETURNING id;", (ad,))
            kulupler.append(cur.fetchone()[0])
    conn.commit()

    def oyuncu(kulup=None, deger=10_000_000, bitis=date(2028, 6, 30), aktif=True):
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO core.players (name, current_club_id, contract_until, market_value_eur, is_active, last_seen_date)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;
                """,
                (f"Pytest Oyuncu {len(oyuncular)}", kulup or kulupler[0], bitis, deger, aktif, B),
            )
            pid = cur.fetchone()[0]
        conn.commit()
        oyuncular.append(pid)
        return pid

    def calistir(sql, args=()):
        with conn.cursor() as cur:
            cur.execute(sql, args)
            sonuc = cur.fetchall() if cur.description else None
        conn.commit()
        return sonuc

    yield type("Ortam", (), {"conn": conn, "kulupler": kulupler, "oyuncu": staticmethod(oyuncu),
                             "sql": staticmethod(calistir), "oyuncular": oyuncular})

    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.team_matches WHERE source = 'pytest';")
        cur.execute("DELETE FROM core.player_injuries WHERE player_id = ANY(%s);", (oyuncular,))
        cur.execute("DELETE FROM core.player_transfers WHERE player_id = ANY(%s);", (oyuncular,))
        # hesap'tan core'a yabancı anahtar yok: fotoğraf ve olaylar kendiliğinden silinmez
        cur.execute("DELETE FROM hesap.player_events WHERE player_id = ANY(%s);", (oyuncular,))
        cur.execute("DELETE FROM hesap.player_snapshot WHERE player_id = ANY(%s);", (oyuncular,))
        cur.execute("DELETE FROM core.players WHERE id = ANY(%s);", (oyuncular,))
        cur.execute("DELETE FROM core.clubs WHERE id = ANY(%s);", (kulupler,))
    conn.commit()
    conn.close()


def olaylari(o, pid):
    return o.sql("SELECT type, happened_on, details, dedup_key FROM hesap.player_events WHERE player_id = %s "
                 "ORDER BY id;", (pid,))


def sakatlik_ekle(o, pid, baslangic, bitis, ham="Knee injury"):
    o.sql("INSERT INTO core.player_injuries (player_id, injury_raw, date_from, date_until, source) "
          "VALUES (%s, %s, %s, %s, 'transfermarkt');", (pid, ham, baslangic, bitis))


def test_ilk_calistirma_olay_yazmaz(ortam):
    pid = ortam.oyuncu()
    rapor = uret(ortam.conn, [pid], B)
    assert rapor["olay"] == 0 and rapor["yeni_fotograf"] == 1 and rapor["karsilastirilan"] == 0
    assert ortam.sql("SELECT is_active FROM hesap.player_snapshot WHERE player_id = %s;", (pid,)) == [(True,)]


def test_sakatlik_olayi_ve_fotograf_guncellenir(ortam):
    pid = ortam.oyuncu()
    uret(ortam.conn, [pid], B - timedelta(days=1))
    sakatlik_ekle(ortam, pid, date(2026, 10, 28), date(2026, 11, 18))

    rapor = uret(ortam.conn, [pid], B)

    assert rapor["olay"] == 1 and rapor["karsilastirilan"] == 1
    tur, gun, ayrinti, anahtar = olaylari(ortam, pid)[0]
    assert (tur, gun) == ("injury_new", date(2026, 10, 28))
    # Arayüz sakatlığı çevirebilsin diye bölge ve tür eklenir
    assert ayrinti == {"injury_raw": "Knee injury", "until": "2026-11-18", "body_part": "knee", "category": "unknown"}
    assert anahtar == f"{pid}:injury_new:2026-10-28|Knee injury"
    assert ortam.sql("SELECT injury_key FROM hesap.player_snapshot WHERE player_id = %s;", (pid,)) == [
        ("2026-10-28|Knee injury",)]


def test_tahmini_donus_asilinca_duzeltme_ve_gercek_donus(ortam):
    pid = ortam.oyuncu()
    sakatlik_ekle(ortam, pid, date(2026, 10, 1), date(2026, 10, 29), ham="Hamstring injury")
    uret(ortam.conn, [pid], date(2026, 10, 28))

    uret(ortam.conn, [pid], date(2026, 10, 30))       # TM tarihi güncellemedi: "döndü"
    ortam.sql("UPDATE core.player_injuries SET date_until = %s WHERE player_id = %s;", (date(2026, 11, 15), pid))
    uret(ortam.conn, [pid], date(2026, 10, 31))       # TM ileri attı: "uzadı"
    uret(ortam.conn, [pid], date(2026, 11, 16))       # gerçek dönüş

    olaylar_ = [(tur, gun, ayrinti.get("from"), ayrinti.get("to")) for tur, gun, ayrinti, _ in olaylari(ortam, pid)]
    assert olaylar_ == [
        ("injury_return", date(2026, 10, 30), None, None),
        ("injury_extended", date(2026, 10, 31), "2026-10-29", "2026-11-15"),
        ("injury_return", date(2026, 11, 16), None, None),
    ]


def test_ikinci_calistirma_tekrar_yazmaz(ortam):
    pid = ortam.oyuncu()
    uret(ortam.conn, [pid], B - timedelta(days=1))
    ortam.sql("UPDATE core.players SET market_value_eur = 15000000 WHERE id = %s;", (pid,))
    uret(ortam.conn, [pid], B)
    # Fotoğraf yazıldığı için ikinci çalıştırmada fark yok; fotoğrafı geri alsak bile aynı anahtar
    ortam.sql("UPDATE hesap.player_snapshot SET market_value_eur = 10000000 WHERE player_id = %s;", (pid,))
    rapor = uret(ortam.conn, [pid], B)
    assert rapor["olay"] == 0
    assert [r[0] for r in olaylari(ortam, pid)] == ["value_change"]


def test_kulup_degisimi_adlarla(ortam):
    pid = ortam.oyuncu()
    uret(ortam.conn, [pid], B - timedelta(days=1))
    ortam.sql("UPDATE core.players SET current_club_id = %s WHERE id = %s;", (ortam.kulupler[1], pid))
    ortam.sql("INSERT INTO core.player_transfers (player_id, date, from_club_name, to_club_name, fee_eur, source) "
              "VALUES (%s, %s, 'Pytest FK', 'Pytest SK', 4000000, 'transfermarkt');", (pid, B - timedelta(days=3)))

    uret(ortam.conn, [pid], B)

    tur, _, ayrinti, _ = olaylari(ortam, pid)[0]
    assert tur == "club_change"
    assert ayrinti == {"from_club_id": ortam.kulupler[0], "to_club_id": ortam.kulupler[1],
                       "from_club": "Pytest FK", "to_club": "Pytest SK", "fee_eur": 4000000}


def test_guvenlik_kontrolu(ortam):
    idler = [ortam.oyuncu() for _ in range(12)]
    uret(ortam.conn, idler, B - timedelta(days=1))
    ortam.sql("UPDATE core.players SET is_active = false WHERE id = ANY(%s);", (idler[:3],))

    rapor = uret(ortam.conn, idler, B)

    assert rapor["olay"] == 0 and rapor["atlanan_turler"] == ["inactive"]
    assert ortam.sql("SELECT count(*) FROM hesap.player_snapshot WHERE player_id = ANY(%s) AND is_active;",
                     (idler,)) == [(12,)]


def test_oyuncu_listesi_sinirlar(ortam):
    a, b = ortam.oyuncu(), ortam.oyuncu()
    uret(ortam.conn, [a, b], B - timedelta(days=1))
    ortam.sql("UPDATE core.players SET market_value_eur = 20000000 WHERE id = ANY(%s);", ([a, b],))

    uret(ortam.conn, [a], B)

    assert [r[0] for r in olaylari(ortam, a)] == ["value_change"] and olaylari(ortam, b) == []


def test_form_ve_sure_fotograftan(ortam):
    pid = ortam.oyuncu()
    kulup = ortam.kulupler[0]
    gunler = [B - timedelta(days=7 * i) for i in range(15, 0, -1)]          # 15 hafta, eskiden yeniye

    for i, gun in enumerate(gunler):
        ortam.sql("INSERT INTO core.team_matches (source, match_id, team_ref, club_id, opponent_ref, date, is_home) "
                  "VALUES ('pytest', %s, 'pt', %s, 'x', %s, true);", (900000 + i, kulup, gun))
        if i < 12:                                                           # son 3 maçta oynamadı
            reyting = 7.0 if i < 7 else 5.8
            ortam.sql("INSERT INTO core.player_matches (player_id, source, match_id, date, minutes, rating) "
                      "VALUES (%s, 'fotmob', %s, %s, 90, %s);", (pid, 900000 + i, gun, reyting))

    uret(ortam.conn, [pid], B)

    assert ortam.sql("SELECT form_state, minutes_state FROM hesap.player_snapshot WHERE player_id = %s;",
                     (pid,)) == [("low", "lost")]


def test_sure_milli_mac_karistirmaz(ortam):
    pid = ortam.oyuncu()
    kulup = ortam.kulupler[0]
    ortam.sql("UPDATE core.clubs SET fotmob_id = 990001 WHERE id = %s;", (kulup,))
    kulup_gunleri = [B - timedelta(days=7 * i) for i in range(8, 0, -1)]     # 8 kulüp maçı

    for i, gun in enumerate(kulup_gunleri):
        ortam.sql("INSERT INTO core.team_matches (source, match_id, team_ref, club_id, opponent_ref, date, is_home) "
                  "VALUES ('pytest', %s, 'pt', %s, 'x', %s, true);", (910000 + i, kulup, gun))
        dakika = 0 if i == 7 else 90                                         # son kulüp maçında yedek
        ortam.sql("INSERT INTO core.player_matches (player_id, source, match_id, date, minutes, team_ref) "
                  "VALUES (%s, 'fotmob', %s, %s, %s, 'fotmob:990001');", (pid, 910000 + i, gun, dakika))

    # Son kulüp maçından önce iki milli maçta yedekten girdi
    for j, gun in enumerate((kulup_gunleri[-1] - timedelta(days=4), kulup_gunleri[-1] - timedelta(days=2))):
        ortam.sql("INSERT INTO core.player_matches (player_id, source, match_id, date, minutes, team_ref) "
                  "VALUES (%s, 'fotmob', %s, %s, 15, 'fotmob:8256');", (pid, 920000 + j, gun))

    uret(ortam.conn, [pid], B)

    assert ortam.sql("SELECT minutes_state FROM hesap.player_snapshot WHERE player_id = %s;", (pid,)) == [("regular",)]
