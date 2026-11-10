import pytest
import requests

from ingest.http_client import FetchError, PoliteHttpClient


class SahteCevap:
    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text


class SahteOturum:
    def __init__(self, cevaplar):
        self.cevaplar = list(cevaplar)
        self.istenenler = []
        self.headers = {}

    def get(self, url, timeout=None):
        self.istenenler.append(url)
        cevap = self.cevaplar.pop(0)

        if isinstance(cevap, Exception):
            raise cevap

        return cevap


class SahteSaat:
    def __init__(self):
        self.simdi = 0.0
        self.beklemeler = []

    def clock(self):
        return self.simdi

    def sleep(self, saniye):
        self.beklemeler.append(saniye)
        self.simdi += saniye


def istemci(tmp_path, cevaplar, **kw):
    saat = SahteSaat()
    oturum = SahteOturum(cevaplar)
    c = PoliteHttpClient(
        cache_dir=tmp_path, session=oturum, sleep=saat.sleep, clock=saat.clock, **kw
    )
    return c, oturum, saat


def test_basarili_cevap_doner_ve_onbellege_yazilir(tmp_path):
    c, oturum, _ = istemci(tmp_path, [SahteCevap(200, "merhaba")])

    assert c.get_text("https://site.com/a") == "merhaba"
    assert c.get_text("https://site.com/a", max_age=3600) == "merhaba"
    assert len(oturum.istenenler) == 1


def test_max_age_none_ise_onbellek_okunmaz(tmp_path):
    c, oturum, _ = istemci(tmp_path, [SahteCevap(200, "v1"), SahteCevap(200, "v2")])

    c.get_text("https://site.com/a")

    assert c.get_text("https://site.com/a") == "v2"
    assert len(oturum.istenenler) == 2


def test_ayni_siteye_istekler_arasinda_bekler(tmp_path):
    c, _, saat = istemci(
        tmp_path, [SahteCevap(200, "1"), SahteCevap(200, "2")], min_delay=3.0
    )

    c.get_text("https://site.com/a")
    c.get_text("https://site.com/b")

    assert saat.beklemeler == [3.0]


def test_gecici_hatada_tekrar_dener(tmp_path):
    c, oturum, _ = istemci(
        tmp_path,
        [requests.Timeout("yavas"), SahteCevap(503), SahteCevap(200, "tamam")],
        max_retries=3,
    )

    assert c.get_text("https://site.com/a") == "tamam"
    assert len(oturum.istenenler) == 3


def test_cevap_yarida_kesilirse_tekrar_dener(tmp_path):
    # FotMob bazen cevabı yarıda keser (ChunkedEncodingError); tüm lig düşmesin
    c, oturum, _ = istemci(
        tmp_path,
        [
            requests.exceptions.ChunkedEncodingError("Response ended prematurely"),
            SahteCevap(200, "tamam"),
        ],
        max_retries=3,
    )

    assert c.get_text("https://site.com/a") == "tamam"
    assert len(oturum.istenenler) == 2


def test_kalici_hatada_hemen_vazgecer(tmp_path):
    c, oturum, _ = istemci(tmp_path, [SahteCevap(404)])

    with pytest.raises(FetchError) as hata:
        c.get_text("https://site.com/yok")

    assert hata.value.status_code == 404
    assert len(oturum.istenenler) == 1


def test_denemeler_bitince_son_hatayi_firlatir(tmp_path):
    c, oturum, _ = istemci(
        tmp_path, [SahteCevap(503), SahteCevap(503)], max_retries=1
    )

    with pytest.raises(FetchError):
        c.get_text("https://site.com/a")

    assert len(oturum.istenenler) == 2
