import re

import psycopg2.errors

from hesap import sifre as sifre_modulu

_AD_DESENI = re.compile(r"[A-Za-z0-9._-]{1,32}")
_ROLLER = ("yonetici", "koc")
_ALANLAR = "id, username, role, lang, must_change_password, is_active, created_at, last_login_at"


def _sozluk(cur, satir) -> dict | None:
    if satir is None:
        return None
    return {k.name: v for k, v in zip(cur.description, satir)}


def olustur(conn, username: str, role: str) -> tuple[int, str]:
    ad = (username or "").strip()
    if not _AD_DESENI.fullmatch(ad):
        raise ValueError("invalid_username")
    if role not in _ROLLER:
        raise ValueError("invalid_role")
    gecici = sifre_modulu.gecici()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO hesap.users (username, password_hash, role) VALUES (%s, %s, %s) RETURNING id;",
                (ad, sifre_modulu.ozet(gecici), role),
            )
            user_id = cur.fetchone()[0]
        conn.commit()
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        raise ValueError("username_taken")
    except Exception:
        conn.rollback()
        raise
    return user_id, gecici


def bul_ad(cur, username: str) -> dict | None:
    cur.execute(
        f"SELECT {_ALANLAR}, password_hash FROM hesap.users WHERE lower(username) = lower(%s);",
        ((username or "").strip(),),
    )
    return _sozluk(cur, cur.fetchone())


def bul(cur, user_id) -> dict | None:
    cur.execute(f"SELECT {_ALANLAR}, password_hash FROM hesap.users WHERE id = %s;", (user_id,))
    return _sozluk(cur, cur.fetchone())


def listele(cur) -> list[dict]:
    cur.execute(f"SELECT {_ALANLAR} FROM hesap.users ORDER BY id;")
    return [_sozluk(cur, s) for s in cur.fetchall()]


def son_aktif_yonetici_mi(cur, user_id) -> bool:
    """Hedef aktif bir yönetici ve başka aktif yönetici kalmıyorsa True."""
    cur.execute(
        "SELECT count(*) FILTER (WHERE id <> %s), bool_or(id = %s) "
        "FROM hesap.users WHERE role = 'yonetici' AND is_active;",
        (user_id, user_id),
    )
    digerleri, hedef = cur.fetchone()
    return bool(hedef) and digerleri == 0


def _oturumlari_sil(cur, user_id) -> None:
    cur.execute("DELETE FROM hesap.sessions WHERE user_id = %s;", (user_id,))


def sifre_sifirla(conn, user_id) -> str:
    gecici = sifre_modulu.gecici()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE hesap.users SET password_hash = %s, must_change_password = true WHERE id = %s;",
            (sifre_modulu.ozet(gecici), user_id),
        )
        if cur.rowcount == 0:
            conn.rollback()
            raise ValueError("user_not_found")
        _oturumlari_sil(cur, user_id)
    conn.commit()
    return gecici


def sifre_degistir(conn, user_id, yeni: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE hesap.users SET password_hash = %s, must_change_password = false WHERE id = %s;",
            (sifre_modulu.ozet(yeni), user_id),
        )
    conn.commit()


def durum_yaz(conn, user_id, aktif: bool) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE hesap.users SET is_active = %s WHERE id = %s;", (aktif, user_id))
        if cur.rowcount == 0:
            conn.rollback()
            raise ValueError("user_not_found")
        if not aktif:
            _oturumlari_sil(cur, user_id)
    conn.commit()


def sil(conn, user_id) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM hesap.users WHERE id = %s;", (user_id,))
        if cur.rowcount == 0:
            conn.rollback()
            raise ValueError("user_not_found")
    conn.commit()


def dil_yaz(conn, user_id, lang: str) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE hesap.users SET lang = %s WHERE id = %s;", (lang, user_id))
    conn.commit()
