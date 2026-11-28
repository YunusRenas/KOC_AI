"""Sunucunun kendi iş kayıtları (hesap.calisma): core dump ile baştan yazılsa da silinmez."""

from contextlib import contextmanager

from psycopg2.extras import Json


class Calisma:
    """Çalışan işin kaydı; durum/mesaj/ayrıntı iş sırasında doldurulur, çıkışta kaydedilir."""

    def __init__(self, id):
        self.id = id
        self.durum = "ok"
        self.mesaj = None
        self.ayrinti = {}


@contextmanager
def kaydet(conn, tur):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO hesap.calisma (tur) VALUES (%s) RETURNING id;", (tur,))
        k = Calisma(cur.fetchone()[0])
    conn.commit()

    try:
        yield k
    except Exception as hata:
        conn.rollback()
        hata_metni = f"{type(hata).__name__}: {hata}"
        _bitir(conn, k, "failed", f"{k.mesaj} | {hata_metni}"[:1000] if k.mesaj else hata_metni[:1000])
        raise

    _bitir(conn, k, k.durum, k.mesaj)


def _bitir(conn, k, durum, mesaj):
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE hesap.calisma SET durum = %s, bitti = now(), mesaj = %s, ayrinti = %s WHERE id = %s;",
            (durum, mesaj, Json(k.ayrinti or {}), k.id),
        )
    conn.commit()


def son(cur, tur, sadece_basarili=False):
    """En yeni biten kayıt (çalışmakta olanlar sayılmaz) ya da None."""

    kosul = "durum IN ('ok', 'partial')" if sadece_basarili else "durum <> 'running'"
    cur.execute(
        f"SELECT id, tur, durum, basladi, bitti, mesaj, ayrinti FROM hesap.calisma "
        f"WHERE tur = %s AND {kosul} ORDER BY basladi DESC, id DESC LIMIT 1;", (tur,))
    satir = cur.fetchone()
    if not satir:
        return None
    return dict(zip(("id", "tur", "durum", "basladi", "bitti", "mesaj", "ayrinti"), satir))
