import pytest

from db import get_connection
from hesap import calisma
from briefing import guncelle


def _sil(conn, idler):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM hesap.calisma WHERE id = ANY(%s);", (list(idler),))
    conn.commit()


@pytest.mark.db
def test_basarili_kayit():
    conn = get_connection()
    try:
        with calisma.kaydet(conn, "yedek") as k:
            k.mesaj = "tamam"
            k.ayrinti = {"boyut": 3}
        with conn.cursor() as cur:
            s = calisma.son(cur, "yedek")
        assert s["durum"] == "ok" and s["mesaj"] == "tamam" and s["ayrinti"] == {"boyut": 3}
        assert s["bitti"] is not None
        _sil(conn, [s["id"]])
    finally:
        conn.close()


@pytest.mark.db
def test_hata_failed_ve_yeniden_firlatir():
    conn = get_connection()
    try:
        with pytest.raises(RuntimeError):
            with calisma.kaydet(conn, "yedek"):
                raise RuntimeError("patladı")
        with conn.cursor() as cur:
            s = calisma.son(cur, "yedek")
        assert s["durum"] == "failed" and "patladı" in s["mesaj"]
        _sil(conn, [s["id"]])
    finally:
        conn.close()


@pytest.mark.db
def test_son_sadece_basarili():
    conn = get_connection()
    idler = []
    try:
        with calisma.kaydet(conn, "uret") as k:
            k.mesaj = "iyi"
        with conn.cursor() as cur:
            idler.append(calisma.son(cur, "uret")["id"])
        with pytest.raises(ValueError):
            with calisma.kaydet(conn, "uret"):
                raise ValueError("kötü")
        with conn.cursor() as cur:
            son = calisma.son(cur, "uret")
            iyi = calisma.son(cur, "uret", sadece_basarili=True)
        idler.append(son["id"])
        assert son["durum"] == "failed" and iyi["durum"] == "ok" and iyi["mesaj"] == "iyi"
        _sil(conn, idler)
    finally:
        conn.close()


@pytest.mark.db
def test_hafif_kaydi_hesapta(monkeypatch):
    def say(cur, tablo, kosul):
        cur.execute(f"SELECT count(*) FROM {tablo} WHERE {kosul};")
        return cur.fetchone()[0]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            core_once = say(cur, "core.ingest_runs", "source = 'hafif'")
            hesap_once = say(cur, "hesap.calisma", "tur = 'hafif'")
        conn.commit()

        def topla(hedef, tm, fm, run):
            run.ok()
            return {"kadro": [], "sakatlik": [], "fotmob": {}, "basarili": set()}

        monkeypatch.setattr(guncelle, "hedef_oyuncular", lambda cur: [])
        monkeypatch.setattr(guncelle, "topla", topla)
        monkeypatch.setattr(guncelle, "anlik_goruntuleri_yaz", lambda veri, gun: [])
        monkeypatch.setattr(guncelle, "load_hafif", lambda c, g: None)
        guncelle.hafif_guncelle(tm_istemci=object(), fm_istemci=object())

        with conn.cursor() as cur:
            assert say(cur, "core.ingest_runs", "source = 'hafif'") == core_once
            assert say(cur, "hesap.calisma", "tur = 'hafif'") == hesap_once + 1
            s = guncelle.son_guncelleme(cur)
            assert set(s) >= {"at", "status"} and s["status"] == "ok"
        _sil(conn, [calisma_id(conn)])
    finally:
        conn.close()


def calisma_id(conn):
    with conn.cursor() as cur:
        return calisma.son(cur, "hafif")["id"]
