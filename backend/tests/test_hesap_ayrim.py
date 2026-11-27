"""Kişiye özel veri ayrımı: koçlar birbirinin izleme listesini, asistan kaydını ve brifing durumunu göremez."""

import json
from uuid import uuid4

import pytest

from assistant.kayit import kaydet
from briefing.guncelle import hedef_oyuncular
from hesap import kullanicilar


pytestmark = pytest.mark.db


@pytest.fixture
def ortam():
    """Geçici kulüp/oyuncu/olay ekleyen yardımcı; sonunda core ve hesap satırları temizlenir."""

    from db import get_connection

    conn = get_connection()
    kayit = {"kulup": [], "oyuncu": [], "kullanici": []}

    def kulup():
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.clubs (name) VALUES ('Pytest Ayrım FK') RETURNING id;")
            kid = cur.fetchone()[0]
        conn.commit()
        kayit["kulup"].append(kid)
        return kid

    def oyuncu(kulup_id=None, aktif=True):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.players (name, current_club_id, is_active, market_value_eur) "
                        "VALUES (%s, %s, %s, 1000000) RETURNING id;",
                        (f"Pytest Ayrım {len(kayit['oyuncu'])}", kulup_id, aktif))
            pid = cur.fetchone()[0]
        conn.commit()
        kayit["oyuncu"].append(pid)
        return pid

    def olay(pid):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO hesap.player_events (player_id, type, happened_on, details, dedup_key) "
                        "VALUES (%s, 'injury_new', current_date, %s, %s) RETURNING id;",
                        (pid, json.dumps({}), f"pytest:{uuid4().hex}"))
            eid = cur.fetchone()[0]
        conn.commit()
        return eid

    def kullanici(aktif=True):
        user_id, _ = kullanicilar.olustur(conn, f"pytest-ayrim-{uuid4().hex[:8]}", "koc")
        if not aktif:
            kullanicilar.durum_yaz(conn, user_id, False)
        kayit["kullanici"].append(user_id)
        return user_id

    def izle(user_id, pid):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO hesap.watchlist (user_id, player_id) VALUES (%s, %s);", (user_id, pid))
        conn.commit()

    def kulubum(user_id, kulup_id):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO hesap.briefing_state (user_id, my_club_id) VALUES (%s, %s);", (user_id, kulup_id))
        conn.commit()

    yield type("Ortam", (), {"conn": conn, "kulup": staticmethod(kulup), "oyuncu": staticmethod(oyuncu),
                             "olay": staticmethod(olay), "kullanici": staticmethod(kullanici),
                             "izle": staticmethod(izle), "kulubum": staticmethod(kulubum)})

    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM hesap.users WHERE id = ANY(%s);", (kayit["kullanici"],))
        cur.execute("DELETE FROM hesap.watchlist WHERE player_id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("DELETE FROM hesap.player_events WHERE player_id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("DELETE FROM hesap.player_snapshot WHERE player_id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("UPDATE hesap.briefing_state SET my_club_id = NULL WHERE my_club_id = ANY(%s);", (kayit["kulup"],))
        cur.execute("DELETE FROM core.players WHERE id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("DELETE FROM core.clubs WHERE id = ANY(%s);", (kayit["kulup"],))
    conn.commit()
    conn.close()


def test_izleme_listesi_kisiye_ozel(koc_client_yap, ortam):
    (a, _), (b, _) = koc_client_yap(), koc_client_yap()
    pid = ortam.oyuncu()

    assert a.put(f"/api/v2/watchlist/{pid}", json={"note": "A'nın notu"}).status_code == 200
    assert b.get("/api/v2/watchlist").json()["players"] == []
    assert b.get("/api/v2/watchlist/ids").json()["ids"] == []

    assert b.delete(f"/api/v2/watchlist/{pid}").status_code == 404
    assert [o["id"] for o in a.get("/api/v2/watchlist").json()["players"]] == [pid]


def test_geri_bildirim_baskasinin_kaydina_404(koc_client_yap):
    (a, a_id), (b, _) = koc_client_yap(), koc_client_yap()
    log_id = kaydet(a_id, "vedat muriqi kaç gol attı", "tr", None, "player_goals", 0.9, "ok", "player_goals", 50)

    assert b.post("/api/v2/assistant/feedback", json={"log_id": log_id, "rating": -1}).status_code == 404
    assert a.post("/api/v2/assistant/feedback", json={"log_id": log_id, "rating": -1}).status_code == 200
    assert b.get("/api/v2/assistant/stats").json()["summary"]["questions"] == 0
    assert a.get("/api/v2/assistant/stats").json()["summary"]["thumbs_down"] == 1


def test_kulubum_ve_okundu_kisiye_ozel(koc_client_yap, ortam):
    (a, _), (b, _) = koc_client_yap(), koc_client_yap()
    kulup = ortam.kulup()
    eid = ortam.olay(ortam.oyuncu(kulup))

    assert a.put("/api/v2/briefing/my-club", json={"club_id": kulup}).status_code == 200
    assert a.post("/api/v2/briefing/read", json={"upto": eid}).json()["read_upto"] == eid

    ba, bb = a.get("/api/v2/briefing").json(), b.get("/api/v2/briefing").json()
    assert ba["my_club"]["id"] == kulup and ba["read_upto"] == eid
    assert bb["my_club"] is None and bb["read_upto"] == 0 and bb["squad"] == []


def test_veride_olmayan_oyuncu(koc_client_yap, ortam):
    a, _ = koc_client_yap()
    pid = ortam.oyuncu()
    a.put(f"/api/v2/watchlist/{pid}", json={})
    ortam.olay(pid)

    with ortam.conn.cursor() as cur:
        cur.execute("DELETE FROM core.players WHERE id = %s;", (pid,))
    ortam.conn.commit()

    satir = next(o for o in a.get("/api/v2/watchlist").json()["players"] if o["id"] == pid)
    assert satir["missing"] is True and satir["name"] is None and satir["club"] is None and satir["alerts"] == []
    assert pid in a.get("/api/v2/watchlist/ids").json()["ids"]

    r = a.get("/api/v2/briefing")
    assert r.status_code == 200 and r.json()["watchlist"] == []
    assert a.delete(f"/api/v2/watchlist/{pid}").status_code == 200


def test_kalici_silme_kisisel_veriyi_siler(ortam):
    user_id = ortam.kullanici()
    pid = ortam.oyuncu()
    ortam.izle(user_id, pid)
    ortam.kulubum(user_id, ortam.kulup())
    kaydet(user_id, "soru", "tr", None, "x", 0.5, "ok", None, 5)

    kullanicilar.sil(ortam.conn, user_id)

    with ortam.conn.cursor() as cur:
        for tablo in ("watchlist", "assistant_log", "briefing_state"):
            cur.execute(f"SELECT count(*) FROM hesap.{tablo} WHERE user_id = %s;", (user_id,))
            assert cur.fetchone()[0] == 0, tablo
    ortam.conn.commit()


def test_hedef_oyuncular_birlesim(ortam):
    a, b, pasif = ortam.kullanici(), ortam.kullanici(), ortam.kullanici(aktif=False)
    kulup = ortam.kulup()
    pa, pb, pc = ortam.oyuncu(), ortam.oyuncu(), ortam.oyuncu()
    kadro, kadro_pasif = ortam.oyuncu(kulup), ortam.oyuncu(kulup, aktif=False)
    ortam.izle(a, pa)
    ortam.izle(b, pb)
    ortam.izle(b, pa)                    # iki koçta da olan oyuncu bir kez gelir
    ortam.izle(pasif, pc)
    ortam.kulubum(a, kulup)

    with ortam.conn.cursor() as cur:
        idler = [h["id"] for h in hedef_oyuncular(cur)]
    ortam.conn.commit()

    assert len(idler) == len(set(idler))
    assert {pa, pb, kadro} <= set(idler)
    assert pc not in idler and kadro_pasif not in idler


def test_kulubum_hesapta_me_ile_gelir(koc_client_yap, ortam):
    (a, _), (b, _) = koc_client_yap(), koc_client_yap()
    kulup = ortam.kulup()

    assert a.get("/api/v2/auth/me").json()["user"]["my_club"] is None
    assert a.put("/api/v2/briefing/my-club", json={"club_id": kulup}).status_code == 200

    assert a.get("/api/v2/auth/me").json()["user"]["my_club"] == {"id": kulup, "name": "Pytest Ayrım FK"}
    assert b.get("/api/v2/auth/me").json()["user"]["my_club"] is None      # başka hesaba sızmaz

    # Kulüp veriden silinirse boş görünür
    with ortam.conn.cursor() as cur:
        cur.execute("DELETE FROM core.clubs WHERE id = %s;", (kulup,))
    ortam.conn.commit()
    assert a.get("/api/v2/auth/me").json()["user"]["my_club"] is None

    assert a.put("/api/v2/briefing/my-club", json={"club_id": None}).status_code == 200
    assert a.get("/api/v2/auth/me").json()["user"]["my_club"] is None


def test_asistan_istatistigi_yoneticide_tum_hesaplar(client, koc_client_yap):
    (a, a_id), (b, _) = koc_client_yap(), koc_client_yap()
    soru = f"pytest istatistik {uuid4().hex[:8]}"
    log_id = kaydet(a_id, soru, "tr", None, "x", 0.2, "unclear", None, 5)
    assert a.post("/api/v2/assistant/feedback", json={"log_id": log_id, "rating": -1}).status_code == 200

    def sorular(c):
        return {s["question"] for s in c.get("/api/v2/assistant/stats").json()["unclear"]}

    assert soru in sorular(a)
    assert soru not in sorular(b)                 # koç yalnız kendisininkini görür
    assert soru in sorular(client)                # yönetici tüm hesapları görür
