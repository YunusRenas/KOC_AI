import pytest

from briefing import guncelle
from ingest.http_client import FetchError
from ingest.runs import IngestRun


def hedef(pid, tm_id, kulup_tm=10, fm=None):
    return {"id": pid, "tm_id": tm_id, "fotmob_id": fm, "club_id": 1, "club_tm_id": kulup_tm,
            "club_name": "Pytest FK", "competition_key": "TUR1"}


@pytest.fixture
def sahte(monkeypatch):
    """Ağsız toplayıcılar: kadro sayfası, sakatlık ve FotMob cevapları test başına ayarlanır."""

    durum = {"kadro": {10: [1, 2]}, "sakatlik_hatali": set(), "fm_hatali": set()}

    def kadro(club_tm_id, club_name, competition_key, client, max_age):
        if club_tm_id not in durum["kadro"]:
            raise FetchError("https://x", "kadro yok")
        return [{"tm_id": t, "club_tm_id": club_tm_id, "competition_key": competition_key}
                for t in durum["kadro"][club_tm_id]]

    def sakatlik(player_ids, client, run, max_age):
        satirlar = []
        for t in player_ids:
            if t in durum["sakatlik_hatali"]:
                run.failed("hata")
                continue
            satirlar.append({"player_tm_id": t, "injury_raw": "Knock"})
            run.ok()
        return satirlar

    def fotmob(player_ids, client, run, max_age):
        sonuc = {ad: [] for ad in ("profiles", "season_stats", "matches", "shots", "positions")}
        for f in player_ids:
            if f in durum["fm_hatali"]:
                run.failed("hata")
            else:
                run.ok()
        return sonuc

    monkeypatch.setattr(guncelle, "collect_club_squad", kadro)
    monkeypatch.setattr(guncelle, "collect_injuries", sakatlik)
    monkeypatch.setattr(guncelle, "collect_players", fotmob)
    return durum


def test_kadroda_bulunmayan_basarisiz(sahte):
    sahte["kadro"] = {10: [1]}
    veri = guncelle.topla([hedef(101, 1), hedef(102, 2)], None, None, IngestRun(0))
    assert veri["basarili"] == {101}
    assert [s["tm_id"] for s in veri["kadro"]] == [1]


def test_kulup_sayfasi_hatasi_basarisiz(sahte):
    veri = guncelle.topla([hedef(101, 1, kulup_tm=99)], None, None, IngestRun(0))
    assert veri["basarili"] == set()


def test_sakatlik_sayfasi_hatasi_basarisiz(sahte):
    sahte["sakatlik_hatali"] = {2}
    veri = guncelle.topla([hedef(101, 1), hedef(102, 2)], None, None, IngestRun(0))
    assert veri["basarili"] == {101}


def test_fotmob_hatasi_basarili_sayilir(sahte):
    sahte["fm_hatali"] = {501}
    run = IngestRun(0)
    veri = guncelle.topla([hedef(101, 1, fm=501)], None, None, run)
    assert veri["basarili"] == {101} and run.items_failed == 1


def test_hafif_anlik_goruntu_lig_dosyasina_dokunmaz(tmp_path, monkeypatch):
    from datetime import date

    from ingest import parquet_store

    monkeypatch.setattr(parquet_store, "PARQUET_DIR", tmp_path)
    veri = {"kadro": [{"tm_id": 1}], "sakatlik": [], "fotmob": {"matches": [{"fotmob_id": 5}], "shots": []}}
    yollar = guncelle.anlik_goruntuleri_yaz(veri, date(2026, 10, 30))
    assert yollar and all(y.name == "HAFIF.parquet" and "date=2026-10-30" in str(y) for y in yollar)


@pytest.mark.db
def test_hedef_birlesimi_tekil(gecici_kullanici):
    from db import get_connection

    owner = gecici_kullanici
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.clubs (name) VALUES ('Pytest FK') RETURNING id;")
            kulup = cur.fetchone()[0]
            cur.execute("INSERT INTO core.players (name, current_club_id, is_active) VALUES "
                        "('Pytest A', %s, true), ('Pytest B', %s, true), ('Pytest C', NULL, true) RETURNING id;",
                        (kulup, kulup))
            a, b, c = [r[0] for r in cur.fetchall()]
            cur.execute("INSERT INTO hesap.watchlist (user_id, player_id) VALUES (%s, %s), (%s, %s);",
                        (owner, a, owner, c))
            cur.execute("INSERT INTO hesap.briefing_state (user_id, my_club_id) VALUES (%s, %s);", (owner, kulup))
            idler = [h["id"] for h in guncelle.hedef_oyuncular(cur)]
        # Diğer kullanıcıların hedefleri de gelir; bu kullanıcınınkiler tekrarsız içinde
        assert {a, b, c} <= set(idler) and len(idler) == len(set(idler))
    finally:
        conn.rollback()
        conn.close()


def test_eksikler_kayda_duser():
    run = IngestRun(0)
    hedefler = [hedef(1, 1), hedef(2, 2), hedef(3, None)]
    guncelle.kayit_eksikleri(run, hedefler, {1}, [])
    assert run.errors == ["1/2 oyuncu güncellenemedi"]

    run = IngestRun(0)
    run.ok()
    guncelle.kayit_eksikleri(run, hedefler, {1, 2}, ["inactive"])
    assert run.status == "partial" and "inactive" in run.errors[0]

    run = IngestRun(0)
    guncelle.kayit_eksikleri(run, hedefler, {1, 2}, [])
    assert run.status == "ok"


@pytest.mark.db
def test_yukleme_hatasi_guncellemeyi_basarisiz_yapar(monkeypatch):
    from db import get_connection

    kayit = {}

    def topla(hedef, tm, fm, run):
        kayit["id"] = run.id
        run.ok()
        return {"kadro": [], "sakatlik": [], "fotmob": {}, "basarili": {1}}

    def yukle(conn, gun):
        raise RuntimeError("yükleme patladı")

    monkeypatch.setattr(guncelle, "topla", topla)
    monkeypatch.setattr(guncelle, "anlik_goruntuleri_yaz", lambda veri, gun: [])
    monkeypatch.setattr(guncelle, "load_hafif", yukle)

    with pytest.raises(RuntimeError):
        guncelle.hafif_guncelle(tm_istemci=object(), fm_istemci=object())

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status, message, scope FROM core.ingest_runs WHERE id = %s;", (kayit["id"],))
            satirlar = cur.fetchall()
            cur.execute("DELETE FROM core.ingest_runs WHERE id = %s;", (kayit["id"],))
        conn.commit()
    finally:
        conn.close()

    assert len(satirlar) == 1 and satirlar[0][0] == "failed" and "yükleme patladı" in satirlar[0][1]
    assert satirlar[0][2] == "hepsi"
