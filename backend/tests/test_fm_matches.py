import gzip
import inspect
from pathlib import Path

from ingest.fotmob import matches


FIXTURES = Path(__file__).parent / "fixtures"


def _oku(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


class SahteRun:
    def __init__(self):
        self.items_failed = 0
        self.items_skipped = 0
        self.items_ok = 0

    def ok(self):
        self.items_ok += 1

    def failed(self, hata):
        self.items_failed += 1

    def skipped(self, neden):
        self.items_skipped += 1


class SahteIstemci:
    def __init__(self, sayfalar):
        self.sayfalar = sayfalar

    def get_text(self, url, max_age=None):
        sonuc = self.sayfalar[url]

        if isinstance(sonuc, Exception):
            raise sonuc

        return sonuc


def _fikstur(*maclar):
    def sahte(key, fotmob_id, client, run, sezon_sayisi=1):
        return [{"match_id": i, "finished": True, "date": None, "season": "2025/2026"} for i in maclar]

    return sahte


def _kur(monkeypatch, maclar, sayfalar):
    monkeypatch.setattr(matches, "fikstur_topla", _fikstur(*maclar))
    return SahteIstemci(sayfalar), SahteRun()


TUR_SAYFA = _oku("fm_match_TUR1_5904767.html")
SRB_SAYFA = _oku("fm_match_SRB1_1000015153.html")


def test_istatistik_toplanir_isi_haritasi_istenmez(monkeypatch):
    istemci, run = _kur(monkeypatch, [5904767, 1000015153], {
        matches.mac_adresi(5904767): TUR_SAYFA,
        matches.mac_adresi(1000015153): SRB_SAYFA,
    })
    sonuc = matches.collect("TUR1", istemci, run)
    assert {r["match_id"] for r in sonuc["player_stats"]} == {5904767, 1000015153}
    assert "touches" not in sonuc and run.items_failed == 0


def test_istatistiksiz_lig_kaynakta_yok(monkeypatch):
    istemci, run = _kur(monkeypatch, [5804949], {
        matches.mac_adresi(5804949): _oku("fm_match_MKD1_5804949.html"),
    })
    sonuc = matches.collect("MKD1", istemci, run)
    assert run.items_skipped == 1 and sonuc["player_stats"] == []


def test_varsayilan_iki_sezon():
    assert inspect.signature(matches.collect).parameters["sezon_sayisi"].default == 2
    assert inspect.signature(matches.run_league).parameters["sezon_sayisi"].default == 2
