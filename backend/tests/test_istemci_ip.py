from types import SimpleNamespace

from hesap.istemci import ilk_guvenilir_ip, istemci_ip

GUVENILIR = {"10.0.0.1", "10.0.0.2"}


def test_guvenilir_uzak_xff_gercek_ip():
    assert ilk_guvenilir_ip("1.2.3.4, 10.0.0.2", "10.0.0.1", GUVENILIR) == "1.2.3.4"


def test_guvenilmeyen_uzak_xff_yok_sayilir():
    assert ilk_guvenilir_ip("9.9.9.9", "5.6.7.8", GUVENILIR) == "5.6.7.8"


def test_xff_yok_uzak_doner():
    assert ilk_guvenilir_ip(None, "10.0.0.1", GUVENILIR) == "10.0.0.1"
    assert ilk_guvenilir_ip("", "10.0.0.1", GUVENILIR) == "10.0.0.1"


def test_sahte_xff_soldan_sahtelenemez():
    # istemci "8.8.8.8" yazdı, güvenilir vekil gerçek adresi (1.2.3.4) sağa ekledi
    assert ilk_guvenilir_ip("8.8.8.8, 1.2.3.4", "10.0.0.1", GUVENILIR) == "1.2.3.4"


def test_hepsi_guvenilirse_en_soldaki():
    assert ilk_guvenilir_ip("10.0.0.2, 10.0.0.1", "10.0.0.1", GUVENILIR) == "10.0.0.2"


def test_istemci_ip_istekten():
    assert istemci_ip(SimpleNamespace(client=SimpleNamespace(host="1.2.3.4"))) == "1.2.3.4"
    assert istemci_ip(SimpleNamespace(client=None)) == "?"
