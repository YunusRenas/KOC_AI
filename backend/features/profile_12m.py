"""Oyuncu başına son 12 ay profili: bütün ligler toplanır, yüzdelik ana lig + mevki grubuna göre.

Kullanım:  python -m features.profile_12m

Girdi:  core.match_player_stats, core.match_player_touches, core.players.position
Çıktı:  core.player_profile_12m (her çalıştırmada baştan yazılır)
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd
from psycopg2.extras import Json, execute_values

from db import get_connection
from features.match_profile import (
    izgara, istatistik_toplamlari, mevki_grubu, oyuncu_istatistikleri, toplam_birlestir, tum_sutunlar,
    yuzdelikleri_ekle,
)
from ingest.runs import ingest_run
from opponent_play import izgara_ozeti


PENCERE_GUN = 365
JSON_SUTUNLARI = {"leagues", "stats", "zones"}
YAZ_SUTUNLARI = ["player_id", "window_start", "window_end", "competition_ref", "club_id", "position_group",
                 "matches", "minutes", "leagues", "stats", "peer_count", "heat", "heat_matches", "zones"]


def _oku(cur, sorgu, parametre):
    cur.execute(sorgu, parametre)

    return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])


def pencere(cur, oyuncular=None):
    """(window_start, window_end): bitiş = istatistiklerdeki en son maç tarihi, başlangıç 365 gün öncesi."""

    cur.execute(
        "SELECT max(date) FROM core.match_player_stats WHERE player_id IS NOT NULL AND minutes > 0 "
        "AND (%(o)s::bigint[] IS NULL OR player_id = ANY(%(o)s));",
        {"o": oyuncular},
    )
    son = cur.fetchone()[0]

    return None if son is None else (son - timedelta(days=PENCERE_GUN), son)


def ana_lig(ligler):
    """En çok dakika alınan lig; eşitlikte son maçı en yeni olan."""

    return max(ligler, key=lambda l: (l["minutes"], l["son_tarih"]))["competition_ref"]


def _ligler(cur, baslangic, bitis, oyuncular):
    cur.execute(
        "SELECT DISTINCT competition_ref FROM core.match_player_stats WHERE competition_ref IS NOT NULL "
        "AND player_id IS NOT NULL AND date BETWEEN %(b)s AND %(e)s "
        "AND (%(o)s::bigint[] IS NULL OR player_id = ANY(%(o)s)) ORDER BY 1;",
        {"b": baslangic, "e": bitis, "o": oyuncular},
    )

    return [r[0] for r in cur.fetchall()]


def _lig_toplamlari(cur, lig, baslangic, bitis, oyuncular):
    sutunlar = ", ".join(f"s.{c}" for c in tum_sutunlar())
    stats = _oku(
        cur,
        f"""
        SELECT s.player_id, s.competition_ref, s.match_id, s.minutes, {sutunlar}
        FROM core.match_player_stats s
        WHERE s.competition_ref = %(l)s AND s.player_id IS NOT NULL AND s.date BETWEEN %(b)s AND %(e)s
          AND (%(o)s::bigint[] IS NULL OR s.player_id = ANY(%(o)s));
        """,
        {"l": lig, "b": baslangic, "e": bitis, "o": oyuncular},
    )

    return istatistik_toplamlari(stats, ["player_id", "competition_ref"])


def _son_maclar(cur, baslangic, bitis, oyuncular):
    """(oyuncu, lig) → (son maç tarihi, son maçtaki kulüp)."""

    cur.execute(
        """
        SELECT DISTINCT ON (player_id, competition_ref) player_id, competition_ref, date, club_id
        FROM core.match_player_stats
        WHERE player_id IS NOT NULL AND competition_ref IS NOT NULL AND minutes > 0 AND date BETWEEN %(b)s AND %(e)s
          AND (%(o)s::bigint[] IS NULL OR player_id = ANY(%(o)s))
        ORDER BY player_id, competition_ref, date DESC, match_id DESC;
        """,
        {"b": baslangic, "e": bitis, "o": oyuncular},
    )

    return {(p, l): (t, k) for p, l, t, k in cur.fetchall()}


def _isilar(cur, ligler, baslangic, bitis, oyuncular, istenen):
    """Oyuncu → ızgara ve dokunuşu olan maç sayısı; lig lig okunur."""

    heat, maclar = {}, {}

    for lig in ligler:
        cur.execute(
            """
            SELECT player_id, xs, ys FROM core.match_player_touches
            WHERE competition_ref = %(l)s AND player_id IS NOT NULL AND date BETWEEN %(b)s AND %(e)s
              AND (%(o)s::bigint[] IS NULL OR player_id = ANY(%(o)s));
            """,
            {"l": lig, "b": baslangic, "e": bitis, "o": oyuncular},
        )

        for oyuncu, xs, ys in cur:
            if oyuncu not in istenen or not xs:
                continue

            g = np.asarray(izgara(xs, ys), dtype=int)
            heat[oyuncu] = np.add(heat[oyuncu], g) if oyuncu in heat else g
            maclar[oyuncu] = maclar.get(oyuncu, 0) + 1

    return heat, maclar


def _yaz(cur, profiller):
    if not profiller:
        return

    def deger(p, k):
        v = p[k]
        return Json(v) if k in JSON_SUTUNLARI and v is not None else v

    execute_values(
        cur,
        f"INSERT INTO core.player_profile_12m ({', '.join(YAZ_SUTUNLARI)}) VALUES %s",
        [tuple(deger(p, k) for k in YAZ_SUTUNLARI) for p in profiller],
        page_size=2000,
    )


def ozetle(cur, oyuncular=None, bitis=None):
    """Son 12 ay profillerini baştan yazar; yazılan satır sayısı döner.

    oyuncular verilirse okuma ve silme yalnız onlarla sınırlı (testler için). bitis verilmezse en son maç tarihi."""

    if bitis is None:
        aralik = pencere(cur, oyuncular)

        if aralik is None:
            return 0

        baslangic, bitis = aralik
    else:
        baslangic = bitis - timedelta(days=PENCERE_GUN)

    if oyuncular is None:
        cur.execute("DELETE FROM core.player_profile_12m;")
    else:
        cur.execute("DELETE FROM core.player_profile_12m WHERE player_id = ANY(%s);", (oyuncular,))

    ligler = _ligler(cur, baslangic, bitis, oyuncular)
    parcalar = [t for t in (_lig_toplamlari(cur, l, baslangic, bitis, oyuncular) for l in ligler) if len(t)]

    if not parcalar:
        return 0

    lig_toplamlari = pd.concat(parcalar)
    oyuncu_toplamlari = toplam_birlestir(lig_toplamlari, "player_id")
    son_maclar = _son_maclar(cur, baslangic, bitis, oyuncular)
    heat, heat_maclari = _isilar(cur, ligler, baslangic, bitis, oyuncular, set(oyuncu_toplamlari.index))

    cur.execute("SELECT id, position FROM core.players WHERE id = ANY(%s);",
                ([int(o) for o in oyuncu_toplamlari.index],))
    mevki = {i: mevki_grubu(p) for i, p in cur.fetchall()}

    lig_satirlari = {}

    for (oyuncu, lig), satir in lig_toplamlari.iterrows():
        tarih, kulup = son_maclar.get((oyuncu, lig), (date.min, None))
        lig_satirlari.setdefault(oyuncu, []).append(
            {"competition_ref": lig, "minutes": float(satir["dakika"]), "matches": int(satir["mac"]),
             "son_tarih": tarih, "club_id": kulup})

    profiller = []

    for oyuncu, satir in oyuncu_toplamlari.iterrows():
        oyuncu = int(oyuncu)
        liglerim = sorted(lig_satirlari[oyuncu], key=lambda l: -l["minutes"])
        ana = ana_lig(liglerim)
        kulup = next(l["club_id"] for l in liglerim if l["competition_ref"] == ana)
        g = heat.get(oyuncu)

        profiller.append({
            "player_id": oyuncu, "window_start": baslangic, "window_end": bitis,
            "competition_ref": ana, "club_id": None if kulup is None else int(kulup),
            "position_group": mevki.get(oyuncu),
            "matches": int(satir["mac"]), "minutes": float(satir["dakika"]),
            "leagues": [{k: l[k] for k in ("competition_ref", "minutes", "matches")} for l in liglerim],
            "stats": oyuncu_istatistikleri(satir), "peer_count": None,
            "heat": None if g is None else [int(v) for v in g], "heat_matches": heat_maclari.get(oyuncu, 0),
            "zones": None if g is None else izgara_ozeti(g.tolist()),
        })

    yuzdelikleri_ekle(profiller, anahtar=lambda p: (p["competition_ref"], p["position_group"]))
    _yaz(cur, profiller)

    return len(profiller)


def calistir():
    with ingest_run("features", "profile_12m") as run:
        conn = get_connection()

        try:
            with conn.cursor() as cur:
                n = ozetle(cur)
            conn.commit()
        finally:
            conn.close()

        run.ok(n)
        print(f"{n:,} oyuncu 12 ay özeti yazıldı")


if __name__ == "__main__":
    calistir()
