"""Benzer oyuncu: oyun profiline göre en yakın oyuncular.

Kullanım:  python -m ml.similarity

Profil (pozisyon grubu başına):
  - FotMob güncel sezon istatistiklerinin yüzdelik dilimleri (aynı pozisyondakilere göre, 90 dk başına)
  - Ana pozisyonun saha koordinatı (sol/sağ, ileri/geri) — rolü ayırt eder
Yöntem: eksik dilimler 50 (nötr) ile doldurulur → standartlaştırma → PCA → kosinüs benzerliği.
Sadece aynı pozisyon grubu içinde aranır. Her oyuncu için en benzer 50 → core.player_similar.

Doğrulama: en benzer 5 oyuncunun alt pozisyonu (Transfermarkt) oyuncuyla aynı olma oranı,
aynı gruptan rastgele 5 oyuncuya karşı.

Kapsam: FotMob'da yüzdelik dilim verisi olan (A/B seviyesi) ve bu sezon ≥ MIN_DAKIKA oynamış
oyuncular. C seviyesi liglerde (sadece gol/asist/kart) oyun tarzı benzerliği anlamlı olmadığı için yok.
"""

import json

import numpy as np
import pandas as pd

from db import get_connection
from ml.common import KART_DIR, meta_yaz, sql_df


MIN_DAKIKA = 300
MIN_ISTATISTIK = 8
KOMSU = 50          # öneri motorunun "buna benzer" modu filtrelerden sonra yeterli aday bulsun
PCA_VARYANS = 0.90

PROFIL = {
    "Attack": ["goals", "expected_goals", "non_penalty_xg", "shots", "ShotsOnTarget", "assists",
               "expected_assists", "chances_created", "big_chance_created_team_title", "dribbles_succeeded",
               "touches_opp_box", "touches", "successful_passes", "crosses_succeeeded",
               "poss_won_att_3rd_team_title", "aerials_won", "duel_won", "fouls_won", "dispossessed"],
    "Midfield": ["successful_passes", "successful_passes_accuracy", "long_balls_accurate", "line_breaking_passes",
                 "chances_created", "expected_assists", "expected_goals", "shots", "dribbles_succeeded",
                 "touches", "recoveries", "interceptions", "matchstats.headers.tackles", "duel_won",
                 "aerials_won", "crosses_succeeeded", "poss_won_att_3rd_team_title", "fouls"],
    "Defender": ["matchstats.headers.tackles", "interceptions", "clearances", "blocked_shots", "recoveries",
                 "aerials_won", "aerials_won_percent", "duel_won", "duel_won_percent", "dribbled_past",
                 "successful_passes", "successful_passes_accuracy", "long_balls_accurate",
                 "line_breaking_passes", "crosses_succeeeded", "chances_created", "dribbles_succeeded", "touches"],
    "Goalkeeper": ["saves", "save_percentage", "goals_prevented", "goals_conceded", "clean_sheet_team_title",
                   "keeper_sweeper", "keeper_high_claim", "successful_passes", "successful_passes_accuracy",
                   "long_balls_accurate"],
}
KONUM_AGIRLIGI = 2.0   # saha konumu, tek bir istatistiğin 2 katı ağırlıkta


def veri(conn):
    return sql_df(conn, """
        SELECT p.id AS player_id, p.position, p.sub_position, s.minutes, s.stats,
               pos.pitch_x, pos.pitch_y
        FROM core.players p
        JOIN LATERAL (
            SELECT minutes, stats FROM core.player_season_stats
            WHERE player_id = p.id AND source = 'fotmob'
            ORDER BY season DESC, updated_at DESC LIMIT 1) s ON true
        LEFT JOIN LATERAL (
            SELECT pitch_x, pitch_y FROM core.player_positions
            WHERE player_id = p.id AND is_main LIMIT 1) pos ON true
        WHERE p.is_active AND p.position IS NOT NULL
    """)


def profil_matrisi(df, istatistikler):
    """Satır: oyuncu, sütun: istatistik yüzdelik dilimi (0-100) + konum. Yetersiz verili oyuncular atılır."""

    def dilim(stats, anahtar):
        kalem = (stats or {}).get(anahtar) or {}
        return kalem.get("pct90", kalem.get("pct"))

    M = pd.DataFrame(
        [[dilim(s, k) for k in istatistikler] for s in df.stats],
        columns=istatistikler, index=df.player_id,
    ).astype(float)

    yeterli = (M.notna().sum(axis=1) >= MIN_ISTATISTIK).to_numpy() & (df.minutes.fillna(0) >= MIN_DAKIKA).to_numpy()
    M = M[yeterli].fillna(50.0)
    konum = df.set_index("player_id").loc[M.index, ["pitch_x", "pitch_y"]].astype(float)
    M["konum_x"] = konum.pitch_x.fillna(0.5).to_numpy() * 100
    M["konum_y"] = konum.pitch_y.fillna(0.5).to_numpy() * 100
    return M


def gomme(M, agirliklar=None):
    """Standartlaştır → sütun ağırlıkla → PCA (%90 varyans) → birim uzunluk.

    agirliklar: {sütun: ağırlık}; None → konum_x / konum_y için KONUM_AGIRLIGI (sezon modeli)."""

    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    Z = StandardScaler().fit_transform(M.to_numpy())
    if agirliklar is None:
        agirliklar = {"konum_x": KONUM_AGIRLIGI, "konum_y": KONUM_AGIRLIGI}

    for sutun, agirlik in agirliklar.items():
        Z[:, M.columns.get_loc(sutun)] *= agirlik

    pca = PCA(n_components=PCA_VARYANS, svd_solver="full").fit(Z)
    E = pca.transform(Z)
    E /= np.linalg.norm(E, axis=1, keepdims=True).clip(min=1e-9)
    return E, pca.n_components_


def komsular(E, k=KOMSU):
    """Kosinüs benzerliği (birim vektörlerde iç çarpım); kendisi hariç en yakın k."""

    S = E @ E.T
    np.fill_diagonal(S, -np.inf)
    k = min(k, len(E) - 1)
    sira = np.argpartition(-S, k, axis=1)[:, :k]
    skor = np.take_along_axis(S, sira, axis=1)
    duzen = np.argsort(-skor, axis=1)
    return np.take_along_axis(sira, duzen, axis=1), np.take_along_axis(skor, duzen, axis=1)


def alt_pozisyon_uyumu(alt_poz, sira, rng, n=5):
    """En benzer n komşunun aynı alt pozisyonda olma oranı vs aynı gruptan rastgele n."""

    alt = np.asarray(alt_poz, dtype=object)
    model = np.mean([np.mean(alt[sira[i, :n]] == alt[i]) for i in range(len(alt))])
    rastgele = np.mean([np.mean(alt[rng.choice(np.delete(np.arange(len(alt)), i), n, replace=False)] == alt[i])
                        for i in range(len(alt))])
    return float(model), float(rastgele)


def main():
    from psycopg2.extras import execute_values

    conn = get_connection()
    rng = np.random.default_rng(0)
    rapor, satirlar = {}, []

    try:
        df = veri(conn)

        for grup, istatistikler in PROFIL.items():
            alt = df[df.position == grup]
            M = profil_matrisi(alt, istatistikler)

            if len(M) < KOMSU + 5:
                continue

            E, bilesen = gomme(M)
            sira, skor = komsular(E)
            alt_poz = alt.set_index("player_id").loc[M.index, "sub_position"].fillna("?").to_numpy()
            uyum, rastgele = alt_pozisyon_uyumu(alt_poz, sira, rng)
            rapor[grup] = {"oyuncu": int(len(M)), "pca_bilesen": int(bilesen),
                           "alt_pozisyon_uyumu_top5": round(uyum, 3), "rastgele": round(rastgele, 3)}

            kimlik = M.index.to_numpy()
            for i in range(len(kimlik)):
                for r in range(sira.shape[1]):
                    satirlar.append((int(kimlik[i]), int(kimlik[sira[i, r]]), round(float(skor[i, r]), 4), r + 1))

        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.player_similar;")
            execute_values(cur, "INSERT INTO core.player_similar (player_id, similar_id, score, rank) VALUES %s",
                           satirlar, page_size=10000)
        conn.commit()
    finally:
        conn.close()

    meta_yaz("similarity", {"metrics": rapor, "min_minutes": MIN_DAKIKA, "neighbors": KOMSU})
    satir = "\n".join(f"| {g} | {r['oyuncu']:,} | {r['pca_bilesen']} | **{r['alt_pozisyon_uyumu_top5']:.1%}** | {r['rastgele']:.1%} |"
                      for g, r in rapor.items())
    (KART_DIR / "similarity.md").write_text(f"""# Model kartı: Benzer oyuncu

`python -m ml.similarity`

## Ne yapar
Oyuncunun oyun profiline (FotMob güncel sezon istatistiklerinin pozisyona göre yüzdelik dilimleri
+ sahadaki ana konumu) en yakın 50 oyuncuyu bulur. Sadece aynı pozisyon grubunda arar.

## Yöntem
Eksik dilim = 50 (nötr) → standartlaştırma → konuma ×{KONUM_AGIRLIGI} ağırlık → PCA (%{int(PCA_VARYANS * 100)} varyans) → kosinüs.
Kapsam: bu sezon ≥ {MIN_DAKIKA} dk ve en az {MIN_ISTATISTIK} yüzdelik dilim verisi olan oyuncular (A/B seviyesi ligler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
| Grup | Oyuncu | PCA bileşeni | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
{satir}

## Sınırlar
- Sadece güncel sezon (FotMob geçmiş sezonları normal sayfalarda vermiyor); sezon başında profiller
  az maça dayanır, sezon ilerledikçe oturur.
- C seviyesi liglerde (sadece gol/asist/kart) oyun tarzı benzerliği yok.
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir — öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
""", encoding="utf-8")

    print(json.dumps(rapor, ensure_ascii=False))


if __name__ == "__main__":
    main()
