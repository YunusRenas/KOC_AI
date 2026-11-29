import sys


def test_torch_yokken_false(monkeypatch):
    monkeypatch.setitem(sys.modules, "torch", None)
    from ml.similarity_ae import torch_var

    assert torch_var() is False
