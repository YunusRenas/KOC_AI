"""Brifing: sahibin (kullanıcı id'si) izleme listesi ve kendi kadrosundaki olaylar, okundu bilgisi.

Kapsam: izleme listesindeki oyuncular ("watchlist") + kulübü kendi kulübüm olan ya da kendi
kulübümden ayrılan/gelen oyuncular ("squad"). İkisinde de olan oyuncu yalnız izleme listesinde.
core.players'ta artık olmayan oyuncunun olayları atlanır (JOIN).
"""

from briefing.guncelle import son_guncelleme
from briefing.kurallar import ONEM


GUN = 30


def _durum(cur, owner):
    cur.execute(
        "SELECT s.my_club_id, s.read_upto, c.name FROM hesap.briefing_state s "
        "LEFT JOIN core.clubs c ON c.id = s.my_club_id WHERE s.user_id = %s;",
        (owner,),
    )
    satir = cur.fetchone()
    return satir if satir else (None, 0, None)


def _olaylar(cur, owner, kulup, gun):
    cur.execute(
        """
        SELECT e.id, e.type, e.happened_on, e.details, p.id, p.name,
               p.id IN (SELECT player_id FROM hesap.watchlist WHERE user_id = %(owner)s) AS izleniyor
        FROM hesap.player_events e
        JOIN core.players p ON p.id = e.player_id
        WHERE e.created_at >= now() - make_interval(days => %(gun)s)
          AND (p.id IN (SELECT player_id FROM hesap.watchlist WHERE user_id = %(owner)s)
               OR p.current_club_id = %(kulup)s
               OR (e.type = 'club_change' AND %(kulup)s IN ((e.details->>'from_club_id')::bigint,
                                                            (e.details->>'to_club_id')::bigint)));
        """,
        {"owner": owner, "kulup": kulup, "gun": gun},
    )
    return cur.fetchall()


def _sirala(olaylar, read_upto):
    return sorted(olaylar, key=lambda e: (e["id"] <= read_upto, -e["happened_on"].toordinal(),
                                          ONEM.get(e["type"], 9), -e["id"]))


def brifing(cur, owner, gun=GUN):
    kulup, read_upto, kulup_adi = _durum(cur, owner)
    bolumler = {"watchlist": [], "squad": []}

    for eid, tur, olay_gunu, ayrinti, pid, ad, izleniyor in _olaylar(cur, owner, kulup, gun):
        bolumler["watchlist" if izleniyor else "squad"].append(
            {"id": eid, "type": tur, "happened_on": olay_gunu, "player": {"id": pid, "name": ad},
             "details": ayrinti})

    son = son_guncelleme(cur)
    return {
        "my_club": {"id": kulup, "name": kulup_adi} if kulup else None,
        "last_refresh": {"at": son["at"].isoformat(), "status": son["status"]} if son else None,
        "read_upto": read_upto,
        "watchlist": _sirala(bolumler["watchlist"], read_upto),
        "squad": _sirala(bolumler["squad"], read_upto),
    }


def okunmamis(cur, owner, gun=GUN):
    kulup, read_upto, _ = _durum(cur, owner)
    return sum(1 for satir in _olaylar(cur, owner, kulup, gun) if satir[0] > read_upto)


def okundu(conn, owner, upto):
    # Var olan en büyük olay kimliğini aşamaz: yoksa ileride yazılacak olaylar baştan okunmuş sayılırdı
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO hesap.briefing_state (user_id, read_upto)
            VALUES (%s, LEAST(%s, (SELECT coalesce(max(id), 0) FROM hesap.player_events)))
            ON CONFLICT (user_id) DO UPDATE
                SET read_upto = GREATEST(hesap.briefing_state.read_upto, EXCLUDED.read_upto), updated_at = now()
            RETURNING read_upto;
            """,
            (owner, upto),
        )
        deger = cur.fetchone()[0]
    conn.commit()
    return deger


def kulubumu_yaz(conn, owner, club_id):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO hesap.briefing_state (user_id, my_club_id) VALUES (%s, %s)
            ON CONFLICT (user_id) DO UPDATE SET my_club_id = EXCLUDED.my_club_id, updated_at = now();
            """,
            (owner, club_id),
        )
    conn.commit()


def kulubum(cur, owner):
    """Hesabın kendi takımı {id, name}; seçilmemişse ya da kulüp veride artık yoksa None."""
    cur.execute(
        "SELECT c.id, c.name FROM hesap.briefing_state s JOIN core.clubs c ON c.id = s.my_club_id "
        "WHERE s.user_id = %s;",
        (owner,),
    )
    satir = cur.fetchone()
    return {"id": satir[0], "name": satir[1]} if satir else None
