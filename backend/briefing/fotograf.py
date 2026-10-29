"""Oyuncuların durum fotoğrafını veritabanından kurar, saklar ve geri okur.

Tüm tarih süzgeçleri `bugun`a göredir: kalibrasyon (kalibrasyon.py) geçmiş bir gün için de
aynı fotoğrafı kurabilsin.
"""

from collections import defaultdict
from datetime import date, timedelta

from psycopg2.extras import execute_values

from briefing.kurallar import SURE_ONCEKI, SURE_SON, Fotograf, form_durumu, sure_durumu


OYUNCU_MAC_GUN = 60          # süre durumu için oyuncunun kendi maç günleri bu kadar geriye bakılır
ALANLAR = ("taken_on", "club_id", "contract_until", "is_active", "market_value_eur", "injury_key",
           "injury_from", "injury_until", "form_state", "minutes_state")


def sezon_baslangici(bugun):
    return date(bugun.year if bugun.month >= 7 else bugun.year - 1, 7, 1)


def _oyuncular(cur, oyuncu_idleri):
    if oyuncu_idleri is None:
        cur.execute(
            """
            SELECT id, current_club_id, contract_until, is_active, market_value_eur FROM core.players
            WHERE is_active OR id IN (SELECT player_id FROM core.player_snapshot);
            """
        )
    else:
        cur.execute(
            "SELECT id, current_club_id, contract_until, is_active, market_value_eur FROM core.players "
            "WHERE id = ANY(%s);",
            (list(oyuncu_idleri),),
        )
    return cur.fetchall()


def _acik_sakatliklar(cur, idler, bugun):
    cur.execute(
        """
        SELECT DISTINCT ON (player_id) player_id, date_from, date_until, injury_raw
        FROM core.player_injuries
        WHERE player_id = ANY(%s) AND date_from <= %s AND (date_until IS NULL OR date_until >= %s)
        ORDER BY player_id, date_from DESC;
        """,
        (idler, bugun, bugun),
    )
    return {pid: (bas, bit, ham) for pid, bas, bit, ham in cur.fetchall()}


def _maclar(cur, idler, bugun):
    """Bu sezonun FotMob maçları: {oyuncu: [(tarih, dakika, reyting)]}."""

    cur.execute(
        """
        SELECT player_id, date, minutes, rating FROM core.player_matches
        WHERE player_id = ANY(%s) AND source = 'fotmob' AND date >= %s AND date <= %s;
        """,
        (idler, sezon_baslangici(bugun), bugun),
    )
    sonuc = defaultdict(list)
    for pid, gun, dk, reyting in cur.fetchall():
        sonuc[pid].append((gun, dk or 0, reyting))
    return sonuc


def _takim_gunleri(cur, kulupler, bugun):
    """Kulüp → son maç günleri (eskiden yeniye, en fazla 8)."""

    cur.execute(
        """
        SELECT club_id, array_agg(date ORDER BY date) FROM (
            SELECT DISTINCT club_id, date,
                   dense_rank() OVER (PARTITION BY club_id ORDER BY date DESC) AS sira
            FROM core.team_matches WHERE club_id = ANY(%s) AND date <= %s
        ) t WHERE sira <= %s GROUP BY club_id;
        """,
        (kulupler, bugun, SURE_ONCEKI + SURE_SON),
    )
    return dict(cur.fetchall())


def fotograflar(cur, oyuncu_idleri, bugun):
    satirlar = _oyuncular(cur, oyuncu_idleri)
    idler = [r[0] for r in satirlar]
    sakatlik = _acik_sakatliklar(cur, idler, bugun)
    maclar = _maclar(cur, idler, bugun)
    takim = _takim_gunleri(cur, list({r[1] for r in satirlar if r[1]}), bugun)
    sinir = bugun - timedelta(days=OYUNCU_MAC_GUN)

    sonuc = {}
    for pid, kulup, bitis, aktif, deger in satirlar:
        acik = sakatlik.get(pid)
        oyuncu_maclari = maclar.get(pid, [])
        form, son5, sezon = form_durumu(oyuncu_maclari)

        dakikalar = defaultdict(int)
        for gun, dk, _ in oyuncu_maclari:
            dakikalar[gun] += dk
        gunler = set(takim.get(kulup, [])) | {g for g in dakikalar if g >= sinir}
        sure, son3 = sure_durumu(sorted(gunler), dakikalar)

        sonuc[pid] = Fotograf(
            taken_on=bugun, club_id=kulup, contract_until=bitis, is_active=aktif, market_value_eur=deger,
            injury_key=f"{acik[0].isoformat()}|{acik[2]}" if acik else None,
            injury_from=acik[0] if acik else None, injury_until=acik[1] if acik else None,
            form_state=form, minutes_state=sure, form_last5=son5, form_season=sezon,
            last_match_on=max((g for g, _, _ in oyuncu_maclari), default=None), minutes_last3=son3,
        )
    return sonuc


def onceki_fotograflar(cur, oyuncu_idleri):
    cur.execute(f"SELECT player_id, {', '.join(ALANLAR)} FROM core.player_snapshot WHERE player_id = ANY(%s);",
                (list(oyuncu_idleri),))
    return {r[0]: Fotograf(**dict(zip(ALANLAR, r[1:]))) for r in cur.fetchall()}


def fotograf_yaz(cur, fotolar):
    if not fotolar:
        return
    execute_values(
        cur,
        f"""
        INSERT INTO core.player_snapshot (player_id, {', '.join(ALANLAR)}) VALUES %s
        ON CONFLICT (player_id) DO UPDATE SET {', '.join(f'{a} = EXCLUDED.{a}' for a in ALANLAR)};
        """,
        [(pid, *(getattr(f, a) for a in ALANLAR)) for pid, f in fotolar.items()],
    )
