from types import SimpleNamespace

from hesap.istemci import istemci_ip


def test_istemci_ip_istekten():
    assert istemci_ip(SimpleNamespace(client=SimpleNamespace(host="1.2.3.4"))) == "1.2.3.4"


def test_istemci_yoksa_soru_isareti():
    assert istemci_ip(SimpleNamespace(client=None)) == "?"
