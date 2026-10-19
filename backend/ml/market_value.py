"""Adil piyasa değeri modeli: "bu profildeki bir oyuncu ne kadar etmeli?"

Kullanım:  python -m ml.market_value

Hedef: log10(piyasa değeri) her 1 Temmuz anlık görüntüsünde. Model: LightGBM.
Baz: (pozisyon, yaş grubu, ana lig) ortancası → (pozisyon, yaş grubu) → genel.
Bölme: zamana göre — 2014–2021 eğitim, 2022–2025 test.

BİLEREK girdi olmayanlar (nedenleriyle):
  - Geçmiş değerler ve geçmiş transfer bedeli: model "geçen yılki değer" demeye başlar ve
    ucuz/pahalı oyuncuyu yakalayamaz; amaç fiyattan bağımsız, profile dayalı değer.
  - Sakatlık geçmişi: sadece bugün kadrolarda olan oyuncular için toplandı; geçmiş görüntülerde
    diğer oyuncular "hiç sakatlanmamış" görünür (yanlı öğrenme). Risk, öneri motorunda ayrıca kullanılır.
  - Sözleşme süresi: geçmişi yok (sadece bugün bilinir) → gelecekten sızma olurdu.

Çıktı: models/market_value.txt, models/market_value.json, docs/models/market_value.md,
       core.player_valuation (bugünkü oyuncular: adil değer, piyasa değeri, oran, SHAP etkenleri)
"""

import json

import numpy as np
import pandas as pd

from db import get_connection
from ingest.paths import PARQUET_DIR
from ml.common import KART_DIR, MODEL_DIR, meta_yaz


EGITIM_SON = pd.Timestamp("2021-07-01")
MIN_DEGER = 25_000
MIN_DAKIKA_TAHMIN = 450     # bugünkü oyuncuya adil değer için son yılda en az 5 tam maç

KATEGORIK = ["position", "sub_position", "foot"]
SAYISAL = ["age", "height_cm", "minutes_365", "minutes_prev_365", "apps_365", "goals_p90", "assists_p90",
           "ga_p90", "ga_p90_prev", "cards_p90", "days_since_match", "league_elo", "club_elo",
           "transfers_3y", "days_since_transfer"]
OZELLIKLER = KATEGORIK + SAYISAL


def yas_grubu(yas):
    return pd.cut(yas, [0, 21, 24, 27, 30, 99], labels=["≤21", "22-24", "25-27", "28-30", "31+"])


def hazirla(df, kategoriler=None):
    """Model girdisi. kategoriler: eğitimdeki kategori listeleri (tahminde aynı kodlama için)."""

    df = df.copy()
    df["as_of"] = pd.to_datetime(df["as_of"])

    for k in KATEGORIK:
        df[k] = df[k].fillna("unknown").astype(str)
        df[k] = pd.Categorical(df[k], categories=(kategoriler or {}).get(k))

    return df


def veri():
    df = pd.read_parquet(PARQUET_DIR / "features" / "player_features_history.parquet")
    df = df[(df.value_now >= MIN_DEGER) & (df.minutes_365 > 0)].copy()
    df["y"] = np.log10(df.value_now.astype(float))
    return hazirla(df)


def baz_tahmin(egitim, test):
    egitim = egitim.assign(yg=yas_grubu(egitim.age).astype(str))
    test = test.assign(yg=yas_grubu(test.age).astype(str))

    uclu = egitim.groupby(["position", "yg", "main_league"], observed=True).y.median()
    ikili = egitim.groupby(["position", "yg"], observed=True).y.median()
    genel = egitim.y.median()

    return np.array([
        uclu.get((p, a, l), ikili.get((p, a), genel))
        for p, a, l in zip(test.position.astype(str), test.yg, test.main_league)
    ])


def _model():
    import lightgbm as lgb

    return lgb.LGBMRegressor(
        n_estimators=1200, learning_rate=0.03, num_leaves=63, min_child_samples=40,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1,
    )


def metrikler(tahmin_log, gercek_log):
    hata = np.abs(tahmin_log - gercek_log)
    oran = 10 ** (tahmin_log - gercek_log)

    return {
        "mae_log10": round(float(hata.mean()), 4),
        "ortalama_kat_hata": round(float(10 ** hata.mean()), 3),          # ×1.5 = ortalama %50 sapma
        "medyan_mutlak_yuzde_hata": round(float(np.median(np.abs(oran - 1)) * 100), 1),
        "yuzde50_icinde": round(float(np.mean((oran >= 1 / 1.5) & (oran <= 1.5))), 4),
    }


def egit(df):
    egitim = df[df.as_of <= EGITIM_SON]
    test = df[df.as_of > EGITIM_SON]

    model = _model()
    model.fit(egitim[OZELLIKLER], egitim.y)

    sonuc = {
        "egitim": int(len(egitim)), "test": int(len(test)),
        "model": metrikler(model.predict(test[OZELLIKLER]), test.y.to_numpy()),
        "baz": metrikler(baz_tahmin(egitim, test), test.y.to_numpy()),
    }

    onem = sorted(zip(OZELLIKLER, model.booster_.feature_importance("gain")), key=lambda x: -x[1])
    return model, sonuc, onem


def shap_etkenleri(model, X, adet=4):
    """LightGBM'in kendi SHAP değerleri (pred_contrib) → oyuncu başına en etkili özellikler.

    Özellik adları X'in sütunlarından okunur; kategorik sütunların değeri metin olarak yazılır.
    """

    katki = model.booster_.predict(X, pred_contrib=True)[:, :-1]   # son sütun: taban değer
    adlar = list(X.columns)
    kategorik = {ad for ad in adlar if isinstance(X[ad].dtype, pd.CategoricalDtype)}
    sonuc = []

    for i in range(len(X)):
        sira = np.argsort(-np.abs(katki[i]))[:adet]
        sonuc.append([
            {"feature": adlar[j], "effect_log10": round(float(katki[i, j]), 3),
             "value": None if pd.isna(X.iloc[i, j]) else (str(X.iloc[i, j]) if adlar[j] in kategorik
                                                         else round(float(X.iloc[i, j]), 2))}
            for j in sira
        ])

    return sonuc


def guven_seviyesi(r):
    """Tahminin dayandığı bilgilerin tamlığına göre: high / medium / low."""

    # Kulüp gücü eksikse model onu "zayıf kulüp" sanar → tahmin güvenilmez
    if pd.isna(r.club_elo) or r.minutes_365 < MIN_DAKIKA_TAHMIN:
        return "low"

    # Son yılda başka ligde oynamış (yeni transfer): profili yeni ligini henüz yansıtmıyor
    yeni_transfer = pd.notna(r.current_league) and pd.notna(r.main_league) and r.current_league != r.main_league

    if pd.notna(r.league_elo) and r.minutes_365 >= 900 and not yeni_transfer:
        return "high"

    return "medium"


def puanla(model, kategoriler):
    from psycopg2.extras import execute_values

    bugun = pd.read_parquet(PARQUET_DIR / "features" / "player_features_current.parquet")
    bugun = hazirla(bugun, kategoriler)
    # Son 2 yılda hiç maç kaydı olmayan oyuncu için tahmin yok ("veri yetersiz"): model
    # 0 dakikayı "oynamıyor" sanıp anlamsız düşük değer üretir (ör. oyuncu kaydı olmayan ligler)
    bugun = bugun[bugun.core_player_id.notna() & bugun.match_data_covered.fillna(False)
                  & (bugun.minutes_365 >= MIN_DAKIKA_TAHMIN)]

    X = bugun[OZELLIKLER]
    adil = 10 ** model.predict(X)
    etken = shap_etkenleri(model, X)
    guven = [guven_seviyesi(r) for r in bugun.itertuples()]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.player_valuation;")
            execute_values(
                cur,
                "INSERT INTO core.player_valuation "
                "(player_id, fair_value_eur, market_value_eur, ratio, factors, confidence) VALUES %s",
                [(int(r.core_player_id), int(round(a, -3)),
                  None if pd.isna(r.value_now) else int(r.value_now),
                  None if pd.isna(r.value_now) or not r.value_now else round(float(a / r.value_now), 3),
                  json.dumps(e), g)
                 for r, a, e, g in zip(bugun.itertuples(), adil, etken, guven)],
                page_size=5000,
            )
        conn.commit()
    finally:
        conn.close()

    return len(bugun)


def main():
    df = veri()
    model, sonuc, onem = egit(df)

    # Son model tüm veriyle; bugünkü oyuncular aynı kategori kodlamasıyla puanlanır
    son = _model()
    son.fit(df[OZELLIKLER], df.y)
    kategoriler = {k: list(df[k].cat.categories) for k in KATEGORIK}
    n = puanla(son, kategoriler)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    son.booster_.save_model(str(MODEL_DIR / "market_value.txt"))
    meta_yaz("market_value", {"metrics": sonuc, "features": OZELLIKLER, "categories": kategoriler,
                              "train_until": str(EGITIM_SON.date())})

    toplam = sum(v for _, v in onem) or 1
    onem_satir = "\n".join(f"| {k} | {100 * v / toplam:.1f}% |" for k, v in onem)
    m, b = sonuc["model"], sonuc["baz"]
    (KART_DIR / "market_value.md").write_text(f"""# Model kartı: Adil piyasa değeri

`python -m ml.market_value`

## Ne yapar
Oyuncunun profiline (yaş, pozisyon, oynama süresi, üretim, lig ve kulüp gücü) göre "olması
gereken" piyasa değerini tahmin eder. Adil değer / piyasa değeri > 1 → değerinin altında.

## Bilinçli dışarıda bırakılanlar
- **Geçmiş değerler ve transfer bedeli:** model "geçen yılki değer" demeye başlar, ucuz/pahalı
  oyuncuyu yakalayamaz.
- **Sakatlık geçmişi:** sadece bugünkü kadrolar için toplandı → geçmiş verilerde yanlı.
- **Sözleşme süresi:** geçmişi yok → gelecekten sızma.

## Veri ve bölme
Her 1 Temmuz anlık görüntüsü (Kaggle ligleri), değeri ≥ {MIN_DEGER:,} € ve son yılda maç oynamış oyuncular.
Eğitim 2014–2021 ({sonuc['egitim']:,}), test 2022–2025 ({sonuc['test']:,}).

## Sonuçlar (test)
| | LightGBM | Baz: pozisyon × yaş × lig ortancası |
|---|---|---|
| Ortalama log10 hata | **{m['mae_log10']}** | {b['mae_log10']} |
| Ortalama kat hata | **×{m['ortalama_kat_hata']}** | ×{b['ortalama_kat_hata']} |
| Ortanca mutlak % hata | **%{m['medyan_mutlak_yuzde_hata']}** | %{b['medyan_mutlak_yuzde_hata']} |
| ±%50 içinde | **{m['yuzde50_icinde']:.1%}** | {b['yuzde50_icinde']:.1%} |

## Özellik önemi (kazanç)
| Özellik | Pay |
|---|---|
{onem_satir}

## Güven seviyesi (bugünkü tahminler)
- **high:** lig ve kulüp Elo'su var, son yılda 900+ dk, aynı ligde oynuyor
- **medium:** kulüp Elo'su var, 450+ dk (lig Elo'su eksik ya da yeni transfer)
- **low:** kulüp Elo'su yok → model eksik kulüp gücünü "zayıf kulüp" sanar, tahmin güvenilmez
450 dakikadan az oynamış ya da ligi maç verisiyle kapsanmayan oyuncuya tahmin üretilmez.

## Bilinen etki: Süper Lig
Süper Lig oyuncuları yüksek güvenli tahminlerde sistematik olarak "piyasa değerinin altında adil
değer" alıyor. Elo, Süper Lig'i transfer tabanlı yöntemden daha düşük değerlendiriyor
(bkz. league_coefficient.md); lig gücü iki yöntemle birleştirildiğinde bu etki yeniden ölçülecek.

## Sınırlar
- Eğitim verisi Kaggle'daki liglerden; diğer ligler (2. ligler, küçük Balkan ligleri) için model
  öğrendiğini aktarır, hata daha büyük olabilir.
- Piyasa değeri Transfermarkt topluluk tahminidir, gerçek transfer bedeli değil.
- Pozisyona özel ileri istatistikler (xG, pas, ikili) sadece güncel sezon için var; geçmişte
  olmadığı için bu modelde kullanılamıyor.

Bugün puanlanan oyuncu: {n:,}.
""", encoding="utf-8")

    print(json.dumps(sonuc, ensure_ascii=False))


if __name__ == "__main__":
    main()
