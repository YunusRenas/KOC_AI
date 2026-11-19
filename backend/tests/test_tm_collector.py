import gzip
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from ingest.http_client import FetchError
from ingest.leagues import BY_KEY
from ingest.parquet_store import latest_snapshot, write_snapshot
from ingest.runs import IngestRun
from ingest.transfermarkt import collector
from ingest.transfermarkt.collector import collect_injuries, collect_league_injured, collect_squads, run_injuries
from ingest.transfermarkt.secim import kontrolleri_oku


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
        self.sureler = {}
        self.onbellek = {}          # url → önbellek dosyası (gerçek istemcideki _cache_path yerine)
        self.bos_yol = None

    def _cache_path(self, url):
        return self.onbellek.get(url, self.bos_yol or Path("yok/yok.html"))

    def get_text(self, url, max_age=None):
        self.istenenler.append(url)
        self.sureler[url] = max_age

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
    donus = collect_league_injured(BY_KEY["ENG1"], istemci)
    assert len(donus) == 80 and donus[223979] is None
    assert istemci.istenenler == ["https://www.transfermarkt.com/x/verletztespieler/wettbewerb/GB1"]


BUGUN = date(2026, 11, 19)


@pytest.fixture
def hazirlik(tmp_path, monkeypatch):
    """ENG1 kadrosu 1, 2, 3; önceki sakatlık görüntüsünde 1 ve 9 (9 kadrodan ayrılmış) için kapanmış birer satır;
    hepsi dün kontrol edilmiş; FotMob'a göre 2 sakat."""

    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    dun = date(2026, 11, 18)
    write_snapshot([{"tm_id": i} for i in (1, 2, 3)], "transfermarkt", "squads", "ENG1", gun=dun)
    write_snapshot([{"player_tm_id": tm_id, "injury_raw": "Knock", "date_from": date(2024, 12, 1),
                     "date_until": date(2025, 1, 1)} for tm_id in (1, 9)],
                   "transfermarkt", "injuries", "ENG1", gun=dun)
    kontroller = {i: pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1) for i in (1, 2, 3)}
    write_snapshot([{"tm_id": i, "checked_at": z.isoformat()} for i, z in kontroller.items()],
                   "transfermarkt", "injury_checks", "ENG1", gun=dun)

    @contextmanager
    def sahte_run(*args, **kwargs):
        yield IngestRun(run_id=0)

    monkeypatch.setattr(collector, "ingest_run", sahte_run)
    monkeypatch.setattr(collector, "_fotmob_sakat_tm", lambda bugun: {2})
    istemci = SahteIstemci({"/verletztespieler/": "<html></html>",
                            "/verletzungen/spieler/": sayfa("tm_injuries_salah.html")})

    return SimpleNamespace(istemci=istemci, kontroller=kontrolleri_oku("ENG1"))


def indirilen_oyuncular(istemci):
    return {u.split("/spieler/")[1].split("/")[0] for u in istemci.istenenler if "/verletzungen/spieler/" in u}


def test_akilli_mod_yalniz_secileni_indirir_ve_tam_dosya_yazar(hazirlik):
    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    # fotmob → 2; kota ceil(3/12) = 1 → eşit kontrol tarihlerinde küçük kimlik → 1
    assert indirilen_oyuncular(hazirlik.istemci) == {"1", "2"}
    df = pd.read_parquet(latest_snapshot("transfermarkt", "injuries", "ENG1"))
    assert 2 in set(df.player_tm_id)
    assert 9 not in set(df.player_tm_id)          # kadrodan ayrılan düştü
    k = kontrolleri_oku("ENG1")
    assert set(k) == {1, 2, 3} and k[2] > k[3]


def test_indirme_hatasinda_eski_satir_ve_eski_kontrol_korunur(hazirlik):
    hazirlik.istemci.hatali = ("/verletzungen/spieler/1",)
    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    df = pd.read_parquet(latest_snapshot("transfermarkt", "injuries", "ENG1"))
    assert (df.player_tm_id == 1).sum() == 1      # eski tek satır duruyor
    assert kontrolleri_oku("ENG1")[1] == hazirlik.kontroller[1]


def test_isaret_hatasi_taramayi_durdurmaz(hazirlik, monkeypatch, caplog):
    monkeypatch.setattr(collector, "_fotmob_sakat_tm", lambda bugun: 1 / 0)
    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert "fotmob işareti alınamadı" in caplog.text
    assert indirilen_oyuncular(hazirlik.istemci) == {"1"}     # yalnız kota
    assert latest_snapshot("transfermarkt", "injury_checks", "ENG1") is not None


def test_tam_mod_herkesi_indirir(hazirlik):
    run_injuries(["ENG1"], hazirlik.istemci, tam=True, bugun=BUGUN)

    assert sum("/verletzungen/spieler/" in u and "/page/" not in u for u in hazirlik.istemci.istenenler) == 3


def test_ilk_kez_taranan_ligde_herkes_indirilir(hazirlik, tmp_path, monkeypatch):
    for veri in ("injuries", "injury_checks"):
        for f in (tmp_path / "transfermarkt" / veri).glob("date=*/ENG1.parquet"):
            f.unlink()
    hazirlik.istemci._cache_path = lambda url: tmp_path / "yok.html"

    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert indirilen_oyuncular(hazirlik.istemci) == {"1", "2", "3"}
    assert set(kontrolleri_oku("ENG1")) == {1, 2, 3}


def test_tm_listesi_alinamazsa_butun_acik_sakatliklar_indirilir(hazirlik, tmp_path):
    write_snapshot([{"player_tm_id": 3, "injury_raw": "Knock", "date_from": date(2026, 11, 1), "date_until": None}],
                   "transfermarkt", "injuries", "ENG1", gun=date(2026, 11, 18))
    hazirlik.istemci.hatali = ("/verletztespieler/",)

    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert "3" in indirilen_oyuncular(hazirlik.istemci)


def test_listede_ayni_tarihle_duran_sakat_indirilmez(hazirlik, monkeypatch):
    write_snapshot([{"player_tm_id": 3, "injury_raw": "Knock", "date_from": date(2026, 11, 1), "date_until": None}],
                   "transfermarkt", "injuries", "ENG1", gun=date(2026, 11, 18))
    monkeypatch.setattr(collector, "collect_league_injured", lambda lig, istemci: {3: None})

    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert indirilen_oyuncular(hazirlik.istemci) == {"1", "2"}    # 3 hâlâ aynı sakatlıkta → atlandı


def test_ilk_taramasi_yarida_kalan_ligde_onbellek_kontrol_sayilmaz(hazirlik, tmp_path):
    """Önceki sakatlık dosyası yokken önbellekteki sayfalar 'kontrol edildi' sayılırsa o oyuncular dosyaya hiç girmez."""
    for veri in ("injuries", "injury_checks"):
        for f in (tmp_path / "transfermarkt" / veri).glob("date=*/ENG1.parquet"):
            f.unlink()
    for i in (1, 2, 3):
        yol = tmp_path / f"cache{i}.html"
        yol.write_text("x")
        hazirlik.istemci.onbellek[f"https://www.transfermarkt.com/x/verletzungen/spieler/{i}"] = yol

    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert indirilen_oyuncular(hazirlik.istemci) == {"1", "2", "3"}


def test_gunluk_guncellemenin_tazeledigi_sayfa_onbellekten_okunur(hazirlik, tmp_path):
    """HAFIF güncellemesi oyuncu 3'ün sayfasını son kontrolden sonra indirdiyse haftalık tarama onu da alır
    (ağa gitmeden, 7 günlük önbellekle) — yoksa eski satırlar taze bilgiyi ezer."""
    url = "https://www.transfermarkt.com/x/verletzungen/spieler/3"
    yol = tmp_path / "cache3.html"
    yol.write_text("x")                          # değişiklik zamanı = şimdi > dünkü kontrol
    hazirlik.istemci.onbellek[url] = yol

    run_injuries(["ENG1"], hazirlik.istemci, bugun=BUGUN)

    assert "3" in indirilen_oyuncular(hazirlik.istemci)
    assert hazirlik.istemci.sureler[url] == collector.SAKATLIK_MAX_AGE
