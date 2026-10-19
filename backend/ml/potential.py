"""Potansiyel modeli: 23 yaş altı oyuncunun 2 yılda değer artışı.

Kullanım:  python -m ml.potential

Hedef: log10(değer_2y / değer_şimdi). değer_2y = anlık görüntüden 1–2 yıl sonraki son değerleme.
Model: LightGBM. Baz: eğitimde yaşa (tam yıl) göre ortanca artış.
Bölme: zamana göre — 2014–2021 anlık görüntüleri eğitim, 2022–2024 test.
Metrikler: Spearman sıra korelasyonu (asıl ölçüt: gençleri doğru sıralamak), log10 MAE,
           "ilk %10 isabeti": model en yüksek potansiyel dediği %10'un kaçı gerçekte en çok
           değerlenen %25'te.

Girdiler: yaş, oynama süresi, üretim, lig/kulüp gücü + GEÇMİŞ değer seviyesi ve trendi
(o tarihte biliniyor, meşru). Sakatlık geçmişi yok (bugünkü kadrolara özgü, yanlı).
"""

import json

import duckdb
import numpy as np
import pandas as pd

from db import get_connection
from ingest.paths import PARQUET_DIR
from ml.common import KART_DIR, MODEL_DIR, meta_yaz


MAX_YAS = 23
MIN_DEGER = 25_000
EGITIM_SON = pd.Timestamp("2021-07-01")
TEST_SON = pd.Timestamp("2024-07-01")

KATEGORIK = ["position", "foot"]
SAYISAL = ["age", "height_cm", "minutes_365", "minutes_prev_365", "apps_365", "ga_p90", "ga_p90_prev",
           "league_elo", "club_elo", "log_value", "value_log_change_1y", "value_log_slope_2y",
           "value_to_max", "transfers_3y"]
OZELLIKLER = KATEGORIK + SAYISAL


def iki_yil_sonraki_deger(anlik):
    """Her (oyuncu, as_of) için (as_of+365, as_of+730] aralığındaki son değerleme."""

    con = duckdb.connect()
    con.register("anlik", anlik[["player_id", "as_of"]])
    sonuc = con.execute(
        f"""
        SELECT a.player_id, a.as_of, arg_max(v.market_value_in_eur, v.date) AS value_2y
        FROM anlik a
        JOIN '{(PARQUET_DIR / "kaggle_tm" / "player_valuations.parquet").as_posix()}' v
          ON v.player_id = a.player_id
         AND v.date > a.as_of + INTERVAL 365 DAY AND v.date <= a.as_of + INTERVAL 730 DAY
        GROUP BY 1, 2
        """
    ).df()
    con.close()
    return sonuc


def hazirla(df, kategoriler=None):
    df = df.copy()
    df["as_of"] = pd.to_datetime(df["as_of"])
    deger = pd.to_numeric(df.value_now, errors="coerce").astype(float)
    df["log_value"] = np.log10(deger.clip(lower=1e4))
    df["value_to_max"] = deger / pd.to_numeric(df.value_max, errors="coerce").astype(float)

    for k in KATEGORIK:
        df[k] = pd.Categorical(df[k].fillna("unknown").astype(str), categories=(kategoriler or {}).get(k))

    return df


def veri():
    g = pd.read_parquet(PARQUET_DIR / "features" / "player_features_history.parquet")
    g = g[(g.age <= MAX_YAS) & (g.value_now >= MIN_DEGER)].copy()
    g["as_of"] = pd.to_datetime(g["as_of"])
    g = g[g.as_of <= TEST_SON]

    etiket = iki_yil_sonraki_deger(g)
    etiket["as_of"] = pd.to_datetime(etiket["as_of"])
    g = g.merge(etiket, on=["player_id", "as_of"], how="inner")
    g["y"] = np.log10(g.value_2y.clip(lower=1e4) / g.value_now.astype(float))
    return hazirla(g)


def _model():
    import lightgbm as lgb

    return lgb.LGBMRegressor(n_estimators=800, learning_rate=0.03, num_leaves=31, min_child_samples=40,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)


def metrikler(tahmin, gercek):
    from scipy.stats import spearmanr

    tahmin, gercek = np.asarray(tahmin), np.asarray(gercek)
    ust10 = tahmin >= np.quantile(tahmin, 0.9)
    gercek_ust25 = gercek >= np.quantile(gercek, 0.75)

    return {
        "spearman": round(float(spearmanr(tahmin, gercek).statistic), 4),
        "mae_log10": round(float(np.mean(np.abs(tahmin - gercek))), 4),
        "ilk10_isabeti": round(float(gercek_ust25[ust10].mean()), 4),   # rastgele seçim: 0.25
    }


def egit(df):
    egitim = df[df.as_of <= EGITIM_SON]
    test = df[df.as_of > EGITIM_SON]

    model = _model()
    model.fit(egitim[OZELLIKLER], egitim.y)

    yas_ortanca = egitim.groupby(egitim.age.astype(int)).y.median()
    baz = test.age.astype(int).map(yas_ortanca).fillna(egitim.y.median())

    return model, {
        "egitim": int(len(egitim)), "test": int(len(test)),
        "model": metrikler(model.predict(test[OZELLIKLER]), test.y),
        "baz_yas": metrikler(baz, test.y),
    }


def puanla(model, kategoriler):
    from psycopg2.extras import execute_values

    from ml.market_value import shap_etkenleri  # aynı biçim: [{"feature","effect_log10","value"}]

    bugun = pd.read_parquet(PARQUET_DIR / "features" / "player_features_current.parquet")
    bugun = bugun[(bugun.age <= MAX_YAS) & (bugun.value_now >= MIN_DEGER) & bugun.core_player_id.notna()
                  & bugun.match_data_covered.fillna(False)]
    bugun = hazirla(bugun, kategoriler)

    X = bugun[OZELLIKLER]
    artis = model.predict(X)
    yuzdelik = pd.Series(artis).rank(pct=True).to_numpy() * 100

    etken = shap_etkenleri(model, X)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.player_potential;")
            execute_values(
                cur,
                "INSERT INTO core.player_potential "
                "(player_id, value_now_eur, value_2y_eur, growth_factor, percentile, factors) VALUES %s",
                [(int(r.core_player_id), int(r.value_now), int(round(r.value_now * 10 ** a, -3)),
                  round(float(10 ** a), 3), round(float(p), 1), json.dumps(e))
                 for r, a, p, e in zip(bugun.itertuples(), artis, yuzdelik, etken)],
                page_size=5000,
            )
        conn.commit()
    finally:
        conn.close()

    return len(bugun)


def main():
    df = veri()
    model, sonuc = egit(df)

    son = _model()
    son.fit(df[OZELLIKLER], df.y)
    kategoriler = {k: list(df[k].cat.categories) for k in KATEGORIK}
    n = puanla(son, kategoriler)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    son.booster_.save_model(str(MODEL_DIR / "potential.txt"))
    meta_yaz("potential", {"metrics": sonuc, "features": OZELLIKLER, "categories": kategoriler})

    m, b = sonuc["model"], sonuc["baz_yas"]
    (KART_DIR / "potential.md").write_text(f"""# Model kartı: Potansiyel (23 yaş altı, 2 yıllık değer artışı)

`python -m ml.potential`

## Ne yapar
23 yaş ve altı oyuncunun piyasa değerinin 2 yıl içinde kaç katına çıkacağını tahmin eder;
aynı yaş grubundaki oyunculara göre potansiyel yüzdelik dilimi verir.

## Veri ve bölme
Her 1 Temmuz anlık görüntüsü (Kaggle ligleri), değeri ≥ {MIN_DEGER:,} €. Etiket: 1–2 yıl sonraki son değerleme.
Eğitim 2014–2021 ({sonuc['egitim']:,}), test 2022–2024 ({sonuc['test']:,}).

## Sonuçlar (test)
| | LightGBM | Baz: yaşa göre ortanca artış |
|---|---|---|
| Spearman sıra korelasyonu | **{m['spearman']}** | {b['spearman']} |
| log10 MAE | **{m['mae_log10']}** | {b['mae_log10']} |
| İlk %10 isabeti (gerçekte en çok değerlenen %25'te) | **{m['ilk10_isabeti']:.1%}** | {b['ilk10_isabeti']:.1%} |

Rastgele seçimde "ilk %10 isabeti" %25 olurdu.

## Sınırlar
- Piyasa değeri artışı = potansiyelin vekili; gerçek gelişim (beceri) değil, piyasanın algısı.
- Değeri çok düşük (25 bin € altı) oyuncular hariç; alt liglerin en genç oyuncuları bu yüzden eksik kalabilir.
- Hayatta kalma: 2 yıl sonra değerlemesi olmayan (futbolu bırakan, kayıt dışı lige giden) oyuncular etiketlenemez.

Bugün puanlanan genç oyuncu: {n:,}.
""", encoding="utf-8")

    print(json.dumps(sonuc, ensure_ascii=False))


if __name__ == "__main__":
    main()
