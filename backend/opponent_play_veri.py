"""Rakip oyun yapısının veritabanı katmanı (8.7b; 8.7c'de ortak modül).

Rakip sayfası (/opponent/{id}/play), taktik motoru (taktik.veri) ve asistan aynı fonksiyonu çağırır:
üçü her zaman aynı sayıyı gösterir. Saf hesaplar opponent_play.py'de.
"""

import pandas as pd

from features.match_profile import ESIK_DAKIKA
from opponent_play import aday_oyuncular, adlari_uygula, dokunus_basina, oyun_yapisi


def takim_analizi(conn, club_id, last):
    """opponent_routes.takim_analizi (rota modülü bu modülü içe aktardığı için geç içe aktarılır)."""

    from opponent_routes import takim_analizi as hesapla

    return hesapla(conn, club_id, last)


def _df(cur, sorgu, parametreler):
    cur.execute(sorgu, parametreler)
    satirlar = cur.fetchall()
    return pd.DataFrame(satirlar, columns=[d.name for d in cur.description])


ISTATISTIK_SORGU_SUTUNLARI = ("match_id, team_ref, player_ref, player_id, name, is_goalkeeper, minutes, chances_created, "
                              "passes_final_third, xa, passes_ok, passes_total")


def _profiller(cur, oyuncu_idleri, lig):
    """Adayların şu anki kulüp ligindeki bu sezon profil satırları + mevki gruplarının isabet yüzdesi dağılımı."""

    if not oyuncu_idleri or not lig:
        return {}, {}

    cur.execute("SELECT max(season) FROM core.player_match_profile WHERE competition_ref = %s;", (lig,))
    sezon = cur.fetchone()[0]
    if sezon is None:
        return {}, {}

    cur.execute(
        "SELECT player_id, season, competition_ref, position_group, minutes, stats FROM core.player_match_profile "
        "WHERE player_id = ANY(%s) AND competition_ref = %s AND season = %s;",
        (oyuncu_idleri, lig, sezon),
    )
    profiller = {r[0]: {"season": r[1], "competition_ref": r[2], "position_group": r[3], "minutes": r[4],
                        "stats": r[5]} for r in cur.fetchall()}

    cur.execute(
        "SELECT position_group, (stats->'aerial_duels'->>'pct')::real, (stats->'ground_duels'->>'pct')::real, stats "
        "FROM core.player_match_profile WHERE competition_ref = %s AND season = %s AND minutes >= %s "
        "AND position_group IS NOT NULL;",
        (lig, sezon, ESIK_DAKIKA),
    )
    akran = {}
    for grup, hava, yer, stats in cur.fetchall():
        d = akran.setdefault((sezon, lig, grup), {"aerial_duels": [], "ground_duels": [], "dispossessed_per_touch": []})
        if hava is not None:
            d["aerial_duels"].append(hava)
        if yer is not None:
            d["ground_duels"].append(yer)
        kayip = dokunus_basina(stats or {}, "dispossessed")
        if kayip is not None:
            d["dispossessed_per_touch"].append(kayip)

    return profiller, akran


def oyun_verisi(conn, club_id, last, analiz=None):
    """Rakip oyun yapısı (8.7b): son `last` maçın FotMob istatistik + dokunuşlarından dört bölüm.

    analiz: aynı kulüp ve `last` için `takim_analizi` sonucu verilirse yeniden hesaplanmaz (taktik motoru).
    """

    t = analiz if analiz is not None else takim_analizi(conn, club_id, last)
    maclar = t["frames"][0]
    xi = t["analysis"]["probable_xi"] if t["analysis"] else None
    fm = maclar[maclar.source == "fotmob"] if not maclar.empty else maclar
    bos = pd.DataFrame()

    if fm.empty:
        return oyun_yapisi(xi, bos, bos, {}, {}, None, last)

    takim_ref = fm.team_ref.iloc[0]
    kimlikler = [int(m) for m in fm.match_id]

    with conn.cursor() as cur:
        istatistik = _df(
            cur,
            f"SELECT {ISTATISTIK_SORGU_SUTUNLARI} FROM core.match_player_stats "
            "WHERE source = 'fotmob' AND match_id = ANY(%s) AND team_ref = %s;",
            (kimlikler, takim_ref),
        )
        dokunuslar = _df(
            cur,
            "SELECT match_id, team_ref, player_ref, xs, ys FROM core.match_player_touches "
            "WHERE source = 'fotmob' AND match_id = ANY(%s) AND team_ref = %s;",
            (kimlikler, takim_ref),
        )
        haric = set(t["excluded_refs"])
        if not istatistik.empty:
            # Kulüpten ayrılanlar ve eksikler (sakat/cezalı) kilit pasör / zayıf halka listelerine girmez
            kimlikler_ = [int(x) for x in istatistik.player_id.dropna().unique()]
            cur.execute(
                "SELECT id FROM core.players WHERE id = ANY(%s) AND current_club_id IS DISTINCT FROM %s;",
                (kimlikler_, club_id),
            )
            disarida = {r[0] for r in cur.fetchall()} | {e["player_id"] for e in t["unavailable"] if e["player_id"]}
            haric |= {ref for ref, pid in zip(istatistik.player_ref, istatistik.player_id)
                      if pd.notna(pid) and int(pid) in disarida}
        haric = frozenset(haric)
        adaylar = aday_oyuncular(xi, istatistik, takim_ref, haric) if not istatistik.empty else []
        profiller, akran = _profiller(cur, [a["player_id"] for a in adaylar], t["club"].get("competition_key"))
        govde = oyun_yapisi(xi, istatistik, dokunuslar, profiller, akran, takim_ref, last, haric)

        # Adlar bizim kayıttan: FotMob yazımı ('Simsir') ile muhtemel 11 adı ('Şimşir') karışmasın
        kimlikler_ = [o["player_id"] for k in ("playmakers", "weak_links") for o in govde[k] if o["player_id"]]
        cur.execute("SELECT id, name FROM core.players WHERE id = ANY(%s);", (kimlikler_,))
        return adlari_uygula(govde, dict(cur.fetchall()))
