import numpy as np
import pytest

from ml.potential import metrikler


def test_mukemmel_siralama():
    gercek = np.arange(100, dtype=float)
    m = metrikler(gercek * 2, gercek)

    assert m["spearman"] == pytest.approx(1.0)
    assert m["ilk10_isabeti"] == 1.0          # tahmini ilk %10'un hepsi gerçek ilk %25'te


def test_ters_siralama_ilk10_isabeti_sifir():
    gercek = np.arange(100, dtype=float)
    m = metrikler(-gercek, gercek)

    assert m["spearman"] == pytest.approx(-1.0)
    assert m["ilk10_isabeti"] == 0.0
