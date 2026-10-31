"""Rakip oyun yapısı (Aşama 8.7b): gerçek ortalama diziliş, oynanan bölgeler, kilit pasörler, zayıf halkalar.

Saf hesaplar: DataFrame/sözlük girer, JSON'a hazır sözlük çıkar. Veritabanı sorguları opponent_routes.py'de.
Koordinatlar: dokunuşlar 0-105 × 0-68 (iki takım da soldan sağa hücum, y=0 sol kenar);
muhtemel 11 yerleşimi 0-1 (x kendi kalesi → rakip kale, y sol → sağ).
"""

import numpy as np

from features.match_profile import SATIR, SUTUN, izgara


SAHA_X = 105
SAHA_Y = 68
SAPMA_M = 10          # kâğıttaki yerden bu kadar metreden fazla kayan oyuncu not edilir
NOT_SAYISI = 3
EN_AZ_DOKUNUS = 30    # bundan az dokunuşla ortalama pozisyon gösterilmez
EN_AZ_DAKIKA = 180    # kilit pasör / zayıf halka adayı için son N maçta
ZAYIF_ESIK = 25       # sinyal yüzdeliği bu değer ya da altındaysa zayıf halka
LISTE = 5
KALECI_KAGIT_X = 0.2  # muhtemel 11'de kâğıt x'i bunun altındaki oyuncu kalecidir (gerçek veride 0.09-0.10)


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
