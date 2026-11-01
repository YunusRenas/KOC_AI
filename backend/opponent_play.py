"""Rakip oyun yapısı (Aşama 8.7b): gerçek ortalama diziliş, oynanan bölgeler, kilit pasörler, zayıf halkalar.

Saf hesaplar: DataFrame/sözlük girer, JSON'a hazır sözlük çıkar. Veritabanı sorguları opponent_routes.py'de.
Koordinatlar: dokunuşlar 0-105 × 0-68 (iki takım da soldan sağa hücum, y=0 sol kenar);
muhtemel 11 yerleşimi 0-1 (x kendi kalesi → rakip kale, y sol → sağ).
"""

import numpy as np

import pandas as pd

from features.match_profile import EN_AZ_GRUP, ESIK_DAKIKA, SATIR, SUTUN, izgara, yuzdelik


SAHA_X = 105
SAHA_Y = 68
SAPMA_M = 10          # kâğıttaki yerden bu kadar metreden fazla kayan oyuncu not edilir
NOT_SAYISI = 3
EN_AZ_DOKUNUS = 30    # bundan az dokunuşla ortalama pozisyon gösterilmez
EN_AZ_DAKIKA = 180    # kilit pasör / zayıf halka adayı için son N maçta
ZAYIF_ESIK = 25       # sinyal yüzdeliği bu değer ya da altındaysa zayıf halka
LISTE = 5
KALECI_KAGIT_X = 0.2  # muhtemel 11'de kâğıt x'i bunun altındaki oyuncu kalecidir (gerçek veride 0.09-0.10)
# Zayıf halka sinyalleri: (anahtar, profildeki istatistik, kaynak, mevkiler). "percentile": profilin yüzdeliği
# (ters istatistiklerde zaten çevrilmiş); "pct": isabet yüzdesinin akran grubundaki yüzdeliği; "per_touch":
# 100 dokunuş başına değerin akran grubundaki ters yüzdeliği (topu çok taşıyan cezalanmasın).
# İkili zayıflığı yalnız savunma/orta sahada sömürülebilir (kullanıcı kararı 2026-11-01).
TUM_MEVKILER = frozenset({"DEF", "MID", "ATT"})
SINYALLER = [("dribbled_past", "dribbled_past", "percentile", TUM_MEVKILER),
             ("dispossessed", "dispossessed", "per_touch", TUM_MEVKILER),
             ("aerial_lost", "aerial_duels", "pct", frozenset({"DEF", "MID"})),
             ("ground_lost", "ground_duels", "pct", frozenset({"DEF", "MID"}))]


def dokunus_basina(stats, ad):
    """İstatistiğin 100 dokunuş başına değeri (90 dk değerlerinin oranı); dokunuş yoksa None."""

    deger, dokunus = (stats.get(ad) or {}).get("p90"), (stats.get("touches") or {}).get("p90")
    return None if deger is None or not dokunus else 100 * deger / dokunus


def _xi_kaleciler(xi):
    if not xi:
        return frozenset()
    return frozenset(o["player_ref"] for o in xi["players"] if o["x"] is not None and o["x"] < KALECI_KAGIT_X)


def _takim_noktalari(dokunuslar, takim_ref):
    """Takımın dokunuş satırları; boşsa None."""

    if dokunuslar is None or dokunuslar.empty:
        return None
    t = dokunuslar[dokunuslar.team_ref == takim_ref]
    return None if t.empty else t


def _yuzdeler(sayilar, anahtarlar):
    """Sayıları tam sayı yüzdeye çevirir; yuvarlama farkı en büyük dilime eklenir (toplam 100)."""

    toplam = sum(sayilar)
    if toplam == 0:
        return {k: 0 for k in anahtarlar}

    yuzde = [round(100 * s / toplam) for s in sayilar]
    yuzde[int(np.argmax(sayilar))] += 100 - sum(yuzde)

    return dict(zip(anahtarlar, yuzde))


def ortalama_dizilis(xi, dokunuslar, takim_ref):
    """Muhtemel 11'in kâğıttaki ve gerçek (dokunuş ortalaması) yerleri + en büyük sapma notları."""

    t = _takim_noktalari(dokunuslar, takim_ref)
    if not xi or t is None:
        return None

    noktalar = {ref: (np.concatenate([np.asarray(v, float) for v in g["xs"]]),
                      np.concatenate([np.asarray(v, float) for v in g["ys"]]))
                for ref, g in t.groupby("player_ref")}
    oyuncular, adaylar = [], []

    for o in xi["players"]:
        kagit = {"x": round(o["x"] * SAHA_X, 1), "y": round(o["y"] * SAHA_Y, 1)}
        xs, ys = noktalar.get(o["player_ref"], (np.array([]), np.array([])))
        gercek = None

        if len(xs) >= EN_AZ_DOKUNUS:
            gx, gy = float(xs.mean()), float(ys.mean())
            gercek = {"x": round(gx, 1), "y": round(gy, 1)}
            dx, dy = gx - o["x"] * SAHA_X, gy - o["y"] * SAHA_Y
            uzaklik = float(np.hypot(dx, dy))
            if uzaklik > SAPMA_M:
                if abs(dx) >= abs(dy):
                    tur, metre = ("forward" if dx > 0 else "back"), abs(dx)
                else:
                    tur, metre = ("right" if dy > 0 else "left"), abs(dy)
                adaylar.append((uzaklik, {"player_id": o["player_id"], "name": o["name"], "kind": tur,
                                          "meters": int(round(metre))}))

        oyuncular.append({"player_id": o["player_id"], "name": o["name"], "position": o["position"],
                          "paper": kagit, "real": gercek, "touches": int(len(xs))})

    adaylar.sort(key=lambda a: a[0], reverse=True)

    return {"formation": xi["formation"], "players": oyuncular, "notes": [n for _, n in adaylar[:NOT_SAYISI]]}


def izgara_ozeti(izgara):
    """Oyuncunun ısı haritası ızgarası (21 sütun x × 14 satır y, satır satır) → kanat ve üçte bir yüzdeleri.

    Şerit satır merkezinin y'sine göre (takımla aynı sınırlar: 68/3), üçte bir sütuna göre (35 m = 7 sütun).
    Boş ızgara → None.
    """

    if not izgara or not sum(izgara):
        return None

    dizi = np.asarray(izgara, dtype=float).reshape(SATIR, SUTUN)
    merkez_y = (np.arange(SATIR) + 0.5) * SAHA_Y / SATIR
    serit = np.digitize(merkez_y, [SAHA_Y / 3, 2 * SAHA_Y / 3])
    satir_toplami, sutun_toplami = dizi.sum(axis=1), dizi.sum(axis=0)
    ucte_bir = np.arange(SUTUN) // 7

    return {"lanes": _yuzdeler([float(satir_toplami[serit == i].sum()) for i in range(3)], ["left", "center", "right"]),
            "thirds": _yuzdeler([float(sutun_toplami[ucte_bir == i].sum()) for i in range(3)], ["own", "middle", "final"])}


def bolgeler(dokunuslar, takim_ref, kaleci_refler, xi=None):
    """Takımın dokunuş ısı ızgarası (maç başına) + kanat ve üçte bir yüzdeleri (kaleci hariç)."""

    t = _takim_noktalari(dokunuslar, takim_ref)
    if t is None:
        return None

    xs = np.concatenate([np.asarray(v, float) for v in t["xs"]])
    ys = np.concatenate([np.asarray(v, float) for v in t["ys"]])
    mac_sayisi = t.match_id.nunique()
    grid = [round(s / mac_sayisi, 1) for s in izgara(xs, ys)]

    kaleciler = frozenset(kaleci_refler) | _xi_kaleciler(xi)
    saha = t[~t.player_ref.isin(kaleciler)]
    sx = np.concatenate([np.asarray(v, float) for v in saha["xs"]]) if not saha.empty else np.array([])
    sy = np.concatenate([np.asarray(v, float) for v in saha["ys"]]) if not saha.empty else np.array([])

    serit = np.digitize(sy, [SAHA_Y / 3, 2 * SAHA_Y / 3])
    ucte_bir = np.digitize(sx, [35, 70])

    return {
        "grid": grid, "cols": SUTUN, "rows": SATIR,
        "lanes": _yuzdeler([int((serit == i).sum()) for i in range(3)], ["left", "center", "right"]),
        "thirds": _yuzdeler([int((ucte_bir == i).sum()) for i in range(3)], ["own", "middle", "final"]),
    }


def _takim_istatistigi(istatistik, takim_ref):
    if istatistik is None or istatistik.empty:
        return None
    t = istatistik[istatistik.team_ref == takim_ref]
    return None if t.empty else t


def _toplam(seri):
    """NaN'leri atlayarak toplam; hepsi boşsa None."""

    seri = pd.to_numeric(seri, errors="coerce")
    return None if seri.isna().all() else float(seri.sum())


def _p90(toplam, dakika):
    return None if toplam is None or not dakika else round(toplam / dakika * 90, 2)


def _oran(pay, payda):
    return None if pay is None or not payda else int(round(100 * pay / payda))


def _kaleci_mi(g, ref, xi_kalecileri):
    return ref in xi_kalecileri or g["is_goalkeeper"].fillna(False).astype(bool).any()


def _ad(g):
    adlar = g["name"].dropna()
    return adlar.iloc[0] if not adlar.empty else None


def kilit_pasorler(istatistik, takim_ref, haric=frozenset(), xi=None):
    """Son maçlarda >=180 dk oynayan saha oyuncularının pas üretimi; yaratılan pozisyona göre ilk 5.

    haric: kulüpten ayrılan / eksik oyuncuların ref'leri (listeye girmez, pasları takım toplamında kalır).
    Pas payı paydası: takımın, oyuncunun oynadığı maçlardaki pas toplamı.
    """

    t = _takim_istatistigi(istatistik, takim_ref)
    if t is None:
        return []

    xi_kalecileri = _xi_kaleciler(xi)
    satirlar = []

    for ref, g in t.groupby("player_ref"):
        dakika = float(pd.to_numeric(g["minutes"], errors="coerce").sum())
        if dakika < EN_AZ_DAKIKA or ref in haric or _kaleci_mi(g, ref, xi_kalecileri):
            continue

        kimlik = g["player_id"].dropna()
        pas = _toplam(g["passes_total"])
        takim_pas = _toplam(t.loc[t["match_id"].isin(g["match_id"].unique()), "passes_total"])
        satirlar.append({
            "player_id": int(kimlik.iloc[0]) if not kimlik.empty else None,
            "name": _ad(g),
            "minutes": int(round(dakika)),
            "chances_created": _p90(_toplam(g.chances_created), dakika),
            "passes_final_third": _p90(_toplam(g.passes_final_third), dakika),
            "xa": _p90(_toplam(g.xa), dakika),
            "pass_pct": _oran(_toplam(g.passes_ok), pas),
            "pass_share": _oran(pas, takim_pas),
        })

    def eksi_bir(v):
        return -1 if v is None else v

    satirlar.sort(key=lambda o: (eksi_bir(o["chances_created"]), eksi_bir(o["pass_share"]), o["minutes"]),
                  reverse=True)

    return satirlar[:LISTE]


def aday_oyuncular(xi, istatistik, takim_ref, haric=frozenset()):
    """Zayıf halka adayları: muhtemel 11 ∪ son maçlarda >=180 dk; kaleci, eşleşmeyen ve `haric` oyuncular hariç."""

    adaylar, gorulen = [], set()
    kaleciler = _xi_kaleciler(xi)

    def ekle(pid, ad):
        if pid is None or pd.isna(pid) or int(pid) in gorulen:
            return
        gorulen.add(int(pid))
        adaylar.append({"player_id": int(pid), "name": ad})

    for o in (xi or {}).get("players", []):
        if o["player_ref"] not in kaleciler and o["player_ref"] not in haric:
            ekle(o["player_id"], o["name"])

    t = _takim_istatistigi(istatistik, takim_ref)
    if t is not None:
        for ref, g in t.groupby("player_ref"):
            dakika = float(pd.to_numeric(g["minutes"], errors="coerce").sum())
            if dakika >= EN_AZ_DAKIKA and ref not in haric and not _kaleci_mi(g, ref, kaleciler):
                kimlik = g["player_id"].dropna()
                ekle(kimlik.iloc[0] if not kimlik.empty else None, _ad(g))

    return adaylar


def zayif_halkalar(adaylar, profiller, akran_pct):
    """Sezon yüzdeliklerinde en kötü %25'te sinyali olan oyuncular (en kötü sinyalleriyle), en çok 5."""

    sonuc = []

    for a in adaylar:
        p = profiller.get(a["player_id"])
        if not p or (p.get("minutes") or 0) < ESIK_DAKIKA or p.get("position_group") is None:
            continue

        akran = akran_pct.get((p["season"], p["competition_ref"], p["position_group"]), {})
        degerler = []

        for sinyal, ad, kaynak, mevkiler in SINYALLER:
            if p["position_group"] not in mevkiler:
                continue
            ist = (p.get("stats") or {}).get(ad) or {}
            if kaynak == "percentile":
                deger = ist.get("percentile")
            elif kaynak == "per_touch":
                oran = dokunus_basina(p.get("stats") or {}, ad)
                grup = [g for g in akran.get(f"{ad}_per_touch", []) if g is not None]
                deger = yuzdelik(oran, grup, ters=True) if oran is not None and len(grup) >= EN_AZ_GRUP else None
            else:
                grup = [g for g in akran.get(ad, []) if g is not None]
                deger = yuzdelik(ist["pct"], grup) if ist.get("pct") is not None and len(grup) >= EN_AZ_GRUP else None
            if deger is not None:
                degerler.append((deger, sinyal))

        if not degerler:
            continue
        en_kotu, sinyal = min(degerler, key=lambda d: d[0])
        if en_kotu <= ZAYIF_ESIK:
            sonuc.append({"player_id": a["player_id"], "name": a["name"], "position_group": p["position_group"],
                          "signal": sinyal, "percentile": int(en_kotu), "season_minutes": int(p["minutes"])})

    sonuc.sort(key=lambda z: (z["percentile"], -z["season_minutes"]))

    return sonuc[:LISTE]


def adlari_uygula(govde, adlar):
    """Kilit pasör / zayıf halka adlarını bizim kayıttaki adla değiştirir (FotMob 'Simsir' ↔ 'Şimşir')."""

    for liste in ("playmakers", "weak_links"):
        for o in govde.get(liste) or []:
            if o.get("player_id") in adlar:
                o["name"] = adlar[o["player_id"]]

    return govde


def oyun_yapisi(xi, istatistik, dokunuslar, profiller, akran_pct, takim_ref, istenen, haric=frozenset()):
    """API gövdesi (spec §5, "ok" hariç)."""

    t = _takim_istatistigi(istatistik, takim_ref)
    d = _takim_noktalari(dokunuslar, takim_ref) if t is not None else None
    kaleciler = frozenset(t.player_ref[t.is_goalkeeper.fillna(False).astype(bool)]) if t is not None else frozenset()

    return {
        "coverage": {"stats": t is not None, "touches": d is not None},
        "based_on": {"stats": int(t.match_id.nunique()) if t is not None else 0,
                     "touches": int(d.match_id.nunique()) if d is not None else 0, "requested": istenen},
        "average_shape": ortalama_dizilis(xi, d, takim_ref) if d is not None else None,
        "zones": bolgeler(d, takim_ref, kaleciler, xi=xi) if d is not None else None,
        "playmakers": kilit_pasorler(t, takim_ref, haric, xi) if t is not None else [],
        "weak_links": (zayif_halkalar(aday_oyuncular(xi, t, takim_ref, haric), profiller, akran_pct)
                       if t is not None else []),
    }
