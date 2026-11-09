import gzip
from datetime import date
from pathlib import Path

from ingest.bundesliga.collector import SITEMAP, collect, dogrula, on_eslestir, oyuncu_adresi, slug
from ingest.http_client import FetchError


FIXTURES = Path(__file__).parent / "fixtures"


def _oku(ad):
    with gzip.open(FIXTURES / ad, "rt", encoding="utf-8") as f:
        return f.read()


def test_slug():
    assert slug("Bakery Jatta") == "bakery-jatta"
    assert slug("Saël Kumbedi") == "sael-kumbedi"
    assert slug("Martin Ødegaard") == "martin-odegaard"


def test_on_eslestir_birebir_ve_benzer():
    oyuncular = [{"id": 1, "name": "Bakery Jatta"}, {"id": 2, "name": "Harry Kane"}, {"id": 3, "name": "Yok Böyle"},
                 {"id": 4, "name": "Louey Ben Farhat"}]
    assert on_eslestir(["bakery-jatta", "harry-kane", "louey-benfarhat"], oyuncular) == \
        {1: "bakery-jatta", 2: "harry-kane", 4: "louey-benfarhat"}


def test_ayni_slug_tek_oyuncuya():
    oyuncular = [{"id": 5, "name": "Gabriel"}, {"id": 6, "name": "Gabriel"}]
    assert len(on_eslestir(["gabriel"], oyuncular)) == 1


def test_dogrula_dogum_ve_mac():
    sayfa = {"birth_date": date(1998, 6, 6), "matches": 3}
    assert dogrula({"date_of_birth": date(1998, 6, 6)}, sayfa)
    assert not dogrula({"date_of_birth": date(1999, 6, 6)}, sayfa)              # aynı adlı başka oyuncu
    assert not dogrula({"date_of_birth": None}, sayfa)
    assert not dogrula({"date_of_birth": date(1998, 6, 6)}, {**sayfa, "matches": 0})


class _Istemci:
    def __init__(self, sayfalar):
        self.sayfalar = sayfalar

    def get_text(self, url, max_age=None):
        if url not in self.sayfalar:
            raise FetchError(url, "404", 404)
        return self.sayfalar[url]


class _Kayit:
    def __init__(self):
        self.basari, self.hatalar, self.atlanan = 0, [], []

    def ok(self, adet=1):
        self.basari += adet

    def failed(self, hata):
        self.hatalar.append(hata)

    def skipped(self, neden):
        self.atlanan.append(neden)


def test_collect_dogrulama_ve_hata():
    harita = ("<urlset><url><loc>https://www.bundesliga.com/en/player/bakery-jatta</loc></url>"
              "<url><loc>https://www.bundesliga.com/en/player/harry-kane</loc></url>"
              "<url><loc>https://www.bundesliga.com/en/player/sael-kumbedi</loc></url></urlset>")
    istemci = _Istemci({SITEMAP: harita,
                        oyuncu_adresi("bakery-jatta"): _oku("bl_player_bakery-jatta.html.gz"),
                        oyuncu_adresi("harry-kane"): _oku("bl_player_harry-kane.html.gz")})
    oyuncular = [{"id": 1, "name": "Bakery Jatta", "date_of_birth": date(1998, 6, 6), "competition_key": "GER1"},
                 {"id": 2, "name": "Harry Kane", "date_of_birth": date(1990, 1, 1), "competition_key": "GER1"},   # doğum tutmuyor
                 {"id": 3, "name": "Saël Kumbedi", "date_of_birth": date(2005, 3, 26), "competition_key": "GER2"}]  # sayfa 404
    kayit = _Kayit()
    satirlar = collect(istemci, kayit, oyuncular)
    assert [s["player_id"] for s in satirlar] == [1]
    assert satirlar[0]["league"] == "GER1" and satirlar[0]["distance_km"] == 12.7
    assert len(kayit.hatalar) == 1 and kayit.basari == 1 and kayit.atlanan


def test_yarim_cekim_eski_anlik_goruntunun_yerine_gecmez():
    # Final inceleme (2026-11-09): site çekim ortasında engellerse 50 satırlık görüntü 400 satırı silerdi
    from ingest.bundesliga.collector import yazilsin_mi
    assert yazilsin_mi(400, 395, hata=3, denenen=420)                  # olağan hafta
    assert not yazilsin_mi(50, 400, hata=370, denenen=420)             # hata oranı yüksek
    assert not yazilsin_mi(300, 400, hata=0, denenen=300)              # önceki görüntünün %80'inden az
    assert yazilsin_mi(300, 400, hata=0, denenen=300, ayni_sezon=False)  # yeni sezon: sayı düşebilir
    assert yazilsin_mi(10, None, hata=0, denenen=10)                   # ilk çekim
    assert not yazilsin_mi(0, None, hata=0, denenen=0)                 # boş sonuç
