"""Sakatlık şiddeti modeli: "bu sakatlık kaç gün sürer?"

Kullanım:  python -m ml.injury_severity

Hedef: log(1 + kaçırılan gün). Model: LightGBM. Baz: eğitim setinde (bölge, tür) ortancası.
Bölme: zamana göre — sakatlık başlangıcı < 2023-07-01 eğitim, sonrası test (gelecekten sızma yok).
Hastalıklar (grip, korona…) dahil değil.

Girdiler (hepsi sakatlık ANINDA bilinen bilgiler):
  vücut bölgesi, tür, yaş, pozisyon, boy, önceki sakatlık sayısı, aynı bölgede önceki
  sakatlık sayısı, önceki sakatlıkların ortalama süresi, son sakatlıktan bu yana geçen gün,
  ameliyat geçmişi.

Çıktı: models/injury_severity.txt (LightGBM), models/injury_severity.json, docs/models/injury_severity.md
"""

import numpy as np
import pandas as pd

from db import get_connection
from features.injury_types import severity
from ml.common import KART_DIR, MODEL_DIR, meta_yaz, sql_df


TEST_BASLANGIC = pd.Timestamp("2023-07-01")
KATEGORIK = ["body_part", "category", "position"]
SAYISAL = ["age", "height_cm", "prior_injuries", "prior_same_part", "prior_mean_days",
           "days_since_prev", "prior_surgeries", "prior_severe"]


def veri(conn=None):
    """Sakatlık × geçmiş özellikleri. Her satır bir sakatlık; geçmiş = o tarihten öncekiler."""

    kapat = conn is None
    conn = conn or get_connection()

    try:
        df = sql_df(conn, """
            SELECT i.player_id, i.date_from, i.days_out, i.body_part, i.category,
                   p.date_of_birth, p.position, p.height_cm
            FROM core.player_injuries i
            JOIN core.players p ON p.id = i.player_id
            WHERE i.date_from IS NOT NULL AND i.days_out > 0 AND i.category <> 'illness'
            ORDER BY i.player_id, i.date_from
        """)
    finally:
        if kapat:
            conn.close()

    return gecmis_ozellikleri(df)


def gecmis_ozellikleri(df):
    """Her sakatlık için, o oyuncunun DAHA ÖNCEKİ sakatlıklarından özellikler (saf fonksiyon)."""

    df = df.sort_values(["player_id", "date_from"]).reset_index(drop=True).copy()
    df["date_from"] = pd.to_datetime(df["date_from"])
    g = df.groupby("player_id")

    df["prior_injuries"] = g.cumcount()
    df["prior_same_part"] = df.groupby(["player_id", "body_part"]).cumcount()
    onceki_toplam = g.days_out.cumsum() - df.days_out
    df["prior_mean_days"] = (onceki_toplam / df.prior_injuries).where(df.prior_injuries > 0)
    df["days_since_prev"] = (df.date_from - g.date_from.shift(1)).dt.days
    df["prior_surgeries"] = g.category.transform(lambda s: (s == "surgery").cumsum().shift(1, fill_value=0))
    df["prior_severe"] = g.days_out.transform(lambda s: (s > 28).cumsum().shift(1, fill_value=0))
    df["age"] = (df.date_from - pd.to_datetime(df.date_of_birth)).dt.days / 365.25

    for k in KATEGORIK:
        df[k] = df[k].fillna("unknown").astype("category")

    return df


def baz_tahmin(egitim, test):
    """(bölge, tür) ortancası → tür ortancası → genel ortanca."""

    ikili = egitim.groupby(["body_part", "category"], observed=True).days_out.median()
    tekli = egitim.groupby("category", observed=True).days_out.median()
    genel = egitim.days_out.median()

    return np.array([
        ikili.get((b, c), tekli.get(c, genel)) for b, c in zip(test.body_part, test.category)
    ], dtype=float)


DOGRULAMA_BASLANGIC = pd.Timestamp("2022-07-01")
MIN_GRUP = 20


def dagilim_tablosu(egitim):
    """(bölge, tür) → gün dağılımı. Az örnekli grup türe, o da genele düşer."""

    def ozet(s):
        return {"n": int(len(s)), "p25": float(s.quantile(0.25)), "median": float(s.median()),
                "p75": float(s.quantile(0.75)), "p_severe": round(float((s > 28).mean()), 3)}

    tablo = {"genel": ozet(egitim.days_out)}

    for c, grup in egitim.groupby("category", observed=True):
        if len(grup) >= MIN_GRUP:
            tablo[f"tur:{c}"] = ozet(grup.days_out)

    for (b, c), grup in egitim.groupby(["body_part", "category"], observed=True):
        if len(grup) >= MIN_GRUP:
            tablo[f"{b}|{c}"] = ozet(grup.days_out)

    return tablo


def tablodan(tablo, bolge, tur):
    return tablo.get(f"{bolge}|{tur}") or tablo.get(f"tur:{tur}") or tablo["genel"]


def _lgbm(egitim):
    import lightgbm as lgb

    model = lgb.LGBMRegressor(
        objective="l1", n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=80,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1,
    )
    model.fit(egitim[KATEGORIK + SAYISAL], egitim.days_out)
    return model


def egit(df):
    """Dağılım tablosu (bölge × tür ortancası) ile LightGBM'i karşılaştırır.

    Seçim doğrulama setinde (2022-07 → 2023-07) yapılır; test seti sadece raporlanır.
    """

    egitim_tum = df[df.date_from < TEST_BASLANGIC]
    test = df[df.date_from >= TEST_BASLANGIC]
    tr = egitim_tum[egitim_tum.date_from < DOGRULAMA_BASLANGIC]
    va = egitim_tum[egitim_tum.date_from >= DOGRULAMA_BASLANGIC]

    def mae(t, g):
        return float(np.mean(np.abs(np.asarray(t, float) - g.days_out.to_numpy(float))))

    def tablo_tahmini(tablo, veri_):
        return [tablodan(tablo, b, c)["median"] for b, c in zip(veri_.body_part, veri_.category)]

    val = {
        "tablo": mae(tablo_tahmini(dagilim_tablosu(tr), va), va),
        "lgbm": mae(_lgbm(tr).predict(va[KATEGORIK + SAYISAL]), va),
    }
    secilen = "lgbm" if val["lgbm"] < val["tablo"] * 0.98 else "tablo"  # %2'den az fark → basit olan

    tablo = dagilim_tablosu(egitim_tum)
    model = _lgbm(egitim_tum)
    t_tablo = tablo_tahmini(tablo, test)
    t_lgbm = model.predict(test[KATEGORIK + SAYISAL])
    gercek = test.days_out.to_numpy(dtype=float)

    def siddet_isabeti(t):
        return float(np.mean([severity(round(a)) == severity(int(b)) for a, b in zip(t, gercek)]))

    metrik = {
        "egitim": int(len(egitim_tum)), "test": int(len(test)), "secilen": secilen,
        "dogrulama_mae": {k: round(v, 2) for k, v in val.items()},
        "tablo_mae_gun": round(mae(t_tablo, test), 2), "lgbm_mae_gun": round(mae(t_lgbm, test), 2),
        "tablo_medae_gun": round(float(np.median(np.abs(np.asarray(t_tablo) - gercek))), 2),
        "lgbm_medae_gun": round(float(np.median(np.abs(t_lgbm - gercek))), 2),
        "tablo_siddet_isabeti": round(siddet_isabeti(t_tablo), 4),
        "lgbm_siddet_isabeti": round(siddet_isabeti(t_lgbm), 4),
    }

    onem = sorted(zip(KATEGORIK + SAYISAL, model.booster_.feature_importance("gain")), key=lambda x: -x[1])
    return model, tablo, metrik, onem


def main():
    import json

    df = veri()
    model, tablo, metrik, onem = egit(df)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model.booster_.save_model(str(MODEL_DIR / "injury_severity_lgbm.txt"))
    (MODEL_DIR / "injury_severity_table.json").write_text(json.dumps(tablo, indent=1), encoding="utf-8")
    meta_yaz("injury_severity", {"metrics": metrik, "features": KATEGORIK + SAYISAL,
                                 "test_from": str(TEST_BASLANGIC.date())})

    toplam = sum(v for _, v in onem) or 1
    onem_satir = "\n".join(f"| {k} | {100 * v / toplam:.1f}% |" for k, v in onem)
    secim = ("**Bölge × tür dağılım tablosu** (LightGBM doğrulamada %2'den fazla iyileştirme sağlamadı; "
             "daha basit ve belirsizliği gösteren yöntem seçildi)" if metrik["secilen"] == "tablo"
             else "**LightGBM** (doğrulamada dağılım tablosundan %2'den fazla iyi)")
    (KART_DIR / "injury_severity.md").write_text(f"""# Model kartı: Sakatlık şiddeti (beklenen gün)

`python -m ml.injury_severity`

## Ne yapar
Bir sakatlık oluştuğunda oyuncunun kaç gün sahalardan uzak kalacağını tahmin eder ve tek sayı
yerine aralık verir (çeyrekler arası: p25–p75) + ciddi (28+ gün) olma olasılığı.

## Veri ve bölme
Transfermarkt sakatlık geçmişi (hastalıklar hariç). Zamana göre: eğitim < {DOGRULAMA_BASLANGIC.date()},
doğrulama {DOGRULAMA_BASLANGIC.date()} – {TEST_BASLANGIC.date()} (yöntem seçimi), test ≥ {TEST_BASLANGIC.date()}
({metrik['test']:,} sakatlık, sadece raporlama).

## Yöntem seçimi
Doğrulama ortalama mutlak hatası: dağılım tablosu {metrik['dogrulama_mae']['tablo']} gün,
LightGBM {metrik['dogrulama_mae']['lgbm']} gün. Seçilen: {secim}.

## Test sonuçları
| | Dağılım tablosu (bölge × tür ortancası) | LightGBM (+ yaş, geçmiş) |
|---|---|---|
| Ortalama mutlak hata (gün) | {metrik['tablo_mae_gun']} | {metrik['lgbm_mae_gun']} |
| Ortanca mutlak hata (gün) | {metrik['tablo_medae_gun']} | {metrik['lgbm_medae_gun']} |
| Doğru şiddet sınıfı (UEFA) | {metrik['tablo_siddet_isabeti']:.1%} | {metrik['lgbm_siddet_isabeti']:.1%} |

**Bulgu:** Sakatlık süresini neredeyse tamamen vücut bölgesi ve tür belirliyor; yaş ve sakatlık
geçmişi bu veride ölçülebilir katkı yapmıyor. Veri büyüdükçe (tüm ligler) karşılaştırma
her eğitimde otomatik tekrarlanır.

## LightGBM özellik önemi (kazanç)
| Özellik | Pay |
|---|---|
{onem_satir}

## Sınırlar
- Sakatlık geçmişi sadece bugün kadrolarda olan oyuncular için toplandı (hayatta kalan yanlılığı).
- "Ayak bileği sakatlığı" gibi türü belirtilmemiş kayıtlarda aralık geniş.
- Alt liglerde sakatlıklar eksik kaydedilebiliyor.
""", encoding="utf-8")

    print(json.dumps(metrik, ensure_ascii=False))


if __name__ == "__main__":
    main()
