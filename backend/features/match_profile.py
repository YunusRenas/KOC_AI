"""Oyuncu × sezon × lig maç profili: 90 dk değerleri, yüzdelikler, ısı ızgarası, ortalama pozisyon.

Kullanım:  python -m features.match_profile

Girdi:  core.match_player_stats, core.match_player_touches, core.players.position
Çıktı:  core.player_match_profile (her ligin en yeni iki sezonu için baştan yazılır)
"""

from datetime import date

import numpy as np
import pandas as pd
from psycopg2.extras import Json, execute_values

from db import get_connection
from ingest.fotmob.oyuncu_mac import KESIRLI
from ingest.runs import ingest_run


ESIK_DAKIKA = 450
EN_AZ_GRUP = 5
SUTUN, SATIR = 21, 14
SAHA_X, SAHA_Y = 105.0, 68.0
TERS = {"dispossessed", "dribbled_past", "fouls", "goals_conceded"}
PROFIL_ISTATISTIKLERI = [
    "passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa", "touches",
    "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed", "tackles", "interceptions",
    "recoveries", "clearances", "blocks", "dribbled_past", "duels_won", "ground_duels", "aerial_duels",
    "was_fouled", "fouls", "saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims",
    "sweeper_actions", "punches",
    "distance", "running_distance", "sprint_distance", "sprints",
]
# Toplanmayan, dönemin en büyüğü alınan istatistikler (90 dk değeri yok; stats[ad] = {"value": en büyük, ...})
EN_BUYUK = ["top_speed"]
# Koşu istatistikleri: yalnız koşu verisi olan dakikalarla anlamlı (lig değiştiren oyuncu, uzatma dakikası girişi)
FIZIKSEL_P90 = ["distance", "running_distance", "sprint_distance", "sprints"]
FIZIKSEL = set(FIZIKSEL_P90) | set(EN_BUYUK)
KOSU_MAC_EN_AZ = 15        # bundan kısa girişler koşu hesabına girmez (1 dakikada 1,6 km = 90 dk'da 144 km)
KOSU_EN_AZ_DAKIKA = 270    # koşu verisi bundan azsa 90 dk değeri verilmez
SEZON_SAYISI = 2
SON_MAC_SAYISI = 5

MEVKI = {"Goalkeeper": "GK", "Defender": "DEF", "Midfield": "MID", "Attack": "ATT"}


def mevki_grubu(position):
    return MEVKI.get(position)


def p90(toplam, dakika):
    if dakika is None or dakika <= 0 or toplam is None:
        return None

    return round(float(toplam) / float(dakika) * 90, 2)


def yuzdelik(deger, grup, ters=False):
    """Grup içindeki yüzdelik sırası: (küçük + 0,5 × eşit) / n × 100. ters=True: düşük olan iyi."""

    isaret = -1 if ters else 1
    d = isaret * deger
    kucuk = sum(1 for g in grup if isaret * g < d)
    esit = sum(1 for g in grup if isaret * g == d)

    return round(100 * (kucuk + 0.5 * esit) / len(grup))


def izgara(xs, ys):
    """Noktaları 21×14 hücreye sayar (satır satır, 294 değer); saha dışı noktalar kenara kırpılır."""

    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    sutun = np.clip((x / 5).astype(int), 0, SUTUN - 1)
    satir = np.clip((y / (SAHA_Y / SATIR)).astype(int), 0, SATIR - 1)

    return np.bincount(satir * SUTUN + sutun, minlength=SUTUN * SATIR).astype(int).tolist()


def ortalama(xs, ys):
    if len(xs) == 0:
        return None

    return {"x": round(float(np.mean(xs)), 1), "y": round(float(np.mean(ys)), 1)}


def _sutunlar(ad):
    return (f"{ad}_ok", f"{ad}_total") if ad in KESIRLI else (ad,)


def tum_sutunlar():
    return [c for ad in PROFIL_ISTATISTIKLERI for c in _sutunlar(ad)] + EN_BUYUK


def _oku(cur, sorgu, parametre):
    cur.execute(sorgu, parametre)

    return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])


def _sezonlar(cur, lig):
    """Ligin ham tablolarındaki en yeni SEZON_SAYISI sezon."""

    cur.execute(
        """
        SELECT season FROM (
            SELECT season FROM core.match_player_stats WHERE competition_ref = %(lig)s
            UNION
            SELECT season FROM core.match_player_touches WHERE competition_ref = %(lig)s
        ) s WHERE season IS NOT NULL ORDER BY season DESC LIMIT %(n)s;
        """,
        {"lig": lig, "n": SEZON_SAYISI},
    )

    return [r[0] for r in cur.fetchall()]


def istatistik_toplamlari(stats, anahtar=("player_id", "season", "competition_ref")):
    """anahtar (varsayılan oyuncu, sezon, lig) başına maç/dakika ve her istatistiğin toplamı + yalnız dolu maçların dakikası."""

    df = stats[stats.minutes.fillna(0) > 0].copy()
    kisa = df.minutes < KOSU_MAC_EN_AZ
    for c in FIZIKSEL:
        df[c] = df[c].where(~kisa)
    yeni = {}
    cols = {"mac": ("match_id", "size"), "dakika": ("minutes", "sum")}

    for ad in PROFIL_ISTATISTIKLERI:
        ana = _sutunlar(ad)[0]                    # kesirlilerde isabet sütunu: boşluk kuralı onun üstünden
        dolu = df[ana].notna()
        yeni[f"{ad}__dak"] = df.minutes.where(dolu, 0.0)
        yeni[f"{ad}__var"] = dolu.astype(int)
        cols[f"{ad}__dak"] = (f"{ad}__dak", "sum")
        cols[f"{ad}__var"] = (f"{ad}__var", "sum")

        if ad in KESIRLI:
            # Yüzde yalnız toplamı da dolu olan maçlardan: boş toplam isabeti paydasız bırakıp %100'ü aştırmasın
            yeni[f"{ad}__okd"] = df[_sutunlar(ad)[0]].where(df[_sutunlar(ad)[1]].notna())
            cols[f"{ad}__okd"] = (f"{ad}__okd", "sum")

        for c in _sutunlar(ad):
            cols[c] = (c, "sum")

    for ad in EN_BUYUK:
        yeni[f"{ad}__var"] = df[ad].notna().astype(int)
        yeni[f"{ad}__dak"] = df.minutes.where(df[ad].notna(), 0.0)
        cols[f"{ad}__var"] = (f"{ad}__var", "sum")
        cols[f"{ad}__dak"] = (f"{ad}__dak", "sum")
        cols[ad] = (ad, "max")

    df = df.assign(**yeni)

    return df.groupby(list(anahtar)).agg(**cols)


def toplam_birlestir(toplamlar, seviye):
    """Lig toplamlarını oyuncu başına birleştirir: en büyük alınanlar max, diğerleri toplam."""

    return toplamlar.groupby(level=seviye).agg({c: ("max" if c in EN_BUYUK else "sum") for c in toplamlar.columns})


def oyuncu_istatistikleri(toplam):
    """Toplam satırı → {anahtar: {p90, pct, percentile: None}}; yüzdelik sonra doldurulur."""

    sonuc = {}

    for ad in PROFIL_ISTATISTIKLERI:
        if toplam is None or toplam[f"{ad}__var"] == 0:
            sonuc[ad] = {"p90": None, "pct": None, "percentile": None}
            continue

        sutunlar = _sutunlar(ad)
        pct = None

        if ad in KESIRLI and toplam[sutunlar[1]] > 0:
            pct = int(round(toplam[f"{ad}__okd"] / toplam[sutunlar[1]] * 100))

        deger = p90(toplam[sutunlar[0]], toplam[f"{ad}__dak"])
        if ad in FIZIKSEL:
            veri_dk = float(toplam[f"{ad}__dak"])
            sonuc[ad] = {"p90": deger if veri_dk >= KOSU_EN_AZ_DAKIKA else None, "pct": None, "percentile": None,
                         "minutes": round(veri_dk)}
            continue
        sonuc[ad] = {"p90": deger, "pct": pct, "percentile": None}

    for ad in EN_BUYUK:
        var = toplam is not None and toplam[f"{ad}__var"] > 0
        sonuc[ad] = {"p90": None, "value": round(float(toplam[ad]), 1) if var else None, "pct": None, "percentile": None,
                     "minutes": round(float(toplam[f"{ad}__dak"])) if var else 0}

    return sonuc


def yuzdelikleri_ekle(profiller, anahtar=None):
    """anahtar (varsayılan: sezon, lig, mevki grubu) aynı olanlar arasında ≥ESIK_DAKIKA oynayanlar arasında yüzdelik ve peer_count."""

    gruplar = {}
    uyelik = {}

    for p in profiller:
        if p["position_group"] is None:
            continue

        grup_anahtari = anahtar(p) if anahtar else (p["season"], p["competition_ref"], p["position_group"])
        uyelik.setdefault(grup_anahtari, []).append(p)

        if p["minutes"] >= ESIK_DAKIKA:
            gruplar.setdefault(grup_anahtari, []).append(p)

    for grup_anahtari, tum in uyelik.items():
        for p in tum:
            p["peer_count"] = len(gruplar.get(grup_anahtari, []))

    for grup_anahtari, tum in uyelik.items():
        for ad in PROFIL_ISTATISTIKLERI + EN_BUYUK:
            alan = "value" if ad in EN_BUYUK else "p90"
            # Koşuda grup koşu verisi olan dakikayla seçilir (toplam dakika başka ligden de gelebilir)
            uyeler = [p for p in tum if (p["stats"][ad].get("minutes") or 0) >= ESIK_DAKIKA] if ad in FIZIKSEL                 else gruplar.get(grup_anahtari, [])
            degerler = [(p, p["stats"][ad][alan]) for p in uyeler if p["stats"][ad][alan] is not None]

            if len(degerler) < EN_AZ_GRUP:
                continue

            grup = [d for _, d in degerler]

            for p, d in degerler:
                p["stats"][ad]["percentile"] = yuzdelik(d, grup, ters=ad in TERS)


def _isi(noktalar):
    """Bir oyuncunun (sezon, lig) maç noktaları [(tarih, mac, xs, ys)] → ızgaralar, ortalamalar, maç sayıları."""

    dolu = sorted((n for n in noktalar if len(n[2]) > 0), key=lambda n: (n[0] is not None and not pd.isna(n[0]), n[0] if n[0] is not None and not pd.isna(n[0]) else date.min, n[1]))
    son = dolu[-SON_MAC_SAYISI:]

    def birlestir(maclar):
        if not maclar:
            return None, None

        xs = np.concatenate([np.asarray(n[2], dtype=float) for n in maclar])
        ys = np.concatenate([np.asarray(n[3], dtype=float) for n in maclar])

        return izgara(xs, ys), ortalama(xs, ys)

    heat_sezon, avg_sezon = birlestir(dolu)
    heat_son, avg_son = birlestir(son)

    return {"heat_season": heat_sezon, "heat_last5": heat_son, "avg_season": avg_sezon, "avg_last5": avg_son,
            "heat_matches_season": len(dolu), "heat_matches_last5": len(son)}


def _lig_profilleri(cur, lig, sezonlar):
    sutunlar = ", ".join(f"s.{c}" for c in tum_sutunlar())
    stats = _oku(
        cur,
        f"""
        SELECT s.player_id, s.club_id, s.season, s.competition_ref, s.match_id, s.date, s.minutes, {sutunlar}
        FROM core.match_player_stats s
        WHERE s.competition_ref = %s AND s.season = ANY(%s) AND s.player_id IS NOT NULL;
        """,
        (lig, sezonlar),
    )
    dokunus = _oku(
        cur,
        """
        SELECT player_id, club_id, season, competition_ref, match_id, date, xs, ys
        FROM core.match_player_touches
        WHERE competition_ref = %s AND season = ANY(%s) AND player_id IS NOT NULL;
        """,
        (lig, sezonlar),
    )

    oyuncular = sorted(set(stats.player_id) | set(dokunus.player_id))
    mevki = {}

    if oyuncular:
        cur.execute("SELECT id, position FROM core.players WHERE id = ANY(%s);", ([int(o) for o in oyuncular],))
        mevki = {i: mevki_grubu(p) for i, p in cur.fetchall()}

    toplamlar = istatistik_toplamlari(stats)
    kulup = {}

    for df in (dokunus, stats):               # istatistik satırı sonra gelir → o kulüp kazanır
        for r in df.sort_values(["date", "match_id"], na_position="first").itertuples():
            if not pd.isna(r.club_id):
                kulup[(int(r.player_id), int(r.season))] = int(r.club_id)

    noktalar = {}

    for r in dokunus.itertuples():
        noktalar.setdefault((int(r.player_id), int(r.season)), []).append((r.date, r.match_id, r.xs, r.ys))

    toplam_sozlugu = {(int(p), int(s)): satir for (p, s, _), satir in toplamlar.iterrows()}
    profiller = []

    for oyuncu, sezon in sorted(set(noktalar) | set(toplam_sozlugu)):
        satir = toplam_sozlugu.get((oyuncu, sezon))
        profiller.append({
            "player_id": oyuncu, "season": sezon, "competition_ref": lig,
            "club_id": kulup.get((oyuncu, sezon)), "position_group": mevki.get(oyuncu),
            "matches": 0 if satir is None else int(satir["mac"]),
            "minutes": 0.0 if satir is None else float(satir["dakika"]),
            "stats": oyuncu_istatistikleri(satir), "peer_count": None,
            **_isi(noktalar.get((oyuncu, sezon), [])),
        })

    return profiller


YAZ_SUTUNLARI = ["player_id", "season", "competition_ref", "club_id", "position_group", "matches", "minutes",
                 "stats", "peer_count", "heat_season", "heat_last5", "avg_season", "avg_last5",
                 "heat_matches_season", "heat_matches_last5"]
JSON_SUTUNLARI = {"stats", "avg_season", "avg_last5"}


def _yaz(cur, profiller):
    if not profiller:
        return

    def deger(p, k):
        v = p[k]
        return Json(v) if k in JSON_SUTUNLARI and v is not None else v

    execute_values(
        cur,
        f"INSERT INTO core.player_match_profile ({', '.join(YAZ_SUTUNLARI)}) VALUES %s",
        [tuple(deger(p, k) for k in YAZ_SUTUNLARI) for p in profiller],
        page_size=2000,
    )


def ozetle(cur, ligler=None):
    """Her ligin en yeni iki sezonu için profil satırlarını baştan yazar; yazılan satır sayısı döner.

    ligler verilirse yalnız o yarışmaların satırları silinip yazılır (testler için)."""

    if ligler is None:
        cur.execute("""
            SELECT competition_ref FROM core.match_player_stats WHERE competition_ref IS NOT NULL
            UNION SELECT competition_ref FROM core.match_player_touches WHERE competition_ref IS NOT NULL;
        """)
        ligler_ = sorted(r[0] for r in cur.fetchall())
        cur.execute("DELETE FROM core.player_match_profile;")
    else:
        ligler_ = sorted(set(ligler))
        cur.execute("DELETE FROM core.player_match_profile WHERE competition_ref = ANY(%s);", (ligler_,))

    toplam = 0

    for lig in ligler_:
        sezonlar = _sezonlar(cur, lig)

        if not sezonlar:
            continue

        profiller = _lig_profilleri(cur, lig, sezonlar)
        yuzdelikleri_ekle(profiller)
        _yaz(cur, profiller)
        toplam += len(profiller)

    return toplam


def calistir():
    with ingest_run("features", "match_profile") as run:
        conn = get_connection()

        try:
            with conn.cursor() as cur:
                n = ozetle(cur)
            conn.commit()
        finally:
            conn.close()

        run.ok(n)
        print(f"{n:,} oyuncu-sezon-lig özeti yazıldı")


if __name__ == "__main__":
    calistir()
