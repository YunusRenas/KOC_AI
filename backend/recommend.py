"""Öneri motoru: koçun profiline uyan oyuncuları sıralar ve nedenlerini açıklar (saf hesaplama).

Puan = ağırlıklı ortalama (her bileşen 0–1):
  performance  pozisyon istatistiklerinin yüzdelik dilimi × lig gücü çarpanı
               (FotMob dilimi yoksa, hücum/orta sahada 90 dk gol+asist'in havuz içi dilimi)
  value        adil değer / piyasa değeri: log2(oran)/4 + 0,5 (düşük güvenli tahminde nötr 0,5)
  potential    23 yaş altı potansiyel dilimi (daha yaşlılarda ağırlığı 0)
  risk         1 − 12 aylık sakatlık olasılığı
  similarity   (sadece "benzer" modunda) hedef oyuncuya benzerlik

Lig gücü çarpanı: transfer analizi (docs/models/league_coefficient.md) → 100 Elo daha zayıf lig,
aynı oyuncunun üretimini ~%22 şişirir. Dilim × 0,777^((Elo_ref − Elo_lig)/100), referans = en güçlü lig.

Nedenler dile bağımsız anahtar + sayı olarak döner; arayüz seçili dilde cümleye çevirir.
"""

import numpy as np
import pandas as pd


# Profil kartındaki seçimle aynı (frontend/src/lib/stats.js)
POZISYON_ISTATISTIKLERI = {
    "Attack": ["goals", "expected_goals", "non_penalty_xg", "shots", "assists", "expected_assists",
               "chances_created", "dribbles_succeeded", "touches_opp_box", "poss_won_att_3rd_team_title"],
    "Midfield": ["successful_passes", "successful_passes_accuracy", "line_breaking_passes", "chances_created",
                 "expected_assists", "dribbles_succeeded", "recoveries", "interceptions", "duel_won_percent",
                 "expected_goals"],
    "Defender": ["matchstats.headers.tackles", "interceptions", "clearances", "blocked_shots", "aerials_won_percent",
                 "duel_won_percent", "recoveries", "dribbled_past", "long_balls_accurate", "successful_passes_accuracy"],
    "Goalkeeper": ["saves", "save_percentage", "goals_prevented", "clean_sheet_team_title", "keeper_sweeper",
                   "keeper_high_claim", "long_balls_accurate", "successful_passes_accuracy"],
}


VARSAYILAN_AGIRLIK = {"performance": 0.45, "value": 0.25, "potential": 0.15, "risk": 0.15}
BENZERLIK_AGIRLIGI = 0.35
URETIM_CARPANI_100_ELO = 0.777
POTANSIYEL_YAS = 23
# Adil değer modelinin tipik hatası ×1,9 (docs/models/market_value.md): 3 katın ötesindeki oranı
# kesin sayıyla göstermek yanıltıcı bir hassasiyet olur; "3 katından fazla" denir
BELIRGIN_ORAN = 3.0


def lig_carpani(lig_elo, referans_elo):
    """Zayıf ligdeki dilimi aşağı çeker: 0,777^((ref − lig)/100); Elo yoksa nötr (0,85)."""

    fark = (referans_elo - lig_elo).clip(lower=0) / 100
    return (URETIM_CARPANI_100_ELO ** fark).where(lig_elo.notna(), 0.85)


def fotmob_dilimi(stats, pozisyon):
    anahtarlar = POZISYON_ISTATISTIKLERI.get(pozisyon, POZISYON_ISTATISTIKLERI["Attack"])
    degerler = [((stats or {}).get(k) or {}).get("pct90") for k in anahtarlar]
    degerler = [v for v in degerler if v is not None]
    return np.mean(degerler) / 100 if len(degerler) >= 3 else np.nan


def bilesenler(df, referans_elo=None):
    """Havuzdaki her aday için 0–1 bileşenler. df sütunları: bkz. recommend_routes._havuz."""

    df = df.copy()
    referans_elo = referans_elo if referans_elo is not None else df.league_elo.max()
    carpan = lig_carpani(df.league_elo, referans_elo)

    dilim = pd.Series([fotmob_dilimi(s, p) for s, p in zip(df.stats, df.position)], index=df.index)
    uretim_dilimi = df.groupby("position").ga_p90.rank(pct=True)
    yedek = uretim_dilimi.where(df.position.isin(["Attack", "Midfield"]))
    df["perf_kaynak"] = np.where(dilim.notna(), "fotmob", np.where(yedek.notna(), "production", "none"))
    df["c_performance"] = (dilim.fillna(yedek) * carpan).fillna(0.5)

    guvenli = df.ratio.notna() & df.confidence.isin(["high", "medium"])
    # Oran 1 → 0,5; 4 kat değerinin altında → 1; 4 kat üstünde → 0 (log ölçek, ayrım korunur)
    df["c_value"] = np.where(guvenli, (np.log2(df.ratio.clip(lower=1e-3)) / 4 + 0.5).clip(0, 1), 0.5)

    df["c_potential"] = (df.potential_pct / 100).where(df.age <= POTANSIYEL_YAS)
    df["c_risk"] = (1 - df.p_injury_365).fillna(0.5)
    return df


def puanla(df, agirlik=None, benzerlik=None):
    """Bileşenleri ağırlıklandırır. benzerlik: {aday_id: skor} ("buna benzer" modu)."""

    w = {**VARSAYILAN_AGIRLIK, **(agirlik or {})}
    pay = (w["performance"] * df.c_performance + w["value"] * df.c_value + w["risk"] * df.c_risk)
    payda = pd.Series(w["performance"] + w["value"] + w["risk"], index=df.index)

    potansiyel_var = df.c_potential.notna()
    pay = pay + np.where(potansiyel_var, w["potential"] * df.c_potential.fillna(0), 0)
    payda = payda + np.where(potansiyel_var, w["potential"], 0)

    if benzerlik:
        df = df.assign(c_similarity=df.player_id.map(benzerlik).fillna(0).clip(lower=0))
        pay = pay + BENZERLIK_AGIRLIGI * df.c_similarity
        payda = payda + BENZERLIK_AGIRLIGI

    return df.assign(score=(pay / payda).round(4))


def nedenler(r):
    """Aday için dile bağımsız neden listesi: [{"key": ..., parametreler}], önem sırasıyla."""

    liste = []

    if r.get("c_similarity", 0) and r["c_similarity"] > 0:
        liste.append({"key": "similar", "score": round(float(r["c_similarity"]), 2)})

    if r["perf_kaynak"] != "none" and r["c_performance"] >= 0.6:
        liste.append({"key": "strong_performance", "pct": int(round(r["c_performance"] * 100))})

    if r["confidence"] in ("high", "medium") and pd.notna(r["ratio"]):
        if r["ratio"] >= BELIRGIN_ORAN:
            liste.append({"key": "undervalued_strong", "ratio": BELIRGIN_ORAN})
        elif r["ratio"] >= 1.5:
            liste.append({"key": "undervalued", "ratio": round(float(r["ratio"]), 1)})
        elif r["ratio"] <= 1 / BELIRGIN_ORAN:
            liste.append({"key": "overvalued_strong", "ratio": BELIRGIN_ORAN})
        elif r["ratio"] <= 0.67:
            liste.append({"key": "overvalued", "ratio": round(float(r["ratio"]), 1)})
    elif pd.notna(r["market_value_eur"]):
        liste.append({"key": "value_uncertain"})

    if pd.notna(r.get("c_potential")) and r["c_potential"] >= 0.8:
        liste.append({"key": "high_potential", "pct": int(round(r["c_potential"] * 100))})

    if pd.notna(r["p_injury_365"]):
        if r["p_injury_365"] >= 0.75:
            liste.append({"key": "injury_risk_high", "p": round(float(r["p_injury_365"]), 2)})
        elif r["p_injury_365"] <= 0.35:
            liste.append({"key": "injury_risk_low", "p": round(float(r["p_injury_365"]), 2)})

    if r["data_level"] == "C":
        liste.append({"key": "limited_data"})

    return liste
