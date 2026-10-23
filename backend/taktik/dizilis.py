"""Kadroya göre diziliş önerisi: her dizilişin yuvalarına kadronun en uygun oyuncularını yerleştirir.

Yuva uyumu = pozisyon uyumu × (0,6 · kalite + 0,4 · özellik uyumu)
  pozisyon uyumu: kendi pozisyonu 1,0 · yakın pozisyon 0,6 · uzak 0,2 · kaleci ↔ saha oyuncusu 0
  kalite: son sezon reyting yüzdeliği; yoksa kadro içi piyasa değeri sırası (0-1)
  özellik uyumu: yuvanın istediği istatistiklerde oyuncunun yüzdelik ortalaması (veri yoksa 0,5)
Yerleşim: toplam uyumu en yüksek eşleşme (Macar algoritması). Diziliş puanı = yuva uyumlarının ortalaması
+ rakibe göre tetiklenen dizilis.yaml kurallarının etkisi.
"""

from pathlib import Path

import numpy as np
import yaml
from scipy.optimize import linear_sum_assignment


KALIP_DOSYASI = Path(__file__).parent / "dizilis_kaliplari.yaml"
ZAYIF_ESIK = 0.45
KENDI, YAKIN, UZAK = 1.0, 0.6, 0.2

GRUP = {"Goalkeeper": "Goalkeeper", "Centre-Back": "Defender", "Right-Back": "Defender", "Left-Back": "Defender",
        "Defender": "Defender", "Defensive Midfield": "Midfield", "Central Midfield": "Midfield",
        "Attacking Midfield": "Midfield", "Right Midfield": "Midfield", "Left Midfield": "Midfield",
        "Midfielder": "Midfield", "Right Winger": "Attack", "Left Winger": "Attack", "Centre-Forward": "Attack",
        "Second Striker": "Attack", "Striker": "Attack"}

YAKIN_POZISYON = {
    "Centre-Back": {"Right-Back", "Left-Back", "Defensive Midfield"},
    "Right-Back": {"Right Midfield", "Centre-Back", "Right Winger"},
    "Left-Back": {"Left Midfield", "Centre-Back", "Left Winger"},
    "Defensive Midfield": {"Central Midfield", "Centre-Back"},
    "Central Midfield": {"Defensive Midfield", "Attacking Midfield", "Right Midfield", "Left Midfield"},
    "Attacking Midfield": {"Central Midfield", "Second Striker", "Right Winger", "Left Winger"},
    "Right Midfield": {"Right Winger", "Right-Back", "Central Midfield"},
    "Left Midfield": {"Left Winger", "Left-Back", "Central Midfield"},
    "Right Winger": {"Right Midfield", "Left Winger", "Attacking Midfield", "Centre-Forward"},
    "Left Winger": {"Left Midfield", "Right Winger", "Attacking Midfield", "Centre-Forward"},
    "Centre-Forward": {"Second Striker", "Right Winger", "Left Winger"},
    "Second Striker": {"Centre-Forward", "Attacking Midfield"},
    "Goalkeeper": set(),
}

# Yuva kodlarının İngilizce karşılıkları (sondaki sıra numarası korunur: STP1 → CB1)
KOD_EN = {"KL": "GK", "SĞB": "RB", "STP": "CB", "SLB": "LB", "SĞKB": "RWB", "SLKB": "LWB", "ÖL": "DM", "MO": "CM",
          "SĞO": "RM", "SLO": "LM", "ON": "AM", "SĞK": "RW", "SLK": "LW", "FV": "ST", "SF": "CF"}


def kod_en(kod):
    kok = kod.rstrip("0123456789")
    return KOD_EN.get(kok, kok) + kod[len(kok):]


NOT = {"tr": "Öneri istatistiklere ve pozisyonlara dayanır; antrenman formu, oyuncular arası uyum ve moral bu verinin dışında.",
       "en": "Based on statistics and positions only; training form, partnerships and morale are not in the data."}


def kaliplar():
    return yaml.safe_load(KALIP_DOSYASI.read_text(encoding="utf-8"))


def pozisyon_uyumu(oyuncu, yuva_pozisyon):
    alt = oyuncu.get("sub_position")
    grup = GRUP.get(alt) or oyuncu.get("position")
    if (grup == "Goalkeeper") != (yuva_pozisyon == "Goalkeeper"):
        return 0.0
    if alt == yuva_pozisyon:
        return KENDI
    if alt in YAKIN_POZISYON.get(yuva_pozisyon, ()):
        return YAKIN
    if alt not in YAKIN_POZISYON and grup == GRUP[yuva_pozisyon]:       # alt pozisyon bilinmiyor
        return YAKIN
    return UZAK


def _pct(oyuncu, anahtar):
    x = (oyuncu.get("stats") or {}).get(anahtar)
    if not x:
        return None
    d = x.get("pct90") if x.get("pct90") is not None else x.get("pct")
    return None if d is None else float(d) / 100


def _kaliteler(adaylar):
    """Reyting yüzdeliği; yoksa kadro içi piyasa değeri sırası (en değerli 1, en değersiz 0)."""

    sira = sorted(adaylar, key=lambda a: a.get("market_value_eur") or 0)
    deger_sirasi = {a["player_id"]: (i / (len(sira) - 1) if len(sira) > 1 else 0.5) for i, a in enumerate(sira)}
    return {a["player_id"]: (_pct(a, "rating") if _pct(a, "rating") is not None else deger_sirasi[a["player_id"]])
            for a in adaylar}


def _uyum(oyuncu, yuva, kalite):
    ozellik = [d for k in yuva["ozellikler"] if (d := _pct(oyuncu, k)) is not None]
    ozellik_uyumu = sum(ozellik) / len(ozellik) if ozellik else 0.5
    return pozisyon_uyumu(oyuncu, yuva["pozisyon"]) * (0.6 * kalite + 0.4 * ozellik_uyumu)


def _kisa(a):
    return {"player_id": a["player_id"], "name": a["name"], "sub_position": a.get("sub_position")}


def yerlestir(kalip, adaylar):
    kalite = _kaliteler(adaylar)
    m = np.array([[_uyum(a, y, kalite[a["player_id"]]) for a in adaylar] for y in kalip]) if adaylar \
        else np.zeros((len(kalip), 0))
    satir, sutun = linear_sum_assignment(-m) if adaylar else ([], [])
    atama = dict(zip(satir, sutun))
    secilen = set(atama.values())

    yuvalar = []
    for i, y in enumerate(kalip):
        j = atama.get(i)
        uyum = float(m[i, j]) if j is not None else 0.0
        yedek = sorted((k for k in range(len(adaylar)) if k not in secilen and m[i, k] > 0), key=lambda k: -m[i, k])[:2]
        yuvalar.append({**{k: y[k] for k in ("kod", "pozisyon", "x", "y")}, "kod_en": kod_en(y["kod"]),
                        "oyuncu": _kisa(adaylar[j]) if j is not None else None, "uyum": round(uyum, 3),
                        "yedekler": [_kisa(adaylar[k]) for k in yedek], "zayif": uyum < ZAYIF_ESIK})
    return {"yuvalar": yuvalar, "puan": sum(s["uyum"] for s in yuvalar) / len(yuvalar)}


def oner(adaylar, kaliplar_, etkiler, mevcut_dizilis, ilk=3):
    sonuclar = []
    for ad, kalip in kaliplar_.items():
        y = yerlestir(kalip, adaylar)
        etki = float(etkiler.get(ad, 0.0))
        sonuclar.append({"dizilis": ad, "puan": round(y["puan"] + etki, 4), "kadro_puani": round(y["puan"], 4),
                         "kural_etkisi": etki, "yuvalar": y["yuvalar"]})
    sonuclar.sort(key=lambda s: -s["puan"])
    mevcut = next(({"dizilis": s["dizilis"], "puan": s["puan"]} for s in sonuclar if s["dizilis"] == mevcut_dizilis), None)
    return {"oneriler": sonuclar[:ilk], "mevcut": mevcut, "not": NOT}


def kadro_adaylari(conn, club_id):
    """Kulübün aktif oyuncuları; sakat / cezalı olanlar çıkarılır. Her birinin son sezon istatistikleri."""

    from psycopg2.extras import RealDictCursor

    from opponent_routes import eksikler
    from taktik.veri import istatistikler

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        eksik = {e["player_id"] for e in eksikler(cur, club_id) if e.get("player_id")}
        cur.execute("SELECT id AS player_id, name, position, sub_position, market_value_eur FROM core.players "
                    "WHERE current_club_id = %s AND is_active;", (club_id,))
        oyuncular = [dict(r) for r in cur.fetchall() if r["player_id"] not in eksik]
    with conn.cursor() as cur:
        ist = istatistikler(cur, [o["player_id"] for o in oyuncular])
    return [{**o, "stats": ist.get(o["player_id"]) or {}} for o in oyuncular]
