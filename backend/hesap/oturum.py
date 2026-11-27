import hashlib
import secrets

SURE_GUN = 30
UZATMA_ESIGI_GUN = 29


def _ozet(anahtar: str) -> str:
    return hashlib.sha256(anahtar.encode("utf-8")).hexdigest()


def ac(conn, user_id) -> str:
    anahtar = secrets.token_urlsafe(32)
    with conn.cursor() as cur:
        # Süresi dolmuş oturumlar birikmesin: her girişte temizlenir
        cur.execute("DELETE FROM hesap.sessions WHERE expires_at < now();")
        cur.execute(
            "INSERT INTO hesap.sessions (token_hash, user_id, expires_at) "
            "VALUES (%s, %s, now() + make_interval(days => %s));",
            (_ozet(anahtar), user_id, SURE_GUN),
        )
        cur.execute("UPDATE hesap.users SET last_login_at = now() WHERE id = %s;", (user_id,))
    conn.commit()
    return anahtar


def kullanici(conn, anahtar: str) -> dict | None:
    """Anahtarın aktif kullanıcısı; süresi dolmuş/pasifse None. Kalan süre azsa oturumu uzatır."""
    if not anahtar:
        return None
    ozet = _ozet(anahtar)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT u.id, u.username, u.role, u.lang, u.must_change_password, u.is_active, "
            "       u.created_at, u.last_login_at "
            "FROM hesap.sessions s JOIN hesap.users u ON u.id = s.user_id "
            "WHERE s.token_hash = %s AND s.expires_at > now() AND u.is_active;",
            (ozet,),
        )
        satir = cur.fetchone()
        if satir is None:
            conn.rollback()
            return None
        sonuc = {k.name: v for k, v in zip(cur.description, satir)}
        cur.execute(
            "UPDATE hesap.sessions SET expires_at = now() + make_interval(days => %s) "
            "WHERE token_hash = %s AND expires_at < now() + make_interval(days => %s);",
            (SURE_GUN, ozet, UZATMA_ESIGI_GUN),
        )
    conn.commit()
    return sonuc


def kapat(conn, anahtar: str) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM hesap.sessions WHERE token_hash = %s;", (_ozet(anahtar),))
    conn.commit()


def hepsini_kapat(conn, user_id, haric_anahtar: str | None = None) -> None:
    """Kullanıcının oturumlarını siler; haric_anahtar verilirse yalnız o oturum kalır."""
    with conn.cursor() as cur:
        if haric_anahtar is None:
            cur.execute("DELETE FROM hesap.sessions WHERE user_id = %s;", (user_id,))
        else:
            cur.execute("DELETE FROM hesap.sessions WHERE user_id = %s AND token_hash <> %s;",
                        (user_id, _ozet(haric_anahtar)))
    conn.commit()
