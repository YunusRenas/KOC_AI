"""Rol kümeleme: her pozisyon grubunda veriden çıkan oyun rolleri.

Kullanım:  python -m ml.roles

Yöntem: benzer oyuncudaki profil (yüzdelik dilimler + saha konumu) → standartlaştırma → PCA →
Gaussian Mixture; küme sayısı BIC ile seçilir (3–7). Kaleciler tek rol ("Kaleci").

Adlandırma OTOMATİK ve eğitimden eğitime tutarlıdır (küme numarasına isim bağlanmaz):
  - konum: kanat / merkez (yatay), ileri / geri (dikey) — kümenin ortalama saha konumundan
  - öne çıkan iki istatistik: küme ortalamasının grup ortalamasından en çok saptığı (yukarı) dilimler
Arayüz bunları seçili dilde birleştirir: "Kanat hücumcusu (başarılı çalım, şans yaratma)".
"""

import json

import numpy as np
import pandas as pd

from db import get_connection
from ml.common import KART_DIR, meta_yaz
from ml.similarity import PROFIL, profil_matrisi, veri


K_ARALIGI = range(3, 8)


def gmm_sec(Z, rng=0):
    from sklearn.mixture import GaussianMixture

    en_iyi, en_iyi_bic = None, np.inf

    for k in K_ARALIGI:
        model = GaussianMixture(n_components=k, covariance_type="full", n_init=3, random_state=rng).fit(Z)
        bic = model.bic(Z)

        if bic < en_iyi_bic:
            en_iyi, en_iyi_bic = model, bic

    return en_iyi


def rol_tanimi(M, etiket, kume):
    """Kümenin konumu ve öne çıkan iki istatistiği."""

    uye = M[etiket == kume]
    # Sol (x≈17) ve sağ (x≈83) kanatçıların ortalaması 50 çıkar → orta çizgiye uzaklığın ortalaması
    kanat_uzakligi = (uye.konum_x - 50).abs().mean()
    y = uye.konum_y.mean()
    istat = [c for c in M.columns if not c.startswith("konum_")]
    sapma = (uye[istat].mean() - M[istat].mean()).sort_values(ascending=False)

    return {
        "side": "wide" if kanat_uzakligi >= 22 else "central",
        "depth": "advanced" if y <= 35 else ("deep" if y >= 60 else "middle"),
        "traits": list(sapma.index[:2]),
        "size": int(len(uye)),
    }


def main():
    from psycopg2.extras import execute_values
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    conn = get_connection()
    satirlar, ozet = [], {}

    try:
        df = veri(conn)

        for grup, istatistikler in PROFIL.items():
            alt = df[df.position == grup]

            if grup == "Goalkeeper":
                for pid in alt.player_id:
                    satirlar.append((int(pid), grup, 0, 1.0, json.dumps({"side": "central", "depth": "deep",
                                                                         "traits": [], "goalkeeper": True})))
                continue

            M = profil_matrisi(alt, istatistikler)
            Z = PCA(n_components=0.9, svd_solver="full").fit_transform(StandardScaler().fit_transform(M.to_numpy()))
            gmm = gmm_sec(Z)
            olasilik = gmm.predict_proba(Z)
            etiket = olasilik.argmax(axis=1)
            tanimlar = {k: rol_tanimi(M, etiket, k) for k in range(gmm.n_components)}

            isimler = alt.set_index("player_id").loc[M.index]
            ozet[grup] = []

            for k, t in sorted(tanimlar.items(), key=lambda kv: -kv[1]["size"]):
                uyeler = M.index[etiket == k]
                ornek = isimler.loc[uyeler].assign(p=olasilik[etiket == k, k]).sort_values("p", ascending=False)
                ozet[grup].append({**t, "example_ids": [int(i) for i in ornek.index[:5]]})

            for i, pid in enumerate(M.index):
                satirlar.append((int(pid), grup, int(etiket[i]), round(float(olasilik[i].max()), 3),
                                 json.dumps(tanimlar[etiket[i]])))

        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.player_roles;")
            execute_values(cur, "INSERT INTO core.player_roles (player_id, position_group, cluster, probability, role) VALUES %s",
                           satirlar, page_size=5000)

            # Model kartı için örnek oyuncu adları
            tum_ornek = sorted({i for g in ozet.values() for r in g for i in r["example_ids"]})
            cur.execute("SELECT id, name FROM core.players WHERE id = ANY(%s);", (tum_ornek,))
            ad = dict(cur.fetchall())
        conn.commit()
    finally:
        conn.close()

    meta_yaz("roles", {"groups": {g: [{k: v for k, v in r.items() if k != "example_ids"} for r in rs]
                                  for g, rs in ozet.items()}})

    bolumler = []
    for grup, roller in ozet.items():
        satir = "\n".join(
            f"| {r['side']} / {r['depth']} | {', '.join(r['traits'])} | {r['size']} | "
            f"{', '.join(ad.get(i, '?') for i in r['example_ids'])} |"
            for r in roller
        )
        bolumler.append(f"### {grup} ({len(roller)} rol, BIC ile)\n| Konum | Öne çıkan | Oyuncu | Örnekler |\n|---|---|---|---|\n{satir}")

    (KART_DIR / "roles.md").write_text(f"""# Model kartı: Rol kümeleme

`python -m ml.roles`

## Ne yapar
Pozisyon grubu içinde oyun tarzına göre doğal rolleri bulur (Gaussian Mixture, küme sayısı BIC ile
{K_ARALIGI.start}–{K_ARALIGI.stop - 1} arasından). Profil benzer oyuncu modeliyle aynıdır.

## Adlandırma
Otomatik ve tutarlı: kümenin ortalama saha konumu (kanat/merkez, ileri/orta/geri) + grup ortalamasına
göre en belirgin iki istatistik. Arayüz bunları seçili dilde birleştirir.

## Bulunan roller
{chr(10).join(bolumler)}

## Sınırlar
- Güncel sezon verisine dayanır; sezon başında roller az maçla belirlenir.
- Kümeler yumuşaktır: oyuncunun role ait olma olasılığı da saklanır; düşük olasılık "karma profil" demektir.
""", encoding="utf-8")

    print(json.dumps({g: [(r["side"], r["depth"], r["traits"], r["size"]) for r in rs] for g, rs in ozet.items()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
