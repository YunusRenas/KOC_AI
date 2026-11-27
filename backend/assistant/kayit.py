"""Asistan soru kaydı: her soru bir satır (hesap.assistant_log, kullanıcı başına), 👍/👎 aynı satıra yazılır.

Veri sağlığı sayfasındaki "Asistan" bölümü ve niyet modelinin yeniden eğitimi bu kayıtları okur.
Cevabın tamamı saklanmaz; soru, anlaşılan niyet ve sonucun özeti yeter.
"""

from db import get_connection


NEDENLER = ("misunderstood", "wrong_number", "incomplete", "other")
LISTE = 20

_ARALIK = "user_id = %(owner)s AND created_at >= now() - make_interval(days => %(days)s)"


def kaydet(owner, question, lang, page, intent, confidence, status, tool, ms):
    """owner: kullanıcı id'si. Yeni satırın id'si. Hata olursa istisna atar (yakalamak çağıranın işi)."""

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO hesap.assistant_log (user_id, question, lang, page, intent, confidence, status, tool, ms) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;",
                (owner, question, lang, page, intent, confidence, status, tool, ms),
            )
            kayit_id = cur.fetchone()[0]
        conn.commit()
        return kayit_id
    finally:
        conn.close()


def geri_bildirim(owner, log_id, rating, reason, note):
    """Son tıklama geçerli: 👍'de eski neden ve not temizlenir. Satır yoksa ya da başkasınınsa False."""

    if rating == 1:
        reason = note = None
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE hesap.assistant_log SET rating = %s, reason = %s, note = %s WHERE id = %s AND user_id = %s;",
                        (rating, reason, note, log_id, owner))
            bulundu = cur.rowcount > 0
        conn.commit()
        return bulundu
    finally:
        conn.close()


def istatistik(owner, days):
    p = {"owner": owner, "days": days, "liste": LISTE}
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT count(*), count(*) FILTER (WHERE status NOT IN ('unclear', 'out_of_scope')), round(avg(ms)),
                       count(*) FILTER (WHERE rating = 1), count(*) FILTER (WHERE rating = -1)
                FROM hesap.assistant_log WHERE {_ARALIK};
                """, p)
            toplam, anlasilan, ort_ms, iyi, kotu = cur.fetchone()

            cur.execute(
                f"""
                SELECT question, created_at, intent, confidence, status FROM hesap.assistant_log
                WHERE {_ARALIK} AND status IN ('unclear', 'need_entity', 'out_of_scope')
                ORDER BY created_at DESC, id DESC LIMIT %(liste)s;
                """, p)
            anlasilmayan = [{"question": q, "at": at.isoformat(), "intent": i, "confidence": c, "kind": s}
                            for q, at, i, c, s in cur.fetchall()]

            cur.execute(
                f"""
                SELECT question, created_at, intent, reason, note FROM hesap.assistant_log
                WHERE {_ARALIK} AND rating = -1
                ORDER BY created_at DESC, id DESC LIMIT %(liste)s;
                """, p)
            begenilmeyen = [{"question": q, "at": at.isoformat(), "intent": i, "reason": r, "note": n}
                            for q, at, i, r, n in cur.fetchall()]
    finally:
        conn.close()

    return {"days": days,
            "summary": {"questions": toplam, "understood_pct": anlasilan / toplam if toplam else None,
                        "thumbs_up": iyi, "thumbs_down": kotu, "avg_ms": int(ort_ms) if ort_ms is not None else None},
            "unclear": anlasilmayan, "thumbs_down": begenilmeyen}
