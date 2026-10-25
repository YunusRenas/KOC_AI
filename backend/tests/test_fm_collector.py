import gzip
import json
from pathlib import Path

from ingest.fotmob.collector import collect_players, collect_squads
from ingest.http_client import FetchError
from ingest.leagues import BY_KEY
from ingest.runs import IngestRun


FIXTURES = Path(__file__).parent / "fixtures"


def sayfa(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


class SahteIstemci:
    def __init__(self, eslemeler):
        self.eslemeler = eslemeler

    def get_text(self, url, max_age=None):
        for parca, html in self.eslemeler.items():
            if parca in url:
                return html

        raise FetchError(url, "HTTP 404", 404)


def test_kadro_toplama():
    istemci = SahteIstemci({
        "/leagues/48/": sayfa("fm_league_48.html"),
        "/teams/10003/": sayfa("fm_team_8687.html"),  # tek takımın sayfası var, diğerleri 404
    })
    run = IngestRun(run_id=0)

    satirlar = collect_squads(BY_KEY["ENG2"], istemci, run)

    assert run.items_ok == 1
    assert run.items_failed == 23
    assert len(satirlar) == 26
    assert all(s["competition_key"] == "ENG2" for s in satirlar)


def test_kadro_sekmesi_olmayan_takim_hata_degil_atlandi_sayilir():
    istemci = SahteIstemci({
        "/leagues/48/": sayfa("fm_league_48.html"),
        # kadro sayfası yok (hata), ana sayfada kadro sekmesi yok → kaynakta yok
        "/teams/10003/overview/": sayfa("fm_team_10182_kadrosuz.html"),
    })
    run = IngestRun(run_id=0)

    satirlar = collect_squads(BY_KEY["ENG2"], istemci, run)

    assert (run.items_ok, run.items_skipped, run.items_failed) == (0, 1, 23)
    assert satirlar == []


def test_oyuncu_toplama_hatali_sayfayi_atlar():
    istemci = SahteIstemci({
        "/players/292462/": sayfa("fm_player_292462.html"),
        "/players/1356431/": sayfa("fm_player_bul.html"),
        "/players/5/": "<html>bozuk</html>",
    })
    run = IngestRun(run_id=0)

    veriler = collect_players([292462, 1356431, 5], istemci, run)

    assert run.items_ok == 2
    assert run.items_failed == 1
    assert len(veriler["profiles"]) == 2
    assert len(veriler["shots"]) == 20

    salah = next(s for s in veriler["season_stats"] if s["fotmob_id"] == 292462)
    assert "expected_goals" in json.loads(salah["stats"])
