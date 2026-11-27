import json
from datetime import date
from uuid import uuid4

import pytest

import briefing_routes
from briefing.okuma import brifing, kulubumu_yaz, okundu, okunmamis


@pytest.fixture
def ortam(gecici_kullanici):
    from db import get_connection

    owner = gecici_kullanici
    conn = get_connection()
    kayit = {"kulup": [], "oyuncu": []}

    with conn.cursor() as cur:
        for ad in ("Pytest FK", "Pytest SK"):
            cur.execute("INSERT INTO core.clubs (name) VALUES (%s) RETURNING id;", (ad,))
            kayit["kulup"].append(cur.fetchone()[0])
    conn.commit()

    def oyuncu(kulup=None, izle=False):
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.players (name, current_club_id, is_active) VALUES (%s, %s, true) "
                        "RETURNING id;", (f"Pytest {len(kayit['oyuncu'])}", kulup))
            pid = cur.fetchone()[0]
            if izle:
                cur.execute("INSERT INTO hesap.watchlist (user_id, player_id) VALUES (%s, %s);", (owner, pid))
        conn.commit()
        kayit["oyuncu"].append(pid)
        return pid

    def olay(pid, tur, gun=date(2026, 10, 29), ayrinti=None, gun_once=0):
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO hesap.player_events (player_id, type, happened_on, details, dedup_key, created_at) "
                "VALUES (%s, %s, %s, %s, %s, now() - make_interval(days => %s)) RETURNING id;",
                (pid, tur, gun, json.dumps(ayrinti or {}), f"pytest:{uuid4().hex}", gun_once),
            )
            eid = cur.fetchone()[0]
        conn.commit()
        return eid

    yield type("Ortam", (), {"conn": conn, "owner": owner, "kulup": kayit["kulup"],
                             "oyuncu": staticmethod(oyuncu), "olay": staticmethod(olay)})

    with conn.cursor() as cur:
        # hesap'tan core'a yabancı anahtar yok: oyuncunun olayları kendiliğinden silinmez
        cur.execute("DELETE FROM hesap.briefing_state WHERE user_id = %s;", (owner,))
        cur.execute("DELETE FROM hesap.watchlist WHERE user_id = %s;", (owner,))
        cur.execute("DELETE FROM hesap.player_events WHERE player_id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("DELETE FROM core.players WHERE id = ANY(%s);", (kayit["oyuncu"],))
        cur.execute("DELETE FROM core.clubs WHERE id = ANY(%s);", (kayit["kulup"],))
    conn.commit()
    conn.close()


def oku(o):
    with o.conn.cursor() as cur:
        return brifing(cur, o.owner), okunmamis(cur, o.owner)


@pytest.mark.db
def test_bolumler_ve_sira(ortam):
    kulup = ortam.kulup[0]
    kulubumu_yaz(ortam.conn, ortam.owner, kulup)
    izlenen, kadro = ortam.oyuncu(izle=True), ortam.oyuncu(kulup)
    eski = ortam.olay(izlenen, "value_change", date(2026, 10, 29))
    okundu(ortam.conn, ortam.owner, eski)
    yeni_form = ortam.olay(izlenen, "form_up", date(2026, 10, 29))
    yeni_sakatlik = ortam.olay(izlenen, "injury_new", date(2026, 10, 29))
    kadro_olayi = ortam.olay(kadro, "injury_return", date(2026, 10, 28))

    b, sayi = oku(ortam)

    assert b["my_club"] == {"id": kulup, "name": "Pytest FK"} and b["read_upto"] == eski
    # Okunmamış önce; aynı gün önem sırası (sakatlık, sonra form)
    assert [e["id"] for e in b["watchlist"]] == [yeni_sakatlik, yeni_form, eski]
    assert [e["id"] for e in b["squad"]] == [kadro_olayi]
    assert b["watchlist"][0]["player"] == {"id": izlenen, "name": "Pytest 0"}
    assert sayi == 3


@pytest.mark.db
def test_cift_oyuncu_tek_bolum(ortam):
    kulubumu_yaz(ortam.conn, ortam.owner, ortam.kulup[0])
    pid = ortam.oyuncu(ortam.kulup[0], izle=True)
    ortam.olay(pid, "injury_new")

    b, sayi = oku(ortam)

    assert len(b["watchlist"]) == 1 and b["squad"] == [] and sayi == 1


@pytest.mark.db
def test_kulupten_ayrilan_kadroda(ortam):
    benim, diger = ortam.kulup
    kulubumu_yaz(ortam.conn, ortam.owner, benim)
    pid = ortam.oyuncu(diger)
    ortam.olay(pid, "club_change", ayrinti={"from_club_id": benim, "to_club_id": diger})
    ortam.olay(pid, "value_change")              # artık kadroda değil: bu olayı görmez

    b, _ = oku(ortam)

    assert [e["type"] for e in b["squad"]] == ["club_change"]


@pytest.mark.db
def test_okundu_geri_gitmez(ortam):
    eid = ortam.olay(ortam.oyuncu(izle=True), "inactive")
    assert okundu(ortam.conn, ortam.owner, eid) == eid
    assert okundu(ortam.conn, ortam.owner, eid - 1) == eid


@pytest.mark.db
def test_takim_yoksa_squad_bos(ortam):
    pid = ortam.oyuncu(ortam.kulup[0])
    ortam.olay(pid, "injury_new")

    b, sayi = oku(ortam)

    assert b["my_club"] is None and b["squad"] == [] and sayi == 0


@pytest.mark.db
def test_otuz_gun_siniri(ortam):
    pid = ortam.oyuncu(izle=True)
    ortam.olay(pid, "injury_new", gun_once=31)
    ortam.olay(pid, "value_change", gun_once=29)

    b, _ = oku(ortam)

    assert [e["type"] for e in b["watchlist"]] == ["value_change"]


def test_okunmamis_ucu(client, monkeypatch):
    monkeypatch.setattr(briefing_routes, "okunmamis", lambda cur, owner: 7)
    monkeypatch.setattr(briefing_routes, "get_connection", lambda: _SahteBaglanti())
    assert client.get("/api/v2/briefing/unread").json() == {"count": 7}


def test_okundu_negatif_reddedilir(client):
    assert client.post("/api/v2/briefing/read", json={"upto": -1}).status_code == 422


class _SahteBaglanti:
    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass


@pytest.mark.db
def test_okundu_gelecekteki_olaylari_kapsamaz(ortam):
    pid = ortam.oyuncu(izle=True)
    eid = ortam.olay(pid, "inactive")
    assert okundu(ortam.conn, ortam.owner, eid + 1_000_000) == eid
    yeni = ortam.olay(pid, "inactive")
    assert oku(ortam)[1] == 1 and yeni > eid


def test_okundu_cok_buyuk_sayi_reddedilir(client):
    assert client.post("/api/v2/briefing/read", json={"upto": 2**63}).status_code == 422
