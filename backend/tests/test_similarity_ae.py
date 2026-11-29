import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")

from ml.similarity_ae import ae_kur  # noqa: E402
from ml.similarity import komsular  # noqa: E402


def _kumeli_M(n=300, sutun=12, tohum=0):
    rng = np.random.default_rng(tohum)
    merkez = rng.normal(0, 3, size=(3, sutun))
    etiket = np.repeat(np.arange(3), n // 3)
    X = merkez[etiket] + rng.normal(0, 0.5, size=(len(etiket), sutun))
    return pd.DataFrame(X, columns=[f"s{i}" for i in range(sutun)]), etiket


def test_ae_tekrarlanabilir():
    M, _ = _kumeli_M()
    E1 = ae_kur(M, {}, k=4, gizli=32, tohumlar=(0, 1)).donustur(M)
    E2 = ae_kur(M, {}, k=4, gizli=32, tohumlar=(0, 1)).donustur(M)
    assert np.array_equal(E1, E2)


def test_ae_birim_ve_ortalama_kosinus():
    M, _ = _kumeli_M()
    g = ae_kur(M, {}, k=4, gizli=32, tohumlar=(0, 1))
    E = g.donustur(M)
    assert g.ad == "ae" and g.bilesen == 4
    assert E.shape == (len(M), 8)
    assert np.allclose(np.diag(E @ E.T), 1.0, atol=1e-5)


def test_ae_kumeleri_ayirir():
    M, etiket = _kumeli_M()
    E = ae_kur(M, {}, k=4, gizli=32, tohumlar=(0,)).donustur(M)
    sira, _ = komsular(E, k=5)
    assert np.mean(etiket[sira] == etiket[:, None]) > 0.9
