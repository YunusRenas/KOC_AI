import numpy as np
import pandas as pd
import pytest

from features.league_coefficient import zorluk_tahmini


def test_bilinen_zorluklar_geri_bulunur():
    """Gerçek zorlukları bilinen yapay transferlerden yöntem aynı değerleri bulmalı."""

    gercek = {"ENG1": 0.0, "TUR1": -0.5, "BUL1": -1.2}
    rng = np.random.default_rng(0)
    satirlar = []

    for _ in range(3000):
        once, sonra = rng.choice(list(gercek), size=2, replace=False)
        y = gercek[once] - gercek[sonra] + rng.normal(0, 0.3)
        satirlar.append({"lig": once, "lig_sonra": sonra, "y": y})

    z = zorluk_tahmini(pd.DataFrame(satirlar), ridge=0.1)

    assert z["ENG1"] == 0.0
    assert z["TUR1"] == pytest.approx(-0.5, abs=0.05)
    assert z["BUL1"] == pytest.approx(-1.2, abs=0.05)


def test_zor_lige_gecen_oyuncunun_uretimi_duser():
    # BUL1 → ENG1 geçişlerinde üretim düşüyor (y < 0) → BUL1 daha kolay (negatif zorluk)
    gecis = pd.DataFrame({"lig": ["BUL1"] * 50, "lig_sonra": ["ENG1"] * 50, "y": [-0.8] * 50})

    z = zorluk_tahmini(gecis, ridge=0.01)

    assert z["BUL1"] < z["ENG1"] == 0.0
