"""Bütün kulüp maçları üzerinde Elo'yu çalıştırır, doğrular ve lig gücünü üretir.

Kullanım:  python -m features.league_strength

Çıktılar:
  data_lake/parquet/features/club_elo_history.parquet   maç başına kulüp puanı (sonrası)
  data_lake/parquet/features/league_strength.parquet    lig × sezon gücü
  core.club_ratings     kulüplerin en güncel Elo'su
  core.league_strength  lig × sezon ortalama Elo
  docs/models/elo.md    doğrulama sonuçları (model kartı)

Doğrulama: maç öncesi Elo farkından (ev sahibi avantajı dahil) ev/beraberlik/deplasman
olasılığı üretilir (çok sınıflı lojistik regresyon, eğitim ≤ 2021 sezonu), 2022+ sezonlarda
log-loss sınıf sıklığı baz modeliyle karşılaştırılır.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from psycopg2.extras import execute_values

from db import get_connection
from features.elo import IC_SAHA, EloSistemi
from ingest.fotmob.parsers import sezon_kimligi
from ingest.leagues import LEAGUES
from ingest.parquet_store import latest_snapshot
from ingest.paths import PARQUET_DIR
from ingest.runs import ingest_run


KAGGLE = PARQUET_DIR / "kaggle_tm"
CIKTI = PARQUET_DIR / "features"
MODEL_KARTI = Path(__file__).resolve().parents[2] / "docs" / "models" / "elo.md"

KITA = {"CL", "CLQ", "EL", "ELQ", "UCOL", "ECLQ", "USC", "KLUB"}
EK_LIG = {"COL1"}            # Kaggle'da türü boş görünen ama lig olan yarışmalar
EGITIM_SON_SEZON = 2021
MIN_LIG_MACI = 10            # lig gücüne katılmak için sezon içinde en az bu kadar lig maçı


def mac_listesi(kaynak=KAGGLE):
    """Kaggle kulüp maçları, tarih sırasında. Milli takım maçları hariç."""

    df = duckdb.sql(
        f"""
        SELECT g.game_id, g.date, g.season, g.competition_id, c.type AS comp_type,
               g.home_club_id, g.away_club_id, g.home_club_goals, g.away_club_goals
        FROM '{(kaynak / "games.parquet").as_posix()}' g
        LEFT JOIN '{(kaynak / "competitions.parquet").as_posix()}' c USING (competition_id)
        WHERE coalesce(g.competition_type, '') <> 'national_team_competition'
          AND g.home_club_goals IS NOT NULL AND g.away_club_goals IS NOT NULL
        ORDER BY g.date, g.game_id
        """
    ).df()
    # Kaggle sürümüne göre date gün ya da zaman damgası gelir; FotMob tarihleriyle kıyaslanabilsin diye güne indir
    df["date"] = pd.to_datetime(df["date"]).dt.date

    def tur(satir):
        if satir.competition_id in KITA:
            return "continental"
        if satir.comp_type == "domestic_league" or satir.competition_id in EK_LIG:
            return "league"
        return "cup"

    lig_anahtari = {lg.tm_code: lg.key for lg in LEAGUES if lg.tm_code}
    df["tur"] = [tur(r) for r in df.itertuples()]
    df["lig_ref"] = [lig_anahtari.get(c, f"tm:{c}") for c in df.competition_id]
    df["game_id"] = df.game_id.astype(str)
    return df


def fotmob_maclari(kaggle):
    """FotMob fikstür sonuçları; Kaggle'ın kapsadığı lig/dönemle çakışanlar atılır.

    Kulüp kimlikleri core.clubs üzerinden Transfermarkt kimliğine çevrilir (aynı kulüp iki
    kez sayılmasın); karşılığı olmayanlar 'fm:<id>' olarak kalır.
    """

    from ingest.fotmob.fixtures import KITA_KUPALARI, hedefler

    parcalar = []

    for anahtar in hedefler():
        yol = latest_snapshot("fotmob", "fixtures", anahtar)
        if yol is not None:
            parcalar.append(pd.read_parquet(yol))

    if not parcalar:
        return kaggle.iloc[0:0]

    fm = pd.concat(parcalar, ignore_index=True)
    fm = fm[fm.finished].drop_duplicates("match_id")
    fm["date"] = pd.to_datetime(fm["date"]).dt.date

    kita = set(KITA_KUPALARI)
    fm = cakismayanlar(fm, kaggle, kita)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT fotmob_id, tm_id FROM core.clubs WHERE fotmob_id IS NOT NULL AND tm_id IS NOT NULL;")
            tm_karsiligi = dict(cur.fetchall())
    finally:
        conn.close()

    def kulup(fotmob_id):
        return tm_karsiligi.get(int(fotmob_id), f"fm:{int(fotmob_id)}")

    return pd.DataFrame({
        "game_id": "fm:" + fm.match_id.astype(str),
        "date": fm.date,
        "season": [sezon_kimligi(s) for s in fm.season],
        "competition_id": fm.competition_key,
        "comp_type": None,
        "home_club_id": [kulup(x) for x in fm.home_fotmob_id],
        "away_club_id": [kulup(x) for x in fm.away_fotmob_id],
        "home_club_goals": fm.home_goals.astype(int),
        "away_club_goals": fm.away_goals.astype(int),
        "tur": ["continental" if k in kita else "league" for k in fm.competition_key],
        "lig_ref": fm.competition_key,
    })


def cakismayanlar(fm, kaggle, kita):
    """Kaggle'da olan lig/kupa maçları, Kaggle'ın o yarışmadaki son tarihine kadar Kaggle'dan
    gelir; FotMob'dan sadece Kaggle'da hiç olmayan yarışmalar ve o tarihten sonrası alınır.
    Avrupa kupaları için Kaggle'ın Avrupa maçlarındaki son tarih kullanılır."""

    kaggle_son = kaggle.groupby("lig_ref").date.max().to_dict()
    kaggle_kita_son = kaggle[kaggle.tur == "continental"].date.max()
    avrupa = {"CUP_UCL", "CUP_UEL", "CUP_UECL"}

    def tut(r):
        if r.competition_key in kita:
            return r.competition_key not in avrupa or pd.isna(kaggle_kita_son) or r.date > kaggle_kita_son
        son = kaggle_son.get(r.competition_key)
        return son is None or r.date > son

    return fm[[tut(r) for r in fm.itertuples()]]


def tum_maclar():
    """Kaggle + FotMob, tarih sırasında."""

    kaggle = mac_listesi()
    fm = fotmob_maclari(kaggle)
    birlesik = pd.concat([kaggle, fm], ignore_index=True)
    return birlesik.sort_values(["date", "game_id"], kind="stable").reset_index(drop=True), len(fm)


def elo_calistir(maclar, **ayarlar):
    """Maçları sırayla işler. ayarlar → EloSistemi alanları. Dönen: (sistem, maç başına satırlar)."""

    sistem = EloSistemi(**ayarlar)
    satirlar = []

    for m in maclar.itertuples():
        lig_ref = m.lig_ref
        r_ev, r_dep, beklenen = sistem.oyna(
            m.home_club_id, m.away_club_id, m.home_club_goals, m.away_club_goals,
            tur=m.tur, lig_ref=lig_ref, sezon=m.season, tarih=m.date,
        )
        satirlar.append({
            "game_id": m.game_id, "date": m.date, "season": m.season, "competition": lig_ref, "tur": m.tur,
            "home_club_id": m.home_club_id, "away_club_id": m.away_club_id,
            "home_elo_pre": r_ev, "away_elo_pre": r_dep, "home_expected": beklenen,
            "home_elo_post": sistem.puan[m.home_club_id], "away_elo_post": sistem.puan[m.away_club_id],
            "home_goals": m.home_club_goals, "away_goals": m.away_club_goals,
        })

    return sistem, pd.DataFrame(satirlar)


def dogrula(sonuclar, egitim_son=EGITIM_SON_SEZON, test_son=None):
    """Elo farkı → H/D/A olasılığı; test setinde log-loss ve isabet, baz modele karşı.

    Eğitim: sezon ≤ egitim_son (tüm maç türleri), test: egitim_son < sezon ≤ test_son, sadece lig maçları.
    """

    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, log_loss

    df = sonuclar.copy()
    df["fark"] = (df.home_elo_pre - df.away_elo_pre + IC_SAHA) / 400.0
    df["sinif"] = np.select([df.home_goals > df.away_goals, df.home_goals == df.away_goals], ["H", "D"], "A")

    egitim = df[df.season <= egitim_son]
    test = df[(df.season > egitim_son) & (df.tur == "league")]

    if test_son is not None:
        test = test[test.season <= test_son]

    model = LogisticRegression()
    model.fit(egitim[["fark"]], egitim.sinif)
    olasilik = model.predict_proba(test[["fark"]])

    frekans = egitim.sinif.value_counts(normalize=True).reindex(model.classes_).to_numpy()
    baz = np.tile(frekans, (len(test), 1))

    return {
        "egitim_mac": int(len(egitim)),
        "test_mac": int(len(test)),
        "test_sezonlari": f"{egitim_son + 1}–{test_son}" if test_son else f"{egitim_son + 1}+",
        "elo_logloss": round(float(log_loss(test.sinif, olasilik, labels=model.classes_)), 4),
        "baz_logloss": round(float(log_loss(test.sinif, baz, labels=model.classes_)), 4),
        "elo_isabet": round(float(accuracy_score(test.sinif, model.classes_[olasilik.argmax(axis=1)])), 4),
        "baz_isabet": round(float((test.sinif == model.classes_[frekans.argmax()]).mean()), 4),
        "siniflar": list(model.classes_),
    }


# ---------------- kalibrasyon: kadro değerinden başlangıç puanı ----------------

DOGRULAMA_EGITIM_SON = 2018     # ayar seçimi: eğitim ≤2018, doğrulama 2019–2021
DISARIDAN_ADAYLARI = [1250, 1300, 1350, 1400, 1450, 1500]
KUPA_K_ADAYLARI = [10.0, 15.0, 20.0]


def _uzun_puanlar(sonuclar):
    ev = sonuclar[["date", "home_club_id", "home_elo_post"]].set_axis(["date", "club_id", "elo"], axis=1)
    dep = sonuclar[["date", "away_club_id", "away_elo_post"]].set_axis(["date", "club_id", "elo"], axis=1)
    uzun = pd.concat([ev, dep], ignore_index=True)
    uzun["date"] = pd.to_datetime(uzun["date"])
    uzun = uzun.sort_values("date", kind="stable").reset_index(drop=True)
    uzun["mac_no"] = uzun.groupby("club_id", sort=False).cumcount() + 1
    return uzun


def _deger_elo_eslesmesi(degerler, uzun):
    """Her kadro değerine o tarihten önceki son Elo'yu ekler (merge_asof)."""

    # Değeri olan kulüpler Transfermarkt kimlikli; 'fm:<id>' kulüpleri ayıklanır ki anahtar türleri eşleşsin
    uzun = uzun[[isinstance(k, (int, np.integer)) for k in uzun.club_id]].astype({"club_id": "int64"})
    degerler = degerler.astype({"club_id": "int64"})
    # Tarih çözünürlükleri eşit olmalı (merge_asof): ikisini de nanosaniyeye çevir
    degerler["date"] = pd.to_datetime(degerler["date"]).astype("datetime64[ns]")
    uzun["date"] = pd.to_datetime(uzun["date"]).astype("datetime64[ns]")

    return pd.merge_asof(degerler.sort_values("date"), uzun.sort_values("date", kind="stable"),
                         on="date", by="club_id", direction="backward")


def deger_elo_iliskisi(sonuclar, son_sezon=EGITIM_SON_SEZON, min_mac=60):
    """Sezon başı (1 Ağustos) kadro değeri ↔ o tarihteki Elo. Dönen: (a, b, n): elo ≈ a + b·log10(değer)."""

    from features.club_values import MIN_OYUNCU, kadro_degerleri

    uzun = _uzun_puanlar(sonuclar)
    sezonlar = sorted(s for s in sonuclar.season.unique() if 2012 <= s <= son_sezon)
    istek = pd.concat([
        pd.DataFrame({"club_id": sonuclar[sonuclar.season == s][c].unique(), "date": pd.Timestamp(s, 8, 1).date()})
        for s in sezonlar for c in ("home_club_id", "away_club_id")
    ]).drop_duplicates()
    istek = istek[[isinstance(k, (int, np.integer)) for k in istek.club_id]].astype({"club_id": "int64"})

    degerler = kadro_degerleri(istek)
    degerler = degerler[(degerler.players >= MIN_OYUNCU) & (degerler.squad_value > 0)].copy()
    eslesme = _deger_elo_eslesmesi(degerler, uzun)
    eslesme = eslesme[eslesme.mac_no >= min_mac].dropna(subset=["elo"])

    x = np.log10(eslesme.squad_value.to_numpy())
    b, a = np.polyfit(x, eslesme.elo.to_numpy(), 1)
    return float(a), float(b), int(len(eslesme))


def baslangic_tahmincisi(maclar, a, b, alt=1200.0, ust=1950.0):
    """Her kulübün ilk maç tarihindeki kadro değerinden başlangıç puanı üreten fonksiyon."""

    from features.club_values import MIN_OYUNCU, kadro_degerleri

    ilk = pd.concat([
        maclar[["home_club_id", "date"]].set_axis(["club_id", "date"], axis=1),
        maclar[["away_club_id", "date"]].set_axis(["club_id", "date"], axis=1),
    ]).groupby("club_id", sort=False).date.min().reset_index()
    ilk = ilk[[isinstance(k, (int, np.integer)) for k in ilk.club_id]].astype({"club_id": "int64"})

    degerler = kadro_degerleri(ilk)
    tahmin = {
        int(r.club_id): float(np.clip(a + b * np.log10(r.squad_value), alt, ust))
        for r in degerler.itertuples() if r.players >= MIN_OYUNCU and r.squad_value > 0
    }

    # FotMob'dan gelen 'fm:<id>' kulüplerin Kaggle değer geçmişi yok → kurallara düşer
    return lambda kulup, lig_ref, tarih: tahmin.get(kulup) if isinstance(kulup, (int, np.integer)) else None


def ayar_sec(maclar, baslangic_fn):
    """Doğrulama sezonlarında (2019–2021) en düşük log-loss'u veren ayarları seçer."""

    sonuc = []

    for disaridan in DISARIDAN_ADAYLARI:
        for kupa_k in KUPA_K_ADAYLARI:
            k = {"league": 20.0, "continental": 30.0, "cup": kupa_k}
            _, satirlar = elo_calistir(maclar, baslangic_fn=baslangic_fn, disaridan_baslangic=float(disaridan), k_degeri=k)
            m = dogrula(satirlar, egitim_son=DOGRULAMA_EGITIM_SON, test_son=EGITIM_SON_SEZON)
            sonuc.append({"disaridan": disaridan, "kupa_k": kupa_k, "val_logloss": m["elo_logloss"]})

    tablo = pd.DataFrame(sonuc).sort_values("val_logloss")
    en_iyi = tablo.iloc[0]
    return {"disaridan_baslangic": float(en_iyi.disaridan),
            "k_degeri": {"league": 20.0, "continental": 30.0, "cup": float(en_iyi.kupa_k)}}, tablo


def lig_gucu(sonuclar):
    """Lig × sezon: sezonda en az MIN_LIG_MACI lig maçı oynayan kulüplerin sezon sonu Elo ortalaması."""

    lig = sonuclar[sonuclar.tur == "league"]
    ev = lig[["season", "competition", "date", "home_club_id", "home_elo_post"]].set_axis(
        ["season", "competition", "date", "club_id", "elo"], axis=1)
    dep = lig[["season", "competition", "date", "away_club_id", "away_elo_post"]].set_axis(
        ["season", "competition", "date", "club_id", "elo"], axis=1)
    uzun = pd.concat([ev, dep]).sort_values("date")

    kulup_sezon = uzun.groupby(["competition", "season", "club_id"], sort=False).agg(
        mac=("elo", "size"), elo=("elo", "last")).reset_index()
    kulup_sezon = kulup_sezon[kulup_sezon.mac >= MIN_LIG_MACI]

    return kulup_sezon.groupby(["competition", "season"]).agg(
        mean_elo=("elo", "mean"), median_elo=("elo", "median"),
        top3_elo=("elo", lambda s: s.nlargest(3).mean()), n_clubs=("club_id", "size"),
    ).reset_index()


def model_karti_yaz(metrik, guc, kalibrasyon):
    son_sezon = guc.groupby("competition").season.max().rename("son").reset_index()
    guncel = guc.merge(son_sezon, on="competition")
    guncel = guncel[guncel.season == guncel.son].sort_values("mean_elo", ascending=False)
    takip = {lg.key for lg in LEAGUES}
    satirlar = "\n".join(
        f"| {r.competition} | {int(r.season)} | {r.mean_elo:.0f} | {r.top3_elo:.0f} | {int(r.n_clubs)} |"
        for r in guncel.itertuples() if r.competition in takip
    )

    MODEL_KARTI.parent.mkdir(parents=True, exist_ok=True)
    MODEL_KARTI.write_text(
        f"""# Model kartı: Takım Elo'su ve lig gücü

Üretim: {datetime.now(timezone.utc):%Y-%m-%d} — `python -m features.league_strength`

## Ne yapar
Her kulübün maç sonuçlarından bir güç puanı (Elo) hesaplar. Lig gücü = o sezon ligde en az
{MIN_LIG_MACI} lig maçı oynayan kulüplerin sezon sonu Elo ortalaması. Ligler birbirine Avrupa
kupası ve Kulüpler Dünya Kupası maçlarıyla bağlanır.

## Veri
Kaggle Transfermarkt veri seti, {metrik['egitim_mac'] + metrik['test_mac']:,}+ kulüp maçı (2012–2026).
Kaggle'da olmayan ligler (Avrupa 2. ligleri, küçük Balkan ligleri, G. Amerika'nın çoğu) FotMob
fikstür toplayıcısıyla eklenecek (Aşama 4.3).

## Başlangıç puanı kalibrasyonu
Veri setinde ilk görünen kulübün başlangıç puanı, o tarihteki kadro piyasa değerinden tahmin edilir:
`elo ≈ {kalibrasyon['a']:.0f} + {kalibrasyon['b']:.0f} × log10(kadro değeri €)` ({kalibrasyon['n']:,} kulüp-sezon
çiftinden, ≤{EGITIM_SON_SEZON} sezonları, en az 60 maçlık oturmuş puanlar). Değeri bilinmeyen kulüp
(veri setinin kapsamadığı lig/alt lig) "dışarıdan" başlar.

Ayarlar doğrulama sezonlarında (eğitim ≤{DOGRULAMA_EGITIM_SON}, doğrulama {DOGRULAMA_EGITIM_SON + 1}–{EGITIM_SON_SEZON}) seçildi;
test sezonlarına dokunulmadı. Seçilen: dışarıdan başlangıç **{kalibrasyon['ayar']['disaridan_baslangic']:.0f}**,
kupa K **{kalibrasyon['ayar']['k_degeri']['cup']:.0f}**.

| Dışarıdan başlangıç | Kupa K | Doğrulama log-loss |
|---|---|---|
{kalibrasyon['tablo']}

## Doğrulama (maç sonucu tahmini, sadece lig maçları)
Eğitim: ≤{EGITIM_SON_SEZON} sezonları ({metrik['egitim_mac']:,} maç), test: {metrik['test_sezonlari']} ({metrik['test_mac']:,} maç).

| Model | Log-loss (düşük = iyi) | İsabet |
|---|---|---|
| Baz (sınıf sıklıkları) | {metrik['baz_logloss']} | {metrik['baz_isabet']:.1%} |
| Elo, kalibrasyonsuz (herkes 1500'den başlar) | {kalibrasyon['varsayilan']['elo_logloss']} | {kalibrasyon['varsayilan']['elo_isabet']:.1%} |
| **Elo, kadro değeriyle kalibre** | **{metrik['elo_logloss']}** | **{metrik['elo_isabet']:.1%}** |

## Güncel lig gücü (takip edilen ligler, Kaggle'daki son sezon)
| Lig | Sezon | Ortalama Elo | İlk 3 ortalaması | Kulüp |
|---|---|---|---|---|
{satirlar}

## Sınırlar
- Kaggle'a 2024'te eklenen liglerin (Sırbistan, Hırvatistan, Romanya, Brezilya, Arjantin...)
  geçmişi kısa; Elo'ları oturana kadar belirsizlik yüksek.
- Güney Amerika'yı Avrupa'ya bağlayan maç sayısı az (Kulüpler Dünya Kupası). FotMob'dan
  Libertadores/Sudamericana eklenince Güney Amerika ligleri kendi içinde daha iyi bağlanacak.
- Tarafsız saha bilinmiyor; finallerde de ev sahibi avantajı uygulanıyor.
""",
        encoding="utf-8",
    )


def elo_gecmisi_yaz(sonuclar, yol):
    """Kulüp kimlikleri karışık (Transfermarkt sayısı / 'fm:<id>'); Parquet tek tür ister → metin.
    Okuyanlar bunu bekler: match_model.anahtar() ve player_features'taki TRY_CAST."""

    sonuclar.astype({"home_club_id": str, "away_club_id": str}).to_parquet(yol, index=False)


def kaydet(sistem, sonuclar, guc):
    CIKTI.mkdir(parents=True, exist_ok=True)
    elo_gecmisi_yaz(sonuclar, CIKTI / "club_elo_history.parquet")
    guc.to_parquet(CIKTI / "league_strength.parquet", index=False)

    son_mac = pd.concat([
        sonuclar[["home_club_id", "date"]].set_axis(["club_id", "date"], axis=1),
        sonuclar[["away_club_id", "date"]].set_axis(["club_id", "date"], axis=1),
    ]).groupby("club_id", sort=False).date.max()

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.club_ratings WHERE source = 'kaggle_tm';")
            execute_values(
                cur,
                "INSERT INTO core.club_ratings (tm_club_id, fotmob_team_id, elo, matches, league_ref, last_match, source) VALUES %s",
                [(None if str(k).startswith("fm:") else int(k),
                  int(str(k)[3:]) if str(k).startswith("fm:") else None,
                  round(p, 1), int(sistem.mac_sayisi[k]), sistem.lig.get(k), son_mac.get(k), "kaggle_tm")
                 for k, p in sistem.puan.items()],
                page_size=5000,
            )
            cur.execute("DELETE FROM core.league_strength WHERE source = 'kaggle_tm';")
            execute_values(
                cur,
                "INSERT INTO core.league_strength (league_ref, season, mean_elo, median_elo, top3_elo, n_clubs, source) VALUES %s",
                [(r.competition, int(r.season), round(r.mean_elo, 1), round(r.median_elo, 1),
                  round(r.top3_elo, 1), int(r.n_clubs), "kaggle_tm") for r in guc.itertuples()],
            )
        conn.commit()
    finally:
        conn.close()


def main():
    with ingest_run("features", "elo", "kaggle_tm") as run:
        maclar, fotmob_sayisi = tum_maclar()
        print(f"{len(maclar):,} maç ({fotmob_sayisi:,} tanesi FotMob'dan)")

        # 1) Kalibrasyonsuz geçiş: hem karşılaştırma hem değer↔Elo ilişkisini öğrenmek için
        _, ilk = elo_calistir(maclar)
        varsayilan = dogrula(ilk)
        a, b, n = deger_elo_iliskisi(ilk)
        print(f"Kalibrasyonsuz: {varsayilan['elo_logloss']}  |  elo ≈ {a:.0f} + {b:.0f}·log10(değer)  (n={n})")

        # 2) Kadro değerli başlangıç + doğrulama sezonlarında ayar seçimi
        baslangic_fn = baslangic_tahmincisi(maclar, a, b)
        ayar, tablo = ayar_sec(maclar, baslangic_fn)
        print(tablo.head(5).to_string(index=False))

        # 3) Son model, test sezonlarında değerlendirme
        sistem, sonuclar = elo_calistir(maclar, baslangic_fn=baslangic_fn, **ayar)
        metrik = dogrula(sonuclar)
        guc = lig_gucu(sonuclar)
        kaydet(sistem, sonuclar, guc)
        model_karti_yaz(metrik, guc, {
            "a": a, "b": b, "n": n, "ayar": ayar, "varsayilan": varsayilan,
            "tablo": "\n".join(f"| {r.disaridan} | {r.kupa_k:.0f} | {r.val_logloss} |" for r in tablo.itertuples()),
        })
        run.ok(len(maclar))

    print(json.dumps(metrik, indent=2, ensure_ascii=False))
    print(f"{len(maclar):,} maç, {len(sistem.puan):,} kulüp → {MODEL_KARTI}")


if __name__ == "__main__":
    main()


