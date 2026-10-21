"""Maç sonucu tahmini: lig içi Dixon-Coles + Elo karışımı.

Kullanım:  python -m ml.match_model            (doğrula + üretim için eğit)

Veri: features.league_strength'in ürettiği club_elo_history.parquet (Kaggle + FotMob fikstürleri,
her maç için maç öncesi Elo). Sadece lig maçları.

Dixon-Coles (1997): ev sahibinin golü ~ Poisson(exp(μ + iç_saha + hücum_ev − savunma_dep)),
deplasmanınki ~ Poisson(exp(μ + hücum_dep − savunma_ev)); 0-0, 1-0, 0-1, 1-1 skorları için ρ
düzeltmesi. Eski maçlar exp(−ξ·gün) ağırlıkla azalır, sadece son PENCERE_GUN gün kullanılır.
Hücum/savunma L2 cezasıyla ortalamaya çekilir (az maçlı takım uç değer almasın).
Uygulamada iki adım: önce ağırlıklı Poisson regresyonu (hücum/savunma/iç saha), sonra ρ.

Elo modeli: maç öncesi Elo farkından ev ve deplasman gol beklentisi (Poisson regresyonu) →
skor matrisi. Farklı liglerden iki takım (kupa, hazırlık) ya da lig modelinde olmayan takım
için tek yöntem budur; lig içinde Dixon-Coles ile karıştırılır: P = a·DC + (1 − a)·Elo.

Doğrulama: ayarlar (ξ, ceza, a) DOGRULAMA_SEZONU'nda seçilir, TEST_SEZONU'na dokunulmaz.
Her ayın başında o güne kadarki veriyle yeniden eğitilir, o ayın maçları tahmin edilir
(geleceği görmeden). Ölçütler: log-loss ve RPS (sıralı olasılık skoru; futbolda standart).
"""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from psycopg2.extras import execute_values
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression, PoissonRegressor

from db import get_connection
from features.elo import IC_SAHA
from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR
from ingest.runs import ingest_run
from ml.common import KART_DIR, meta_oku, meta_yaz


AD = "match_model"
PENCERE_GUN = 730
MAX_GOL = 10
XI_ADAYLARI = [0.001, 0.002, 0.004]          # yarı ömür ≈ 690, 350, 170 gün
CEZA_ADAYLARI = [0.0005, 0.005, 0.02]
KARISIM_ADAYLARI = [0.0, 0.25, 0.5, 0.75, 1.0]
RHO_IZGARA = np.round(np.arange(-0.20, 0.101, 0.01), 2)
DOGRULAMA_SEZONU = 2024
TEST_SEZONU = 2025
MIN_LIG_MACI = 60                             # ligi modellemek için pencere içinde en az bu kadar maç
SINIFLAR = ["H", "D", "A"]


# ---------------- veri ----------------

def anahtar(kulup):
    """Elo geçmişindeki kulüp kimliği → 'tm:123' / 'fm:456'."""

    kulup = str(kulup)
    return kulup if kulup.startswith("fm:") else f"tm:{kulup}"


def veri():
    df = pd.read_parquet(PARQUET_DIR / "features" / "club_elo_history.parquet")
    takip = {lg.key for lg in LEAGUES}
    df = df[(df.tur == "league") & df.competition.isin(takip)].copy()
    df["date"] = pd.to_datetime(df.date).dt.date

    return pd.DataFrame({
        "date": df.date, "season": df.season, "lig": df.competition,
        "ev": [anahtar(k) for k in df.home_club_id], "dep": [anahtar(k) for k in df.away_club_id],
        "gol_ev": df.home_goals.astype(int), "gol_dep": df.away_goals.astype(int),
        "fark": (df.home_elo_pre - df.away_elo_pre + IC_SAHA) / 400.0,
    }).sort_values("date", kind="stable").reset_index(drop=True)


def sinif(gol_ev, gol_dep):
    return np.select([gol_ev > gol_dep, gol_ev == gol_dep], ["H", "D"], "A")


# ---------------- Dixon-Coles ----------------

def _tau(x, y, lam, mu, rho):
    t = np.ones_like(lam)
    t = np.where((x == 0) & (y == 0), 1 - lam * mu * rho, t)
    t = np.where((x == 0) & (y == 1), 1 + lam * rho, t)
    t = np.where((x == 1) & (y == 0), 1 + mu * rho, t)
    t = np.where((x == 1) & (y == 1), 1 - rho, t)
    return t


def dc_egit(maclar, tarih, xi, ceza):
    """`tarih`ten önceki PENCERE_GUN gündeki maçlarla bir ligin parametreleri."""

    p = maclar[(maclar.date < tarih) & (maclar.date >= tarih - timedelta(days=PENCERE_GUN))]

    if len(p) < MIN_LIG_MACI:
        return None

    takimlar = sorted(set(p.ev) | set(p.dep))
    sira = {t: i for i, t in enumerate(takimlar)}
    k, n = len(takimlar), len(p)
    ev_i, dep_i = p.ev.map(sira).to_numpy(), p.dep.map(sira).to_numpy()

    # Satırlar: [ev sahibinin golü, deplasmanın golü]; sütunlar: iç saha, hücum (k), rakip savunma (k)
    X = np.zeros((2 * n, 1 + 2 * k))
    X[:n, 0] = 1.0
    X[np.arange(n), 1 + ev_i] = 1.0
    X[np.arange(n), 1 + k + dep_i] = 1.0
    X[n + np.arange(n), 1 + dep_i] = 1.0
    X[n + np.arange(n), 1 + k + ev_i] = 1.0
    y = np.concatenate([p.gol_ev.to_numpy(), p.gol_dep.to_numpy()])
    gun = np.array([(tarih - d).days for d in p.date], dtype=float)
    w = np.tile(np.exp(-xi * gun), 2)

    model = PoissonRegressor(alpha=ceza, max_iter=1000).fit(X, y, sample_weight=w)
    c = model.coef_
    mu, ic_saha = float(model.intercept_), float(c[0])
    hucum, rakip = c[1:1 + k], c[1 + k:]

    lam = np.exp(mu + ic_saha + hucum[ev_i] + rakip[dep_i])
    mu_d = np.exp(mu + hucum[dep_i] + rakip[ev_i])
    x, yy = p.gol_ev.to_numpy(), p.gol_dep.to_numpy()
    w1 = np.exp(-xi * gun)
    olabilirlik = [float(np.sum(w1 * np.log(np.clip(_tau(x, yy, lam, mu_d, r), 1e-9, None)))) for r in RHO_IZGARA]
    rho = float(RHO_IZGARA[int(np.argmax(olabilirlik))])
    sayac = pd.concat([p.ev, p.dep]).value_counts()

    return {
        "mu": mu, "home": ic_saha, "rho": rho,
        "attack": {t: float(hucum[i]) for t, i in sira.items()},
        "defence": {t: float(-rakip[i]) for t, i in sira.items()},     # yüksek = az gol yer
        "matches": {t: int(sayac.get(t, 0)) for t in takimlar},
    }


def skor_matrisi(lam, mu, rho=0.0):
    goller = np.arange(MAX_GOL + 1)
    m = np.outer(poisson.pmf(goller, lam), poisson.pmf(goller, mu))
    m[0, 0] *= 1 - lam * mu * rho
    m[0, 1] *= 1 + lam * rho
    m[1, 0] *= 1 + mu * rho
    m[1, 1] *= 1 - rho
    return m / m.sum()


def dc_beklenti(p, ev, dep):
    if p is None or ev not in p["attack"] or dep not in p["attack"]:
        return None
    lam = np.exp(p["mu"] + p["home"] + p["attack"][ev] - p["defence"][dep])
    mu = np.exp(p["mu"] + p["attack"][dep] - p["defence"][ev])
    return float(lam), float(mu)


def sonuc_olasiligi(m):
    """Skor matrisi → [ev kazanır, beraberlik, deplasman kazanır]."""

    return np.array([np.tril(m, -1).sum(), np.trace(m), np.triu(m, 1).sum()])


# ---------------- Elo ----------------

def elo_egit(maclar):
    """Elo farkından gol beklentisi (Poisson) ve doğrudan 1X2 (lojistik, karşılaştırma için)."""

    X = maclar[["fark"]].to_numpy()
    ev = PoissonRegressor(alpha=0, max_iter=300).fit(X, maclar.gol_ev)
    dep = PoissonRegressor(alpha=0, max_iter=300).fit(X, maclar.gol_dep)
    lr = LogisticRegression().fit(X, sinif(maclar.gol_ev, maclar.gol_dep))

    return {
        "home_goals": [float(ev.intercept_), float(ev.coef_[0])],
        "away_goals": [float(dep.intercept_), float(dep.coef_[0])],
        "lr": lr,
    }


def elo_beklenti(e, fark):
    return (float(np.exp(e["home_goals"][0] + e["home_goals"][1] * fark)),
            float(np.exp(e["away_goals"][0] + e["away_goals"][1] * fark)))


def elo_lr_olasilik(e, fark):
    lr = e["lr"]
    p = lr.predict_proba(np.array([[fark]]))[0]
    return np.array([p[list(lr.classes_).index(s)] for s in SINIFLAR])


# ---------------- ölçütler ----------------

def rps(p, gercek):
    """Ranked probability score (0 = mükemmel). p: [H, D, A]."""

    hedef = np.zeros(3)
    hedef[SINIFLAR.index(gercek)] = 1.0
    return float(np.sum((np.cumsum(p)[:2] - np.cumsum(hedef)[:2]) ** 2) / 2)


def olc(olasiliklar, gercekler):
    p = np.clip(np.vstack(olasiliklar), 1e-12, 1)
    p = p / p.sum(axis=1, keepdims=True)
    idx = np.array([SINIFLAR.index(g) for g in gercekler])
    return {
        "logloss": round(float(-np.mean(np.log(p[np.arange(len(p)), idx]))), 4),
        "rps": round(float(np.mean([rps(pi, g) for pi, g in zip(p, gercekler)])), 4),
        "accuracy": round(float(np.mean(p.argmax(axis=1) == idx)), 4),
        "matches": int(len(p)),
    }


# ---------------- doğrulama ----------------

def _sezon_maclari(df, sezon):
    """Sezonun maçları; ligin sezondan önce en az bir sezonluk verisi olmalı."""

    s = df[df.season == sezon]
    once = df[df.season < sezon].groupby("lig").size()
    return s[s.lig.isin(once[once >= MIN_LIG_MACI].index)]


def sezon_tahminleri(df, sezon, xi, ceza, elo):
    """Her ayın başında yeniden eğitip o ayın maçlarını tahmin eder.

    Dönen: maç başına {'dc': matris ya da None, 'elo': matris, 'lr': [H,D,A], 'gercek'}.
    """

    test = _sezon_maclari(df, sezon)
    ay = pd.to_datetime(test.date).dt.to_period("M")
    sonuc = []

    for (lig, donem), grup in test.groupby([test.lig, ay]):
        kesim = donem.start_time.date()
        p = dc_egit(df[df.lig == lig], kesim, xi, ceza)

        for m in grup.itertuples():
            b = dc_beklenti(p, m.ev, m.dep)
            sonuc.append({
                "lig": lig,
                "dc": skor_matrisi(*b, p["rho"]) if b else None,
                "elo": skor_matrisi(*elo_beklenti(elo, m.fark)),
                "lr": elo_lr_olasilik(elo, m.fark),
                "gercek": str(sinif(m.gol_ev, m.gol_dep)),
            })

    return sonuc


def karisim(tahmin, a):
    m = tahmin["elo"] if tahmin["dc"] is None else a * tahmin["dc"] + (1 - a) * tahmin["elo"]
    return sonuc_olasiligi(m)


def dogrula(df):
    egitim_v = df[df.season < DOGRULAMA_SEZONU]
    elo_v = elo_egit(egitim_v)
    tablo = []

    for xi in XI_ADAYLARI:
        for ceza in CEZA_ADAYLARI:
            tahminler = sezon_tahminleri(df, DOGRULAMA_SEZONU, xi, ceza, elo_v)
            gercek = [t["gercek"] for t in tahminler]
            for a in KARISIM_ADAYLARI:
                metrik = olc([karisim(t, a) for t in tahminler], gercek)
                tablo.append({"xi": xi, "ceza": ceza, "a": a, **metrik})
            print(f"ξ={xi} ceza={ceza}: " + ", ".join(
                f"a={r['a']}→{r['logloss']}" for r in tablo[-len(KARISIM_ADAYLARI):]))

    tablo = pd.DataFrame(tablo).sort_values(["logloss", "rps"])
    en_iyi = tablo.iloc[0]
    ayar = {"xi": float(en_iyi.xi), "ceza": float(en_iyi.ceza), "a": float(en_iyi.a)}

    # Test: ayarlar sabit, Elo modeli test sezonundan önceki her şeyle
    egitim_t = df[df.season < TEST_SEZONU]
    elo_t = elo_egit(egitim_t)
    tahminler = sezon_tahminleri(df, TEST_SEZONU, ayar["xi"], ayar["ceza"], elo_t)
    gercek = [t["gercek"] for t in tahminler]
    frekans = pd.Series(sinif(egitim_t.gol_ev, egitim_t.gol_dep)).value_counts(normalize=True)
    baz = np.array([frekans.get(s, 0) for s in SINIFLAR])

    test = {
        "baseline": olc([baz] * len(tahminler), gercek),
        "elo_logistic": olc([t["lr"] for t in tahminler], gercek),
        "elo_poisson": olc([karisim(t, 0.0) for t in tahminler], gercek),
        "dixon_coles": olc([karisim(t, 1.0) for t in tahminler], gercek),
        "blend": olc([karisim(t, ayar["a"]) for t in tahminler], gercek),
    }
    ligler = {}
    for lig in sorted({t["lig"] for t in tahminler}):
        alt = [t for t in tahminler if t["lig"] == lig]
        g = [t["gercek"] for t in alt]
        ligler[lig] = {"blend": olc([karisim(t, ayar["a"]) for t in alt], g),
                       "elo_logistic": olc([t["lr"] for t in alt], g)}

    # Kalibrasyon: karışım olasılıkları 10 dilimde, her sınıf için tahmin vs gerçekleşen
    p = np.vstack([karisim(t, ayar["a"]) for t in tahminler])
    kalibrasyon = []
    for j, s in enumerate(SINIFLAR):
        dilim = pd.cut(p[:, j], np.linspace(0, 1, 11), include_lowest=True)
        olay = pd.Series([g == s for g in gercek], dtype=float)
        for d, grup in olay.groupby(dilim, observed=True):
            if len(grup) >= 30:
                kalibrasyon.append({"outcome": s, "predicted": round(float(p[grup.index, j].mean()), 3),
                                    "observed": round(float(grup.mean()), 3), "n": int(len(grup))})

    return ayar, tablo, test, ligler, kalibrasyon


# ---------------- üretim ----------------

def uretim_egit(df, ayar, bugun=None):
    bugun = bugun or date.today()
    ligler = {}

    for lig, grup in df.groupby("lig"):
        p = dc_egit(grup, bugun + timedelta(days=1), ayar["xi"], ayar["ceza"])
        if p is not None:
            ligler[lig] = p

    elo = elo_egit(df)
    return ligler, elo


def kaydet(ligler):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, tm_id, fotmob_id FROM core.clubs;")
            kulup = {}
            for i, tm, fm in cur.fetchall():
                if tm:
                    kulup[f"tm:{tm}"] = i
                if fm:
                    kulup[f"fm:{fm}"] = i

            cur.execute("DELETE FROM core.team_strength;")
            execute_values(
                cur,
                "INSERT INTO core.team_strength (league_ref, team_key, club_id, attack, defence, matches) VALUES %s",
                [(lig, t, kulup.get(t), round(p["attack"][t], 4), round(p["defence"][t], 4), p["matches"][t])
                 for lig, p in ligler.items() for t in p["attack"]],
            )
        conn.commit()
    finally:
        conn.close()


def model_karti(ayar, tablo, test, ligler, kalibrasyon, n_maclar):
    def satir(ad, m):
        return f"| {ad} | {m['logloss']} | {m['rps']} | {m['accuracy'] * 100:.1f}% |"

    (KART_DIR / "match_prediction.md").write_text(
        f"""# Model kartı: Maç sonucu tahmini

Üretim: {date.today().isoformat()} — `python -m ml.match_model`

## Ne yapar
İki takım için galibiyet/beraberlik/mağlubiyet olasılığı, gol beklentisi ve en olası skorlar.
Aynı ligdeki iki takım için Dixon-Coles (takım bazında hücum/savunma gücü) ile Elo karışımı;
farklı liglerden takımlar için sadece Elo.

## Veri
Takip edilen liglerin lig maçları ({n_maclar:,} maç), maç öncesi Elo puanlarıyla
(`features.league_strength`). Dixon-Coles her tahmin anında son {PENCERE_GUN} günü kullanır.

## Ayar seçimi (doğrulama sezonu {DOGRULAMA_SEZONU}, test sezonuna dokunulmadı)
Her ayın başında o güne kadarki veriyle yeniden eğitilip o ayın maçları tahmin edildi.
Seçilen: ξ = **{ayar['xi']}** (günlük zaman sönümü), ceza = **{ayar['ceza']}**, karışım a = **{ayar['a']}**
(P = a·Dixon-Coles + (1 − a)·Elo). En iyi 8 ayar:

| ξ | ceza | a | log-loss | RPS |
|---|---|---|---|---|
""" + "\n".join(f"| {r.xi} | {r.ceza} | {r.a} | {r.logloss} | {r.rps} |" for r in tablo.head(8).itertuples()) + f"""

## Test (sezon {TEST_SEZONU}, {test['blend']['matches']:,} lig maçı)
| Model | Log-loss (düşük = iyi) | RPS (düşük = iyi) | İsabet |
|---|---|---|---|
{satir("Baz (sınıf sıklıkları)", test["baseline"])}
{satir("Elo farkı → lojistik (Aşama 4 modeli)", test["elo_logistic"])}
{satir("Elo farkı → Poisson skor matrisi", test["elo_poisson"])}
{satir("Dixon-Coles tek başına", test["dixon_coles"])}
{satir(f"**Karışım (a = {ayar['a']})**", test["blend"])}

### Lig bazında (karışım vs Elo lojistik, log-loss)
| Lig | Maç | Karışım | Elo lojistik |
|---|---|---|---|
""" + "\n".join(f"| {lig} | {m['blend']['matches']} | {m['blend']['logloss']} | {m['elo_logistic']['logloss']} |"
                for lig, m in ligler.items()) + """

### Kalibrasyon (karışım; 30+ maçlık dilimler)
Tahmin edilen olasılık ile gerçekleşme oranı yakın olmalı.

| Sonuç | Tahmin | Gerçekleşen | Maç |
|---|---|---|---|
""" + "\n".join(f"| {k['outcome']} | {k['predicted']} | {k['observed']} | {k['n']} |" for k in kalibrasyon) + """

## Sınırlar
- Kadro bilgisi (sakat/cezalı oyuncular, rotasyon) modele girmez; rakip analizi sayfası eksikleri ayrıca gösterir.
- Sezon başında, yeni yükselen takımlar ve az maçlı ligler için belirsizlik yüksek (ceza ortalamaya çeker, Elo dengeler).
- Tarafsız saha bilinmiyor; ev sahibi avantajı her maçta uygulanır.
- Farklı liglerden takımlarda sadece Elo kullanılır; ligler arası Elo farkının güvenilirliği Avrupa kupası maç sayısına bağlıdır.
""",
        encoding="utf-8",
    )


def main():
    with ingest_run("features", "match_model") as run:
        df = veri()
        print(f"{len(df):,} lig maçı, {df.lig.nunique()} lig")

        ayar, tablo, test, ligler_metrik, kalibrasyon = dogrula(df)
        print(json.dumps(test, indent=2))

        ligler, elo = uretim_egit(df, ayar)
        kaydet(ligler)
        meta_yaz(AD, {
            "settings": ayar, "test_season": TEST_SEZONU, "validation_season": DOGRULAMA_SEZONU,
            "metrics": test, "per_league": ligler_metrik,
            "elo": {"home_goals": elo["home_goals"], "away_goals": elo["away_goals"], "home_advantage": IC_SAHA},
            "leagues": {lig: {"mu": p["mu"], "home": p["home"], "rho": p["rho"], "teams": len(p["attack"])}
                        for lig, p in ligler.items()},
        })
        model_karti(ayar, tablo, test, ligler_metrik, kalibrasyon, len(df))
        run.ok(len(df))

    print(f"{len(ligler)} lig modellendi → models/{AD}.json, docs/models/match_prediction.md")


# ---------------- tahmin (API) ----------------

def tahmin(ev, dep, model=None):
    """ev / dep: {'key', 'elo', 'league', 'attack', 'defence'} (attack/defence yoksa None).

    Dönen: olasılıklar, gol beklentileri, en olası skorlar, kullanılan yöntem.
    """

    model = model or meta_oku(AD)
    if model is None:
        return None

    e = model["elo"]
    fark = (ev["elo"] - dep["elo"] + e["home_advantage"]) / 400.0
    m_elo = skor_matrisi(np.exp(e["home_goals"][0] + e["home_goals"][1] * fark),
                         np.exp(e["away_goals"][0] + e["away_goals"][1] * fark))
    lig = model["leagues"].get(ev["league"]) if ev["league"] == dep["league"] else None
    yontem = "elo"
    m = m_elo

    if lig and ev["attack"] is not None and dep["attack"] is not None:
        lam = np.exp(lig["mu"] + lig["home"] + ev["attack"] - dep["defence"])
        mu = np.exp(lig["mu"] + dep["attack"] - ev["defence"])
        a = model["settings"]["a"]
        m = a * skor_matrisi(lam, mu, lig["rho"]) + (1 - a) * m_elo
        yontem = "blend"

    p = sonuc_olasiligi(m)
    goller = np.arange(MAX_GOL + 1)
    skorlar = sorted(((float(m[i, j]), int(i), int(j)) for i in range(6) for j in range(6)), reverse=True)[:5]

    return {
        "method": yontem,
        "home_win": round(float(p[0]), 4), "draw": round(float(p[1]), 4), "away_win": round(float(p[2]), 4),
        "home_xg": round(float((m.sum(axis=1) * goller).sum()), 2),
        "away_xg": round(float((m.sum(axis=0) * goller).sum()), 2),
        "over_2_5": round(float(sum(m[i, j] for i in goller for j in goller if i + j > 2)), 4),
        "btts": round(float(m[1:, 1:].sum()), 4),
        "scores": [{"home": i, "away": j, "p": round(pr, 4)} for pr, i, j in skorlar],
    }


if __name__ == "__main__":
    main()
