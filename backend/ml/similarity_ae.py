"""Benzer oyuncu için autoencoder gömücüsü (Aşama 9 DL deneyi).

PCA'nın yerine geçebilen sıkıştırma: aynı standart + ağırlıklı girdi → küçük bir ağ → k boyutlu kod.
Kararlılık için birkaç tohumla ayrı ağlar eğitilir; her ağın kodu birim uzunluğa getirilip yan yana eklenir
ve sqrt(tohum sayısı)'na bölünür → iki satırın iç çarpımı, tohum kosinüslerinin ortalamasıdır.

Eğitim CPU'da ve deterministik: aynı veri + aynı makine → birebir aynı liste. torch yalnız fonksiyon içinde
içe aktarılır (CI ve sunucu torch kurmaz; `torch_var()` ile denetlenir).
"""

import os

import numpy as np

from ml.similarity import Gomucu, birim, standart_agirlikli

AE_URETIM_TOHUMLARI = (0, 1, 2, 3, 4)
OGRENME_ORANI = 1e-3
AGIRLIK_CURUMESI = 1e-5
YIGIN = 256
EN_COK_EPOCH = 400
SABIR = 25
DOGRULAMA_PAYI = 0.15


def torch_var():
    try:
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


def _egit(Z, k, gizli, tohum):
    """Tek ağ eğitir; kodlayıcıyı (eval kipinde) döndürür. Erken durdurma: satırların %15'inde MSE."""

    import torch
    from torch import nn

    torch.manual_seed(tohum)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(min(4, os.cpu_count() or 1))

    X = torch.tensor(Z, dtype=torch.float32)
    giris = X.shape[1]
    kodlayici = nn.Sequential(nn.Linear(giris, gizli), nn.ReLU(), nn.Linear(gizli, k))
    cozucu = nn.Sequential(nn.Linear(k, gizli), nn.ReLU(), nn.Linear(gizli, giris))
    model = nn.Sequential(kodlayici, cozucu)
    opt = torch.optim.Adam(model.parameters(), lr=OGRENME_ORANI, weight_decay=AGIRLIK_CURUMESI)

    rng = np.random.default_rng(tohum)
    sira = rng.permutation(len(X))
    n_dog = max(1, int(round(len(X) * DOGRULAMA_PAYI)))
    dog, egitim = X[sira[:n_dog]], X[sira[n_dog:]]

    en_iyi, en_iyi_durum, bekleme = float("inf"), None, 0
    for _ in range(EN_COK_EPOCH):
        model.train()
        for b in torch.randperm(len(egitim)).split(YIGIN):
            opt.zero_grad()
            kayip = nn.functional.mse_loss(model(egitim[b]), egitim[b])
            kayip.backward()
            opt.step()

        model.eval()
        with torch.no_grad():
            d = nn.functional.mse_loss(model(dog), dog).item()
        if d < en_iyi - 1e-6:
            en_iyi, bekleme = d, 0
            en_iyi_durum = {a: v.clone() for a, v in model.state_dict().items()}
        else:
            bekleme += 1
            if bekleme >= SABIR:
                break

    model.load_state_dict(en_iyi_durum)
    model.eval()
    return kodlayici


def ae_kur(M, agirliklar, k, gizli, tohumlar=AE_URETIM_TOHUMLARI):
    """Autoencoder `Gomucu`'su: `donustur` satır başına len(tohumlar)*k boyutlu birim vektör verir."""

    import torch

    Z, uygula = standart_agirlikli(M, agirliklar)
    kodlayicilar = [_egit(Z, k, gizli, t) for t in tohumlar]
    olcek = 1 / np.sqrt(len(kodlayicilar))

    def donustur(M2):
        X = torch.tensor(uygula(M2), dtype=torch.float32)
        with torch.no_grad():
            parcalar = [birim(kod(X).numpy().astype(np.float64)) for kod in kodlayicilar]
        return np.hstack(parcalar) * olcek

    return Gomucu("ae", int(k), donustur)
