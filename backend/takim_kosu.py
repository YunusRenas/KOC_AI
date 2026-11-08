"""Takım koşusu: maç başı toplam mesafe, sprint, lig sırası ve son 5 maç (istek anında, core.match_player_stats).

Takımın maç koşusu = o maçta oyuncularının mesafe toplamı. Yalnız koşu verisi olan maçlar sayılır:
verisiz maç (ya da oynamayan yedek) ortalamayı düşürmez. Veri şimdilik yalnız Premier Lig'de.
"""

from datetime import date

from players_v2_routes import competition_name, sezon_etiketi


KOSU_LIGLERI = {"ENG1"}  # koşu verisi olan ligler (FotMob maç sayfası; 2026-11 itibarıyla yalnız Premier Lig)
EN_AZ_MAC = 5          # bu sezon daha az verili maç varsa geçen sezona düşülür
SON_MAC = 5


def mac_toplamlari(satirlar):
    """[(match_id, date, season, competition_ref, team_ref, distance, sprints, sprint_distance)] → maç × takım toplamları.

    Mesafesi boş oyuncu toplama girmez; takımında hiç mesafe olmayan maç × takım listede yok."""

    toplam = {}

    for mac, tarih, sezon, lig, takim, mesafe, sprint, sprint_m in satirlar:
        if mesafe is None:
            continue

        t = toplam.setdefault((mac, takim), {"match_id": mac, "date": tarih, "season": sezon, "competition_ref": lig,
                                              "team_ref": takim, "distance": 0.0, "sprints": 0.0, "sprint_distance": 0.0})
        t["distance"] += float(mesafe)
        t["sprints"] += float(sprint or 0)
        t["sprint_distance"] += float(sprint_m or 0)

    return list(toplam.values())


def _lig_maclari(cur, lig, sezon):
    cur.execute(
        "SELECT match_id, date, season, competition_ref, team_ref, distance, sprints, sprint_distance "
        "FROM core.match_player_stats WHERE source = 'fotmob' AND competition_ref = %s AND season = %s "
        "AND distance IS NOT NULL AND team_ref IS NOT NULL;",
        (lig, sezon),
    )
    return mac_toplamlari(cur.fetchall())


def _ortalamalar(maclar):
    takimlar = {}

    for m in maclar:
        takimlar.setdefault(m["team_ref"], []).append(m)

    sonuc = []

    for takim, liste in takimlar.items():
        n = len(liste)
        sonuc.append({
            "_ham": sum(m["distance"] for m in liste) / n,
            "team_ref": takim, "matches": n,
            "km_per_match": round(sum(m["distance"] for m in liste) / n / 1000, 1),
            "sprints_per_match": round(sum(m["sprints"] for m in liste) / n, 1),
            "sprint_km_per_match": round(sum(m["sprint_distance"] for m in liste) / n / 1000, 2),
        })

    return [{k: v for k, v in t.items() if k != "_ham"} for t in sorted(sonuc, key=lambda t: -t["_ham"])]


def _kulupler_ve_adlar(cur, takim_refleri, lig, sezon):
    fm = [int(r.split(":", 1)[1]) for r in takim_refleri if r.startswith("fm:")]
    cur.execute("SELECT fotmob_id, id FROM core.clubs WHERE fotmob_id = ANY(%s);", (fm,))
    kulup = {f"fm:{f}": i for f, i in cur.fetchall()}
    cur.execute(
        "SELECT DISTINCT ON (team_ref) team_ref, team_name FROM core.team_matches "
        "WHERE source = 'fotmob' AND competition_ref = %s AND season = %s AND team_ref = ANY(%s) "
        "ORDER BY team_ref, date DESC;",
        (lig, sezon, list(takim_refleri)),
    )
    return kulup, dict(cur.fetchall())


def _siralama(cur, maclar, lig, sezon):
    liste = _ortalamalar(maclar)
    kulup, ad = _kulupler_ve_adlar(cur, [t["team_ref"] for t in liste], lig, sezon)

    return [{"club_id": kulup.get(t["team_ref"]), "name": ad.get(t["team_ref"]), **t} for t in liste]


def lig_siralamasi(cur, lig, sezon):
    """Ligin sezonundaki takımlar, maç başı koşuya göre büyükten küçüğe."""

    return _siralama(cur, _lig_maclari(cur, lig, sezon), lig, sezon)


def _sezon_sec(satirlar):
    """[(lig, sezon, verili maç)] sezona göre yeniden eskiye → (lig, sezon). En yeni sezonda EN_AZ_MAC'tan az maç varsa bir öncekisi."""

    if not satirlar:
        return None

    lig, sezon, n = satirlar[0]

    if n < EN_AZ_MAC:
        onceki = next((s for s in satirlar if s[1] < sezon), None)
        if onceki is not None:
            return onceki[0], onceki[1]

    return lig, sezon


def lig_sezonu(cur, lig):
    """Lig sıralamasında kullanılacak sezon: en yeni verili sezon; o sezonda hiçbir takım EN_AZ_MAC verili maça
    ulaşmadıysa (sezon başı) bir önceki sezon. Veri yoksa None."""

    cur.execute(
        "SELECT season, max(n) FROM (SELECT season, team_ref, count(DISTINCT match_id) AS n FROM core.match_player_stats "
        "WHERE source = 'fotmob' AND competition_ref = %s AND distance IS NOT NULL AND team_ref IS NOT NULL GROUP BY 1, 2) t "
        "GROUP BY season ORDER BY season DESC;",
        (lig,),
    )
    secim = _sezon_sec([(lig, sezon, n) for sezon, n in cur.fetchall()])
    return None if secim is None else secim[1]


def takim_kosu(cur, club_id):
    """Kulübün maç başı koşusu, lig sırası ve son 5 maçı (biz / rakip km). Koşu verisi yoksa None."""

    cur.execute("SELECT fotmob_id, competition_key FROM core.clubs WHERE id = %s;", (club_id,))
    satir = cur.fetchone()

    if satir is None or satir[0] is None:
        return None

    takim, guncel_lig = f"fm:{satir[0]}", satir[1]
    cur.execute(
        "SELECT competition_ref, season, count(DISTINCT match_id) FROM core.match_player_stats "
        "WHERE source = 'fotmob' AND team_ref = %s AND distance IS NOT NULL "
        "AND competition_ref IS NOT NULL AND season IS NOT NULL "
        "GROUP BY 1, 2 ORDER BY season DESC, 3 DESC;",
        (takim,),
    )
    secim = _sezon_sec(cur.fetchall())

    if secim is None:
        return None

    lig, sezon = secim
    if guncel_lig and guncel_lig != lig:        # küme düştü / lig değiştirdi: eski ligin sırası bugünkü lig sanılmasın
        return None
    maclar = _lig_maclari(cur, lig, sezon)
    siralama = _siralama(cur, maclar, lig, sezon)
    bulunan = next(((i, t) for i, t in enumerate(siralama, 1) if t["team_ref"] == takim), None)
    if bulunan is None:
        return None
    sira, kendi = bulunan

    benim = sorted((m for m in maclar if m["team_ref"] == takim), key=lambda m: (m["date"] or date.min, m["match_id"]), reverse=True)[:SON_MAC]
    rakip_km = {(m["match_id"], m["team_ref"]): m["distance"] for m in maclar}
    cur.execute(
        "SELECT match_id, opponent_ref, opponent_name FROM core.team_matches "
        "WHERE source = 'fotmob' AND team_ref = %s AND match_id = ANY(%s);",
        (takim, [m["match_id"] for m in benim]),
    )
    rakip = {mac: (ref, ad) for mac, ref, ad in cur.fetchall()}
    son5 = []

    for m in benim:
        ref, ad = rakip.get(m["match_id"], (None, None))
        km = rakip_km.get((m["match_id"], ref))
        son5.append({"date": str(m["date"]), "opponent": ad, "km": round(m["distance"] / 1000, 1),
                     "opponent_km": None if km is None else round(km / 1000, 1)})

    return {
        "season": sezon, "season_label": sezon_etiketi(sezon, lig), "competition_ref": lig,
        "competition_name": competition_name(lig),
        "matches": kendi["matches"], "km_per_match": kendi["km_per_match"],
        "sprints_per_match": kendi["sprints_per_match"], "sprint_km_per_match": kendi["sprint_km_per_match"],
        "rank": sira, "league_teams": len(siralama), "last5": son5,
    }
