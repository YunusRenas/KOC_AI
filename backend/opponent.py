"""Rakip analizi hesapları (saf fonksiyonlar: veritabanı yok, girdi DataFrame).

Girdiler (opponent_routes.py veritabanından hazırlar):
  maclar     core.team_matches satırları — analiz edilen kulübün son N maçı (yeniden eskiye)
  oyuncular  core.match_players — bu maçlarda kulübün oyuncuları
  olaylar    core.match_events  — bu maçlardaki tüm goller/kartlar (iki takım)
  sutlar     core.match_shots   — bu maçlardaki tüm şutlar (iki takım)

Bütün çıktılar dil bağımsızdır (anahtar + sayı); metinleri arayüz kurar.
"""

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment


GOL_DILIMLERI = [(1, 15), (16, 30), (31, 45), (46, 60), (61, 75), (76, 90)]
GOL_TURLERI = ("goal", "own_goal")
YAKINLIK = 0.85          # muhtemel 11: her eski maçın ağırlığı bir öncekinin bu katı
SON_DIZILIS_MACI = 6     # muhtemel 11'in dizilişi bu kadar son maçtan seçilir


def sonuc(gf, ga):
    if gf is None or ga is None or pd.isna(gf) or pd.isna(ga):
        return None
    return "W" if gf > ga else "L" if gf < ga else "D"


def _kendi(df, maclar):
    """Olay/şut satırlarından analiz edilen takıma ait olanlar (maç başına team_ref ile)."""

    if df.empty:
        return df.iloc[0:0]
    anahtar = maclar[["source", "match_id", "team_ref"]]
    return df.merge(anahtar, on=["source", "match_id", "team_ref"])


def _rakip(df, maclar):
    if df.empty:
        return df.iloc[0:0]
    anahtar = maclar[["source", "match_id", "opponent_ref"]].rename(columns={"opponent_ref": "team_ref"})
    return df.merge(anahtar, on=["source", "match_id", "team_ref"])


# ---------------- özet ----------------

def ozet(maclar):
    m = maclar.assign(result=[sonuc(a, b) for a, b in zip(maclar.goals_for, maclar.goals_against)])
    puan = m.result.map({"W": 3, "D": 1, "L": 0})

    def ayir(alt):
        p = alt.result.map({"W": 3, "D": 1, "L": 0})
        xg_alt = alt.xg_for.dropna()
        return {"matches": int(len(alt)), "ppg": round(float(p.mean()), 2) if len(alt) else None,
                "gf_avg": round(float(alt.goals_for.mean()), 2) if len(alt) else None,
                "ga_avg": round(float(alt.goals_against.mean()), 2) if len(alt) else None,
                "xg_for_avg": round(float(xg_alt.mean()), 2) if len(xg_alt) else None, "xg_matches": int(len(xg_alt))}

    xg = m.dropna(subset=["xg_for", "xg_against"])

    return {
        "matches": int(len(m)),
        "w": int((m.result == "W").sum()), "d": int((m.result == "D").sum()), "l": int((m.result == "L").sum()),
        "goals_for": int(m.goals_for.sum()), "goals_against": int(m.goals_against.sum()),
        "ppg": round(float(puan.mean()), 2) if len(m) else None,
        "clean_sheets": int((m.goals_against == 0).sum()),
        "xg_for_avg": round(float(xg.xg_for.mean()), 2) if len(xg) else None,
        "xg_against_avg": round(float(xg.xg_against.mean()), 2) if len(xg) else None,
        "xg_matches": int(len(xg)),
        "possession_avg": round(float(m.possession.dropna().mean()), 1) if m.possession.notna().any() else None,
        "home": ayir(m[m.is_home]), "away": ayir(m[~m.is_home]),
        # En son maçın teknik direktörü (maçlar yeniden eskiye sıralı)
        "coach": next((c for c in m.get("coach", []) if isinstance(c, str) and c), None),
        "form": [
            {"date": r.date, "opponent": r.opponent_name, "opponent_club_id": r.opponent_club_id,
             "is_home": bool(r.is_home), "gf": int(r.goals_for), "ga": int(r.goals_against),
             "result": r.result, "competition": r.competition_ref, "formation": r.formation}
            for r in m.itertuples()
        ],
    }


# ---------------- dizilişler ----------------

def dizilisler(maclar):
    m = maclar.dropna(subset=["formation"])
    if m.empty:
        return []

    m = m.assign(result=[sonuc(a, b) for a, b in zip(m.goals_for, m.goals_against)])
    satirlar = []

    for d, g in m.groupby("formation"):
        satirlar.append({
            "formation": d, "matches": int(len(g)), "share": round(len(g) / len(m), 3),
            "w": int((g.result == "W").sum()), "d": int((g.result == "D").sum()), "l": int((g.result == "L").sum()),
            "goals_for": int(g.goals_for.sum()), "goals_against": int(g.goals_against.sum()),
            "last_used": max(g.date),
        })

    return sorted(satirlar, key=lambda s: (s["matches"], s["last_used"]), reverse=True)


# ---------------- gol zamanlaması ve türleri ----------------

def _dilim(dakika):
    if dakika is None or pd.isna(dakika):
        return None
    dakika = max(1, int(dakika))
    return next((i for i, (a, b) in enumerate(GOL_DILIMLERI) if a <= dakika <= b), len(GOL_DILIMLERI) - 1)


def gol_zamanlari(maclar, olaylar):
    """15 dakikalık dilimlerde atılan ve yenilen goller. Uzatma golleri o yarının son dilimine."""

    goller = olaylar[olaylar.type.isin(GOL_TURLERI)] if not olaylar.empty else olaylar
    sonuc_ = {}

    for ad, df in (("scored", _kendi(goller, maclar)), ("conceded", _rakip(goller, maclar))):
        sayac = [0] * len(GOL_DILIMLERI)
        bilinmeyen = 0
        for dk in df.minute if not df.empty else []:
            i = _dilim(dk)
            if i is None:
                bilinmeyen += 1
            else:
                sayac[i] += 1
        sonuc_[ad] = sayac
        sonuc_[f"{ad}_unknown"] = bilinmeyen

    sonuc_["bins"] = [list(b) for b in GOL_DILIMLERI]
    return sonuc_


DURUM_GRUBU = {
    "RegularPlay": "open_play", "FastBreak": "counter", "FromCorner": "corner", "SetPiece": "set_piece",
    "FreeKick": "set_piece", "ThrowInSetPiece": "set_piece", "Penalty": "penalty", "IndividualPlay": "open_play",
}


def gol_turleri(maclar, olaylar):
    """Golün geldiği durum (sadece durum bilgisi olan maçlar: FotMob A seviyesi).

    Penaltı ve kendi kalesine gol her kaynakta bilinir; diğer türler sadece FotMob'da.
    """

    goller = olaylar[olaylar.type.isin(GOL_TURLERI)] if not olaylar.empty else olaylar
    detayli = set(maclar.loc[maclar.source == "fotmob", "match_id"])
    sonuc_ = {}

    for ad, df in (("scored", _kendi(goller, maclar)), ("conceded", _rakip(goller, maclar))):
        sayac = {}
        bilinen = 0
        for g in df.itertuples() if not df.empty else []:
            if g.type == "own_goal":
                tur = "own_goal"
            elif g.penalty:
                tur = "penalty"
            elif g.match_id in detayli and g.situation:
                tur = DURUM_GRUBU.get(g.situation, "other")
            else:
                continue
            sayac[tur] = sayac.get(tur, 0) + 1
            bilinen += 1
        sonuc_[ad] = sayac
        sonuc_[f"{ad}_total"] = int(len(df))
        sonuc_[f"{ad}_classified"] = bilinen

    return sonuc_


# ---------------- oyuncular ----------------

def kilit_oyuncular(maclar, oyuncular, olaylar, sutlar, limit=8):
    """Son maçlarda en çok katkı verenler: süre, gol, asist, reyting, xG."""

    if oyuncular.empty:
        return []

    toplam_dk = 90 * len(maclar)
    goller = _kendi(olaylar[olaylar.type == "goal"], maclar) if not olaylar.empty else olaylar
    kendi_sut = _kendi(sutlar, maclar)
    satirlar = []

    # Aynı oyuncu iki kaynaktan (fm:…, tm:…) gelebilir: eşleşmişse oyuncu kimliğiyle tek satır
    anahtar = oyuncular.player_id.map(lambda x: None if pd.isna(x) else f"id:{int(x)}").fillna(oyuncular.player_ref)

    for _, g in oyuncular.groupby(anahtar):
        refler = set(g.player_ref)
        gol = int(goller.player_ref.isin(refler).sum()) if not goller.empty else 0
        asist = int(goller.assist_ref.isin(refler).sum()) if not goller.empty else 0
        xg = float(kendi_sut.loc[kendi_sut.player_ref.isin(refler), "xg"].sum()) if not kendi_sut.empty else None
        reyting = g.rating.dropna()
        satirlar.append({
            "player_ref": g.player_ref.iloc[0], "player_id": _int(g.player_id.dropna().iloc[0]) if g.player_id.notna().any() else None,
            "name": g.name.iloc[0], "apps": int(len(g)), "starts": int(g.starter.sum()),
            "minutes": int(g.minutes.fillna(0).sum()), "minutes_share": round(float(g.minutes.fillna(0).sum()) / toplam_dk, 3),
            "goals": gol, "assists": asist,
            "xg": round(xg, 2) if xg is not None and not kendi_sut.empty else None,
            "rating": round(float(reyting.mean()), 2) if len(reyting) else None,
        })

    # Katkı: gol+asist ağırlıklı, sonra süre
    return sorted(satirlar, key=lambda s: (-(s["goals"] + 0.7 * s["assists"]), -s["minutes"]))[:limit]


def _int(x):
    return None if x is None or pd.isna(x) else int(x)


def muhtemel_11(maclar, oyuncular, eksik_refler=frozenset(), ayrilan_refler=frozenset()):
    """Son maçlara göre muhtemel ilk 11 (FotMob saha konumlu kadrolar gerekir).

    1. Diziliş: son SON_DIZILIS_MACI maçta en sık kullanılan (eşitlikte en yeni).
    2. Yerleşim: o dizilişin en son kullanıldığı maçtaki 11 konum (FotMob pozisyon kodu + x, y).
    3. Oyuncular: her maç yeniden eskiye YAKINLIK katsayısıyla ağırlıklanır; oyuncunun o pozisyon
       kodunda ve genel olarak ilk 11'de başlama ağırlıkları toplanır; eksik (sakat/cezalı) ve
       kulüpten ayrılan oyuncular çıkarılır; konumlara Macar algoritmasıyla (toplam uyum en
       yüksek olacak şekilde) yerleştirilir.
    Güven: oyuncunun o konumdaki ağırlıklı başlama payı (0-1).
    """

    konumlu = oyuncular[oyuncular.starter & oyuncular.x.notna()] if not oyuncular.empty else oyuncular
    if konumlu.empty:
        return None

    sira = {mid: i for i, mid in enumerate(maclar.match_id)}             # 0 = en yeni
    kadrolu = maclar[maclar.match_id.isin(set(konumlu.match_id))]
    son = kadrolu.head(SON_DIZILIS_MACI).dropna(subset=["formation"])
    if son.empty:
        return None

    sayim = son.formation.value_counts()
    adaylar = sayim[sayim == sayim.max()].index
    dizilis_ = next(f for f in son.formation if f in adaylar)            # eşitlikte en yeni
    ornek_mac = son[son.formation == dizilis_].match_id.iloc[0]
    yuvalar = konumlu[konumlu.match_id == ornek_mac].sort_values(["x", "y"])

    agirlik = konumlu.match_id.map(lambda m: YAKINLIK ** sira.get(m, 99))
    toplam_agirlik = float(sum(YAKINLIK ** sira[m] for m in kadrolu.match_id))
    k = konumlu.assign(w=agirlik)
    k = k[~k.player_ref.isin(eksik_refler) & ~k.player_ref.isin(ayrilan_refler)]
    if k.empty:
        return None

    genel = k.groupby("player_ref").w.sum()
    pozisyonda = k.groupby(["player_ref", "position"]).w.sum()
    adlar = k.groupby("player_ref").agg(name=("name", "first"), player_id=("player_id", "first"))
    refler = list(genel.index)

    # Uyum: aynı pozisyon kodunda başlama ağırlığı + genel başlama ağırlığının küçük payı
    # (pozisyon kodu değişse de düzenli oynayan oyuncu boş kalmasın)
    uyum = np.zeros((len(yuvalar), len(refler)))
    for i, y in enumerate(yuvalar.itertuples()):
        for j, ref in enumerate(refler):
            uyum[i, j] = pozisyonda.get((ref, y.position), 0.0) + 0.25 * genel[ref]

    satir, sutun = linear_sum_assignment(-uyum)
    secilen = {refler[j] for j in sutun}
    sonuc_ = []

    for i, j in zip(satir, sutun):
        y = yuvalar.iloc[i]
        ref = refler[j]
        yedekler = sorted(
            ((pozisyonda.get((r, y.position), 0.0), r) for r in refler if r not in secilen),
            reverse=True,
        )
        sonuc_.append({
            "player_ref": ref, "player_id": _int(adlar.loc[ref, "player_id"]), "name": adlar.loc[ref, "name"],
            "position": y.position, "x": float(y.x), "y": float(y.y),
            "confidence": round(min(1.0, pozisyonda.get((ref, y.position), 0.0) / toplam_agirlik), 2),
            "starts_share": round(min(1.0, float(genel[ref]) / toplam_agirlik), 2),
            "alternatives": [
                {"player_ref": r, "name": adlar.loc[r, "name"], "player_id": _int(adlar.loc[r, "player_id"])}
                for w, r in yedekler[:2] if w > 0
            ],
        })

    return {
        "formation": dizilis_,
        "based_on_matches": int(len(kadrolu)),
        "players": sorted(sonuc_, key=lambda o: (o["x"], o["y"])),
    }


# ---------------- şutlar ----------------

def sut_haritasi(maclar, sutlar):
    if sutlar.empty:
        return None

    def liste(df):
        return [
            {"x": s.x, "y": s.y, "xg": s.xg, "result": s.result, "minute": _int(s.minute),
             "situation": s.situation, "player_id": _int(s.player_id)}
            for s in df.itertuples()
        ]

    kendi, rakip = _kendi(sutlar, maclar), _rakip(sutlar, maclar)
    maclar_ = int(sutlar.match_id.nunique())

    return {
        "matches": maclar_,
        "for": liste(kendi), "against": liste(rakip),
        "xg_for": round(float(kendi.xg.sum()), 2), "xg_against": round(float(rakip.xg.sum()), 2),
    }


def analiz(maclar, oyuncular, olaylar, sutlar, eksik_refler=frozenset(), ayrilan_refler=frozenset()):
    """Hepsini bir arada döndürür. maclar yeniden eskiye sıralı olmalı."""

    maclar = maclar.sort_values("date", ascending=False).reset_index(drop=True)

    return {
        "summary": ozet(maclar),
        "formations": dizilisler(maclar),
        "probable_xi": muhtemel_11(maclar, oyuncular, eksik_refler, ayrilan_refler),
        "key_players": kilit_oyuncular(maclar, oyuncular, olaylar, sutlar),
        "goal_timing": gol_zamanlari(maclar, olaylar),
        "goal_types": gol_turleri(maclar, olaylar),
        "shots": sut_haritasi(maclar, sutlar),
        "coverage": {
            "lineups": bool(not oyuncular.empty),
            "positions": bool(not oyuncular.empty and oyuncular.x.notna().any()),
            "shots": bool(not sutlar.empty),
            "xg": bool(maclar.xg_for.notna().any()),
        },
    }


# ---------------- fikstür ----------------

def sonraki_mac(fikstur, fotmob_id, bugun):
    """Takımın bugünden itibaren oynanmamış ilk maçı. fikstur: FotMob fikstür satırları (DataFrame).

    Dönen: {date, opponent_fotmob_id, opponent_name, is_home, competition} ya da None.
    """

    if fikstur is None or fikstur.empty:
        return None

    f = fikstur[(~fikstur.finished.astype(bool)) & pd.to_datetime(fikstur.date).dt.date.ge(bugun)
                & ((fikstur.home_fotmob_id == fotmob_id) | (fikstur.away_fotmob_id == fotmob_id))]
    if f.empty:
        return None

    m = f.assign(_t=pd.to_datetime(f.date)).sort_values("_t").iloc[0]
    ev = int(m.home_fotmob_id) == int(fotmob_id)
    return {
        "date": pd.to_datetime(m.date).date(),
        "opponent_fotmob_id": int(m.away_fotmob_id if ev else m.home_fotmob_id),
        "opponent_name": m.away_name if ev else m.home_name,
        "is_home": ev,
        "competition": m.competition_key,
    }
