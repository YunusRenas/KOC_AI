"""Transfer tabanlı lig katsayısı: Elo'dan bağımsız lig gücü tahmini ve Elo ile karşılaştırma.

Fikir: lig değiştiren oyuncunun üretimi (90 dk başına gol+asist) zor lige geçince düşer,
kolay lige geçince artar. Her oyuncu için
    log(üretim_sonra) - log(üretim_önce) = zorluk_önceki_lig - zorluk_yeni_lig + gürültü
Ligler sabit etki olarak (ridge, Premier Lig = 0) bu denklemden tahmin edilir.

Kullanım:  python -m features.league_coefficient
Çıktı:     docs/models/league_coefficient.md
           data_lake/parquet/features/league_coefficient.parquet

Sonuç iki şey için kullanılır:
  1) Elo lig sıralamasını bağımsız bir yöntemle doğrulamak (Spearman korelasyonu)
  2) Elo farkını üretim çarpanına çevirmek: "100 Elo daha güçlü lig → üretim × k"
     (arayüzde lig gücüyle düzeltilmiş istatistikler için)
"""

from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR


KAGGLE = PARQUET_DIR / "kaggle_tm"
CIKTI = PARQUET_DIR / "features"
MODEL_KARTI = Path(__file__).resolve().parents[2] / "docs" / "models" / "league_coefficient.md"

MIN_DAKIKA = 900
YUMUSATMA = 0.5        # log(0) olmasın: (gol+asist + 0.5) / (dakika/90)
RIDGE = 2.0
MIN_TRANSFER = 15      # raporlanacak lig için en az bu kadar transfer gözlemi
REFERANS = "ENG1"


def sezon_uretimi():
    """Oyuncu × sezon: ana yerel lig ve o ligdeki dakika, gol+asist (hücum/orta saha)."""

    lig_anahtari = {lg.tm_code: lg.key for lg in LEAGUES if lg.tm_code}
    k = KAGGLE.as_posix()

    df = duckdb.sql(
        f"""
        WITH lig_maclari AS (
            SELECT a.player_id, g.season, a.competition_id, a.minutes_played, a.goals + a.assists AS ga
            FROM '{k}/appearances.parquet' a
            JOIN '{k}/games.parquet' g USING (game_id)
            JOIN '{k}/competitions.parquet' c ON c.competition_id = a.competition_id
            WHERE c.type = 'domestic_league'
        ),
        ozet AS (
            SELECT player_id, season, competition_id, sum(minutes_played) dk, sum(ga) ga
            FROM lig_maclari GROUP BY ALL
        )
        SELECT o.player_id, o.season, arg_max(o.competition_id, o.dk) AS competition_id,
               max(o.dk) AS dk, arg_max(o.ga, o.dk) AS ga
        FROM ozet o
        JOIN '{k}/players.parquet' p USING (player_id)
        WHERE p.position IN ('Attack', 'Midfield')
        GROUP BY o.player_id, o.season
        """
    ).df()

    df["lig"] = [lig_anahtari.get(c, f"tm:{c}") for c in df.competition_id]
    return df


def lig_degistirenler(uretim):
    """Ardışık iki sezonda farklı ligde, ikisinde de MIN_DAKIKA+ oynayan oyuncular."""

    u = uretim[uretim.dk >= MIN_DAKIKA].sort_values(["player_id", "season"])
    sonraki = u.groupby("player_id").shift(-1)
    gecis = u.assign(lig_sonra=sonraki.lig, dk_sonra=sonraki.dk, ga_sonra=sonraki.ga, sezon_sonra=sonraki.season)
    gecis = gecis[(gecis.sezon_sonra == gecis.season + 1) & (gecis.lig_sonra != gecis.lig)].copy()

    gecis["y"] = (np.log((gecis.ga_sonra + YUMUSATMA) / (gecis.dk_sonra / 90))
                  - np.log((gecis.ga + YUMUSATMA) / (gecis.dk / 90)))
    return gecis


def zorluk_tahmini(gecis, ridge=RIDGE, referans=REFERANS):
    """y = z[önce] - z[sonra]; ridge ile çöz, referans lig = 0. Dönen: {lig: zorluk}."""

    ligler = sorted(set(gecis.lig) | set(gecis.lig_sonra))
    indeks = {l: i for i, l in enumerate(ligler)}
    X = np.zeros((len(gecis), len(ligler)))

    for satir, (once, sonra) in enumerate(zip(gecis.lig, gecis.lig_sonra)):
        X[satir, indeks[once]] += 1
        X[satir, indeks[sonra]] -= 1

    y = gecis.y.to_numpy()
    z = np.linalg.solve(X.T @ X + ridge * np.eye(len(ligler)), X.T @ y)

    if referans in indeks:
        z = z - z[indeks[referans]]

    return dict(zip(ligler, z))


def main():
    from scipy.stats import spearmanr

    uretim = sezon_uretimi()
    gecis = lig_degistirenler(uretim)
    zorluk = zorluk_tahmini(gecis)

    gozlem = pd.concat([gecis.lig, gecis.lig_sonra]).value_counts()
    elo = pd.read_parquet(CIKTI / "league_strength.parquet")
    elo_son = elo.sort_values("season").groupby("competition").tail(4).groupby("competition").mean_elo.mean()

    tablo = pd.DataFrame({
        "lig": list(zorluk),
        "zorluk": list(zorluk.values()),
        "transfer": [int(gozlem.get(l, 0)) for l in zorluk],
        "elo": [elo_son.get(l) for l in zorluk],
    })
    tablo = tablo[(tablo.transfer >= MIN_TRANSFER) & tablo.elo.notna()].copy()
    # Üretim çarpanı: bu ligdeki üretim, Premier Lig'deki aynı oyuncunun üretiminin kaç katı
    tablo["uretim_carpani"] = np.exp(-tablo.zorluk)
    tablo = tablo.sort_values("zorluk", ascending=False)

    rho, p = spearmanr(tablo.zorluk, tablo.elo)
    egim = np.polyfit(tablo.elo, tablo.zorluk, 1)[0]  # zorluk / Elo
    # Üretim çarpanı = exp(-zorluk) ve zorluk Elo ile artar → 100 Elo daha güçlü lig → üretim × exp(-egim·100)
    yuzde_100_elo = (np.exp(-egim * 100) - 1) * 100

    # İki yöntemin sıralamada 3+ basamak ayrıştığı ligler
    tablo["sira_transfer"] = tablo.zorluk.rank(ascending=False).astype(int)
    tablo["sira_elo"] = tablo.elo.rank(ascending=False).astype(int)
    ayrisan = tablo[(tablo.sira_transfer - tablo.sira_elo).abs() >= 3]
    ayrisan_metin = "\n".join(
        f"- **{r.lig}**: transfer yöntemine göre {r.sira_transfer}., Elo'ya göre {r.sira_elo}. "
        f"({'Elo düşük değerlendiriyor olabilir' if r.sira_transfer < r.sira_elo else 'Elo yüksek değerlendiriyor olabilir'})"
        for r in ayrisan.itertuples()
    ) or "- Yok: iki yöntem bütün liglerde en fazla 2 basamak farklı."

    CIKTI.mkdir(parents=True, exist_ok=True)
    tablo.to_parquet(CIKTI / "league_coefficient.parquet", index=False)

    takip = {lg.key for lg in LEAGUES}
    satirlar = "\n".join(
        f"| {r.lig}{'' if r.lig in takip else ' (takip dışı)'} | {r.zorluk:+.2f} | ×{r.uretim_carpani:.2f} | "
        f"{r.elo:.0f} | {r.transfer} |"
        for r in tablo.itertuples()
    )

    MODEL_KARTI.write_text(
        f"""# Model kartı: Transfer tabanlı lig katsayısı

Üretim: {datetime.now(timezone.utc):%Y-%m-%d} — `python -m features.league_coefficient`

## Ne yapar
Lig değiştiren hücum/orta saha oyuncularının (iki sezonda da ≥{MIN_DAKIKA} dk) 90 dakika başına
gol+asist üretimindeki değişimden her ligin zorluğunu tahmin eder. **Maç sonuçlarını hiç
kullanmaz**; bu yüzden Elo lig gücünü bağımsız olarak doğrulamak için kullanılır.

Gözlem: {len(gecis):,} lig değişikliği (Kaggle, 2012–2026). Referans: Premier Lig (zorluk 0).

## Elo ile tutarlılık
- Spearman sıra korelasyonu (zorluk ↔ Elo lig ortalaması): **ρ = {rho:.2f}** (p = {p:.1g}), {len(tablo)} lig
- **100 Elo daha güçlü lig → aynı oyuncunun üretimi yaklaşık %{abs(yuzde_100_elo):.0f} {'düşer' if yuzde_100_elo < 0 else 'artar'}.**
  Bu dönüşüm arayüzde "lig gücüyle düzeltilmiş" istatistikler için kullanılacak.

## İki yöntemin ayrıştığı ligler (sıralamada 3+ basamak)
{ayrisan_metin}

Ayrışma, ya Elo'nun o ligin Avrupa'daki sınırlı maçlarından yanlış sonuç çıkardığını ya da o
ligdeki oyuncu profilinin (ör. hücuma dönük oyun) üretimi şişirdiğini gösterebilir. Lig gücü
kullanılırken iki ölçüt birlikte değerlendirilmeli.

## Lig zorlukları (en az {MIN_TRANSFER} transfer gözlemi olan ligler)
Üretim çarpanı: o ligdeki üretim, aynı oyuncunun Premier Lig'deki üretiminin kaç katı.

| Lig | Zorluk | Üretim çarpanı | Elo ortalaması (son 4 sezon) | Transfer gözlemi |
|---|---|---|---|---|
{satirlar}

## Sınırlar
- Sadece Kaggle'daki ligler; 2024'te eklenen ligler (Sırbistan, Hırvatistan, Brezilya…) için
  gözlem az, tahminleri belirsiz.
- Takım içi rol değişimi (yedekten ilk 11'e geçmek gibi) gürültü katar; çok sayıda gözlemle ortalanır.
- Lig değiştirmek kendi başına bir uyum etkisi taşır (yeni ülke, yeni takım). Bu etki her
  transfer yönünde benzer olduğu için büyük ölçüde birbirini götürür.
""",
        encoding="utf-8",
    )

    print(f"{len(gecis):,} geçiş, {len(tablo)} lig | Spearman ρ={rho:.2f} | 100 Elo → üretim %{yuzde_100_elo:+.1f}")
    print(tablo.head(12).to_string(index=False))


if __name__ == "__main__":
    main()
