from hesap import sifre
from hesap.sinir import GirisSiniri


def test_ozet_dogrulanir():
    ozet = sifre.ozet("dogru-sifre-1")
    assert ozet.startswith("scrypt$16384$8$1$")
    assert sifre.dogru_mu("dogru-sifre-1", ozet) is True
    assert sifre.dogru_mu("yanlis-sifre", ozet) is False


def test_ayni_sifre_farkli_ozet():
    assert sifre.ozet("ayni-sifre-1") != sifre.ozet("ayni-sifre-1")


def test_kullanilamaz_ozet():
    assert sifre.dogru_mu("x", "!") is False
    assert sifre.dogru_mu("x", "bozuk$biçim") is False


def test_gecici_sifre():
    a, b = sifre.gecici(), sifre.gecici()
    assert len(a) == 12
    assert not set("0O1lI") & set(a)
    assert a != b


def test_kural():
    assert sifre.kural_hatasi("123456789") == "too_short"
    assert sifre.kural_hatasi("1234567890") is None


def test_giris_siniri():
    an = [1000.0]
    sinir = GirisSiniri(saat=lambda: an[0])
    anahtar = "ali|127.0.0.1"
    for _ in range(9):
        sinir.hatali(anahtar)
    assert sinir.engelli_mi(anahtar) is False
    sinir.hatali(anahtar)
    assert sinir.engelli_mi(anahtar) is True
    sinir.temizle(anahtar)
    assert sinir.engelli_mi(anahtar) is False

    for _ in range(10):
        sinir.hatali(anahtar)
    assert sinir.engelli_mi(anahtar) is True
    an[0] += 900
    assert sinir.engelli_mi(anahtar) is False
