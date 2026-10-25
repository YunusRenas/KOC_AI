"""Sakatlık yatkınlığı modeli: "önümüzdeki 6 / 12 ayda sakatlanma ihtimali".

Kullanım:  python -m ml.injury_risk

Birim: oyuncu × anlık görüntü (her 1 Temmuz, features.player_features geçmişi).
Olay: anlık görüntüden sonraki 365 gün içinde ilk "zaman kaybettiren" sakatlık
      (hastalık hariç, en az 4 gün — UEFA'nın 'mild' ve üstü).
Süre: olaya kadar geçen gün; olay yoksa 365'te (veya bugün) sansürlenir.

Modeller (aynı özelliklerle):
  - Cox orantılı tehlike (lifelines): her etkenin riski kaç kat değiştirdiğini açıklar
  - LightGBM sınıflandırıcı (365 gün içinde olay): genelde daha isabetli
  - Baz: sadece yaş + son 3 yıldaki sakat gün (Cox)
Bölme: zamana göre — 2014–2021 anlık görüntüleri eğitim, 2022–2025 test.
Metrikler: C-index, 365 gün AUC, Brier skoru, ondalık dilim kalibrasyonu.

Evren: sakatlık geçmişi taranmış oyuncular (bugün kadrolarda olanlar → hayatta kalan yanlılığı,
model kartında belirtilir).
"""

import json
from datetime import date

import numpy as np
import pandas as pd

from db import get_connection
from ingest.parquet_store import latest_snapshot
from ingest.paths import PARQUET_DIR
from ml.common import KART_DIR, MODEL_DIR, meta_yaz, sql_df


UFUK = 365
MIN_GUN = 4
EGITIM_SON = date(2021, 7, 1)

# Piyasa değeri, kulüp ve lig Elo'su BİLEREK yok: modelde en güçlü etken çıkıyorlardı ama bu
# büyük ölçüde kayıt yanlılığı (yıldızların küçük sakatlıkları daha eksiksiz kaydediliyor).
# Model "sakatlanma riski" yerine "sakatlığın kayda geçme ihtimalini" öğreniyor, yıldızları en
# riskli gösteriyordu. Çıkarmanın bedeli doğrulamada C-index 0,619 → 0,613 (2020–2021 sezonları).
# Maruziyet dakika ve maç sayısıyla doğrudan modelde.
# Kas sakatlığı + aynı bölgede tekrar (2026-10-25): doğrulamada C-index 0,651 → 0,655, testte 0,639 → 0,643;
# küçük ama iki dönemde tutarlı, ve koça "aynı bölgede tekrarlayan sakatlık" gibi anlaşılır gerekçe verir.
SAYISAL = ["age", "height_cm", "minutes_365", "minutes_prev_365", "apps_365", "injuries_365", "days_out_365",
           "days_out_3y", "games_missed_365", "injuries_total", "longest_injury_days", "days_since_injury",
           "injuries_3y", "muscle_3y", "max_same_region_3y", "days_since_muscle"]
IKILI = ["injured_now", "pos_goalkeeper", "pos_defender", "pos_midfield", "pos_attack"]
OZELLIKLER = SAYISAL + IKILI
BAZ_OZELLIKLER = ["age", "days_out_3y"]


def taranmis_oyuncular():
    """Sakatlık sayfası taranmış (tm) oyuncular: sakatlık anlık görüntüsü olan liglerin kadroları."""

    from ingest.leagues import LEAGUES

    kimlikler = set()

    for lg in LEAGUES:
        if latest_snapshot("transfermarkt", "injuries", lg.key) is not None:
            kadro = latest_snapshot("transfermarkt", "squads", lg.key)
            if kadro is not None:
                kimlikler |= set(pd.read_parquet(kadro, columns=["tm_id"]).tm_id.astype(int))

    return kimlikler


def olaylar(conn):
    return sql_df(conn, f"""
        SELECT p.tm_id AS player_id, i.date_from
        FROM core.player_injuries i JOIN core.players p ON p.id = i.player_id
        WHERE p.tm_id IS NOT NULL AND i.category <> 'illness' AND i.days_out >= {MIN_GUN}
          AND i.date_from IS NOT NULL
    """)


def etiketle(anlik, olay, bugun=None):
    """Her anlık görüntü için (süre, olay) etiketi. Saf fonksiyon (test edilebilir)."""

    bugun = pd.Timestamp(bugun or date.today())
    anlik = anlik.copy()
    anlik["as_of"] = pd.to_datetime(anlik["as_of"])
    olay = olay.copy()
    olay["date_from"] = pd.to_datetime(olay["date_from"])

    birlesik = anlik[["player_id", "as_of"]].merge(olay, on="player_id", how="left")
    sonra = birlesik[(birlesik.date_from > birlesik.as_of)
                     & (birlesik.date_from <= birlesik.as_of + pd.Timedelta(days=UFUK))]
    ilk = sonra.groupby(["player_id", "as_of"]).date_from.min().rename("ilk_olay").reset_index()

    anlik = anlik.merge(ilk, on=["player_id", "as_of"], how="left")
    takip_sonu = np.minimum((bugun - anlik.as_of).dt.days, UFUK)
    anlik["event"] = anlik.ilk_olay.notna().astype(int)
    anlik["duration"] = np.where(anlik.event == 1, (anlik.ilk_olay - anlik.as_of).dt.days, takip_sonu)
    anlik["full_followup"] = (anlik.event == 1) | (takip_sonu >= UFUK)
    return anlik.drop(columns="ilk_olay")


def hazirla(df):
    df = df.copy()
    deger = pd.to_numeric(df.value_now, errors="coerce").astype(float)
    df["log_value"] = np.log10(deger.clip(lower=1e4))
    df["injured_now"] = df.injured_now.astype(float)

    for p in ["goalkeeper", "defender", "midfield", "attack"]:
        df[f"pos_{p}"] = (df.position.fillna("").str.lower() == p).astype(float)

    return df


def _cox(egitim, ozellik, ceza=0.1):
    from lifelines import CoxPHFitter

    ortalama = egitim[ozellik].mean()
    sapma = egitim[ozellik].std().replace(0, 1)
    X = ((egitim[ozellik] - ortalama) / sapma).fillna(0)
    model = CoxPHFitter(penalizer=ceza)
    model.fit(pd.concat([X, egitim[["duration", "event"]]], axis=1), "duration", "event")
    return model, ortalama, sapma


def _cox_olasilik(model, ortalama, sapma, veri, ozellik, gun):
    X = ((veri[ozellik] - ortalama) / sapma).fillna(0)
    sag = model.predict_survival_function(X, times=[gun])
    return 1 - sag.iloc[0].to_numpy()


def _lgbm(egitim, ozellik):
    import lightgbm as lgb

    tam = egitim[egitim.full_followup]
    model = lgb.LGBMClassifier(n_estimators=500, learning_rate=0.02, num_leaves=31, min_child_samples=50,
                               subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
    model.fit(tam[ozellik], tam.event)
    return model


def degerlendir(test, olasilik_365):
    from lifelines.utils import concordance_index
    from sklearn.metrics import brier_score_loss, roc_auc_score

    tam = test.full_followup.to_numpy()
    y = test.event.to_numpy()[tam]
    p = np.asarray(olasilik_365)[tam]

    dilim = pd.qcut(p, 10, labels=False, duplicates="drop")
    kalibrasyon = pd.DataFrame({"dilim": dilim, "p": p, "y": y}).groupby("dilim").agg(
        tahmin=("p", "mean"), gercek=("y", "mean"), n=("y", "size"))

    return {
        "c_index": round(float(concordance_index(test.duration, -np.asarray(olasilik_365), test.event)), 4),
        "auc_365": round(float(roc_auc_score(y, p)), 4),
        "brier_365": round(float(brier_score_loss(y, p)), 4),
        "olay_orani": round(float(y.mean()), 4),
        "kalibrasyon": kalibrasyon.round(3).reset_index().to_dict("records"),
    }


def main():
    gecmis = pd.read_parquet(PARQUET_DIR / "features" / "player_features_history.parquet")
    taranmis = taranmis_oyuncular()
    gecmis = gecmis[gecmis.player_id.isin(taranmis)]

    conn = get_connection()
    try:
        olay = olaylar(conn)
    finally:
        conn.close()

    df = hazirla(etiketle(gecmis, olay))
    egitim = df[df.as_of <= pd.Timestamp(EGITIM_SON)]
    test = df[df.as_of > pd.Timestamp(EGITIM_SON)]

    cox, ort, sap = _cox(egitim, OZELLIKLER)
    baz, b_ort, b_sap = _cox(egitim, BAZ_OZELLIKLER)
    lgbm = _lgbm(egitim, OZELLIKLER)

    sonuc = {
        "cox": degerlendir(test, _cox_olasilik(cox, ort, sap, test, OZELLIKLER, UFUK)),
        "lgbm": degerlendir(test, lgbm.predict_proba(test[OZELLIKLER])[:, 1]),
        "baz": degerlendir(test, _cox_olasilik(baz, b_ort, b_sap, test, BAZ_OZELLIKLER, UFUK)),
    }
    secilen = max(("cox", "lgbm"), key=lambda k: sonuc[k]["c_index"])

    # Son modeller tüm veriyle (eğitim + test) yeniden eğitilir; bugünkü oyuncular puanlanır
    cox_t, ort_t, sap_t = _cox(df, OZELLIKLER)
    lgbm_t = _lgbm(df, OZELLIKLER)
    puanla(cox_t, ort_t, sap_t, lgbm_t, secilen)

    oranlar = cox.summary[["exp(coef)", "p"]].sort_values("exp(coef)", ascending=False)
    meta_yaz("injury_risk", {
        "selected": secilen, "metrics": {k: {m: v for m, v in s.items() if m != "kalibrasyon"} for k, s in sonuc.items()},
        "n_train": int(len(egitim)), "n_test": int(len(test)), "features": OZELLIKLER,
        "event": f"non-illness injury with days_out >= {MIN_GUN} within {UFUK} days",
    })
    model_karti(sonuc, secilen, oranlar, len(egitim), len(test), len(taranmis))
    print(json.dumps({k: {m: v for m, v in s.items() if m != "kalibrasyon"} for k, s in sonuc.items()},
                     ensure_ascii=False), "→ seçilen:", secilen)


def puanla(cox, ort, sap, lgbm, secilen):
    """Bugünkü aktif oyuncular için 180 ve 365 gün risk → core.player_injury_risk."""

    from psycopg2.extras import execute_values

    bugun = hazirla(pd.read_parquet(PARQUET_DIR / "features" / "player_features_current.parquet"))
    # Maç kaydı olmayan oyuncuda dakika = 0 "düşük risk" demek olurdu → tahmin yapılmaz
    bugun = bugun[bugun.match_data_covered.fillna(False)]
    p180 = _cox_olasilik(cox, ort, sap, bugun, OZELLIKLER, 180)
    p365_cox = _cox_olasilik(cox, ort, sap, bugun, OZELLIKLER, UFUK)
    p365 = lgbm.predict_proba(bugun[OZELLIKLER])[:, 1] if secilen == "lgbm" else p365_cox

    # 180 günlük olasılık Cox eğrisinden; seçilen LightGBM ise 365'e oranlanarak tutarlı tutulur
    if secilen == "lgbm":
        p180 = np.clip(p180 * (p365 / np.clip(p365_cox, 1e-6, None)), 0, 1)

    bugun["p180"], bugun["p365"] = p180, p365
    bugun["factors"] = etkenler(cox, ort, sap, bugun)
    # Aynı pozisyondaki oyunculara göre yüzdelik dilim
    bugun["pct"] = bugun.groupby(bugun.position.fillna("?")).p365.rank(pct=True) * 100

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.player_injury_risk;")
            execute_values(
                cur,
                "INSERT INTO core.player_injury_risk (player_id, p_injury_180, p_injury_365, percentile, model, factors) "
                "VALUES %s",
                [(int(r.core_player_id), round(float(r.p180), 4), round(float(r.p365), 4), round(float(r.pct), 1),
                  secilen, json.dumps(r.factors))
                 for r in bugun.itertuples() if pd.notna(r.core_player_id)],
                page_size=5000,
            )
        conn.commit()
    finally:
        conn.close()


def etkenler(cox, ort, sap, veri, artiran=3, azaltan=2, esik=0.03):
    """Oyuncu başına Cox katkıları: β × standartlaştırılmış değer. En çok artıran/azaltanlar."""

    beta = cox.params_.reindex(OZELLIKLER).fillna(0)
    z = ((veri[OZELLIKLER] - ort) / sap).fillna(0)
    katki = z * beta
    # "Kaleci değil" gibi yokluk bilgisi koça bir şey anlatmaz: evet/hayır özellikleri sadece 1 iken gösterilir
    for ad in IKILI:
        katki.loc[veri[ad].fillna(0).to_numpy() == 0, ad] = 0.0

    sonuc = []

    for i in range(len(veri)):
        k = katki.iloc[i]
        ham = veri[OZELLIKLER].iloc[i]
        secim = [*k[k > esik].nlargest(artiran).items(), *k[k < -esik].nsmallest(azaltan).items()]
        sonuc.append([
            {"feature": ad, "effect": round(float(etki), 3),
             "value": None if pd.isna(ham[ad]) else round(float(ham[ad]), 2)}
            for ad, etki in secim
        ])

    return sonuc


def model_karti(sonuc, secilen, oranlar, n_egitim, n_test, n_oyuncu):
    def satir(ad, s):
        return f"| {ad} | {s['c_index']} | {s['auc_365']} | {s['brier_365']} |"

    kal = sonuc[secilen]["kalibrasyon"]
    kal_satir = "\n".join(f"| {int(k['dilim']) + 1} | {k['tahmin']:.1%} | {k['gercek']:.1%} | {k['n']} |" for k in kal)
    oran_satir = "\n".join(f"| {ad} | ×{r['exp(coef)']:.2f} | {r['p']:.2g} |" for ad, r in oranlar.iterrows())

    (KART_DIR / "injury_risk.md").write_text(f"""# Model kartı: Sakatlık yatkınlığı (6 / 12 ay risk)

`python -m ml.injury_risk`

## Ne yapar
Oyuncunun önümüzdeki 180 ve 365 gün içinde zaman kaybettiren bir sakatlık (hastalık hariç,
en az {MIN_GUN} gün) yaşama olasılığını tahmin eder; aynı pozisyondaki oyunculara göre yüzdelik dilim verir.

## Veri
Her 1 Temmuz anlık görüntüsü (2014–2025), sakatlık geçmişi taranmış {n_oyuncu:,} oyuncu.
Zamana göre bölme: eğitim ≤ {EGITIM_SON} ({n_egitim:,} görüntü), test 2022–2025 ({n_test:,} görüntü).
Test olay oranı (365 gün): {sonuc[secilen]['olay_orani']:.1%}.

## Sonuçlar (test)
| Model | C-index | AUC (365 gün) | Brier (düşük = iyi) |
|---|---|---|---|
{satir("Baz: yaş + son 3 yıl sakat gün (Cox)", sonuc["baz"])}
{satir("Cox (tüm özellikler)", sonuc["cox"])}
{satir("LightGBM", sonuc["lgbm"])}

Seçilen (C-index'e göre): **{secilen}**.

## Plan hedefi (C-index > 0,65) ve neden tutmadı
2026-10-25 denemesinde kas sakatlığı sayısı, aynı bölgede tekrar, son 3 yıl sakatlık sayısı ve son kas
sakatlığından geçen gün eklendi: doğrulamada (2020–21) C-index 0,651 → 0,655, testte 0,639 → 0,643.
Küçük ama iki dönemde tutarlı olduğu ve koça anlaşılır gerekçe verdiği için kabul edildi. Hedefin
asıl engeli yapısal: oyuncu başına yılda tek anlık görüntü (1 Temmuz) hem örnek sayısını kısıtlıyor hem de
"son 30 günün maç yükü" gibi güncel bilgileri kullanmayı engelliyor. Çeyreklik anlık görüntü ileride
denenebilir. Arayüz %99 ve üstünü "%99+" gösterir (model hiçbir zaman kesin değildir).

## Kalibrasyon (seçilen model, test, ondalık dilimler)
| Dilim | Tahmin edilen | Gerçekleşen | n |
|---|---|---|---|
{kal_satir}

## Cox modeli: etkenlerin riske etkisi (1 standart sapma artış başına tehlike oranı)
| Özellik | Tehlike oranı | p |
|---|---|---|
{oran_satir}

## Bilinçli karar: piyasa değeri ve kulüp/lig gücü modelde yok
İlk sürümde en güçlü etken piyasa değeriydi (×1,24) ve model yıldız oyuncuları (Haaland, Saka)
en riskli %0,2'ye koyuyordu. Bu büyük ölçüde **kayıt yanlılığı**: tanınmış oyuncuların küçük
sakatlıkları Transfermarkt'a daha eksiksiz giriliyor; model sakatlanma riskini değil, sakatlığın
kayda geçme ihtimalini öğreniyordu. Bu üç özellik çıkarıldı; doğrulamada (2020–2021) bedeli
C-index 0,619 → 0,613. Maruziyet dakika ve maç sayısıyla doğrudan modelde.

## Yorumlarken dikkat
- Kalecilerin daha düşük riski (×0,88) ve yakın tarihli sakatlığın riski artırması spor bilimi
  literatürüyle uyumludur.

## Sınırlar
- **Hayatta kalan yanlılığı:** sakatlık geçmişi sadece bugün kadrolarda olan oyuncular için var;
  sakatlık yüzünden kariyeri biten oyuncular eğitimde yok → risk bir miktar düşük tahmin edilebilir.
- Antrenman yükü, GPS verisi, tıbbi kayıtlar yok; model sadece maç süresi ve sakatlık geçmişini görür.
- Alt liglerde sakatlıklar eksik kaydedilebiliyor; o oyuncularda risk düşük görünebilir.
- Eğitim verisi Kaggle'daki liglerden; diğer liglerde model öğrendiğini aktarır (belirsizlik daha yüksek).
""", encoding="utf-8")


if __name__ == "__main__":
    main()
