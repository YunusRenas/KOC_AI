import gzip
from pathlib import Path

from ingest.http_client import FetchError
from ingest.leagues import BY_KEY
from ingest.runs import IngestRun
from ingest.transfermarkt.collector import collect_injuries, collect_league_injured, collect_squads


FIXTURES = Path(__file__).parent / "fixtures"


def sayfa(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


class SahteIstemci:
    """URL parçasına göre kayıtlı sayfa döndürür; eşleşme yoksa 404 fırlatır."""

    def __init__(self, eslemeler, hatali=()):
        self.eslemeler = eslemeler
        self.hatali = hatali
        self.istenenler = []

    def get_text(self, url, max_age=None):
        self.istenenler.append(url)

        if any(parca in url for parca in self.hatali):
            raise FetchError(url, "HTTP 503", 503)

        for parca, html in self.eslemeler.items():
            if parca in url:
                return html

        raise FetchError(url, "HTTP 404", 404)


def test_kadro_toplama_bir_kulup_hata_verse_de_devam_eder():
    istemci = SahteIstemci(
        {"/wettbewerb/BU1": sayfa("tm_competition_BU1.html"), "/kader/": sayfa("tm_squad_zeta.html")},
        hatali=("/kader/verein/156/",),  # Levski'nin kadro sayfası çökmüş olsun
    )
    run = IngestRun(run_id=0)

    satirlar = collect_squads(BY_KEY["BUL1"], istemci, run)

    assert run.items_ok == 13
    assert run.items_failed == 1
    assert run.status == "partial"
    assert len(satirlar) == 13 * 27
    assert {"club_tm_id", "club_name", "competition_key", "scraped_at"} <= satirlar[0].keys()
    assert all(s["competition_key"] == "BUL1" for s in satirlar)


def test_sakatlik_toplama_sayfalamayi_takip_eder():
    html = sayfa("tm_injuries_salah.html")
    istemci = SahteIstemci({"/verletzungen/spieler/148455": html})
    run = IngestRun(run_id=0)

    satirlar = collect_injuries([148455, 999], istemci, run)

    # 999 için sayfa yok (404) → hata sayılır, diğeri işlenir
    assert run.items_ok == 1
    assert run.items_failed == 1
    assert any(u.endswith("/148455/page/2") for u in istemci.istenenler)
    assert len(satirlar) == 30  # 2 sayfa × 15 (sahte istemci aynı sayfayı döndürüyor)
    assert all(s["player_tm_id"] == 148455 for s in satirlar)


def test_lig_sakat_listesi_dogru_adresten_okunur():
    istemci = SahteIstemci({"/verletztespieler/wettbewerb/GB1": sayfa("tm_injured_GB1.html")})
    ids = collect_league_injured(BY_KEY["ENG1"], istemci)
    assert len(ids) == 80
    assert istemci.istenenler == ["https://www.transfermarkt.com/x/verletztespieler/wettbewerb/GB1"]
