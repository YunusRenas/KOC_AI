import gzip
from datetime import date
from pathlib import Path

import pytest

from ingest.transfermarkt.parsers import (
    injury_page_count,
    parse_boy,
    parse_competition_clubs,
    parse_injured_list,
    parse_injured_returns,
    parse_injuries,
    parse_piyasa_degeri,
    parse_squad,
    parse_tarih,
)


FIXTURES = Path(__file__).parent / "fixtures"


def sayfa(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize(
    "metin, beklenen",
    [("€1.62m", 1_620_000), ("€500k", 500_000), ("€1.2bn", 1_200_000_000),
     ("€45.25m", 45_250_000), ("-", None), ("", None),
     # Transfermarkt bazı sayfalarda birimi büyük harfle yazıyor
     ("€8.0M", 8_000_000), ("€600K", 600_000), ("€1.2Bn", 1_200_000_000)],
)
def test_piyasa_degeri(metin, beklenen):
    assert parse_piyasa_degeri(metin) == beklenen


@pytest.mark.parametrize(
    "metin, beklenen",
    [("16/12/2003 (22)", date(2003, 12, 16)), ("30/06/2028", date(2028, 6, 30)),
     ("Dec 16, 2003", date(2003, 12, 16)), ("-", None), (None, None)],
)
def test_tarih(metin, beklenen):
    assert parse_tarih(metin) == beklenen


def test_boy():
    assert parse_boy("1,88m") == 188
    assert parse_boy("-") is None


def test_lig_sayfasindan_kulupler():
    kulupler = parse_competition_clubs(sayfa("tm_competition_BU1.html"))

    assert len(kulupler) == 14
    assert {"tm_id": 156, "slug": "levski-sofia", "name": "Levski Sofia"} in kulupler


def test_detayli_kadro():
    oyuncular = parse_squad(sayfa("tm_squad_zeta.html"))

    assert len(oyuncular) == 27
    assert all(o["date_of_birth"] for o in oyuncular)

    jokovic = next(o for o in oyuncular if o["tm_id"] == 541372)
    assert jokovic["name"] == "Dusan Jokovic"
    assert jokovic["sub_position"] == "Centre-Back"
    assert jokovic["date_of_birth"] == date(1999, 7, 4)
    assert jokovic["height_cm"] == 187
    assert jokovic["foot"] == "right"
    assert jokovic["nationality"] == "Serbia"

    # Özel karakterler bozulmamalı
    assert any(o["name"] == "David Maraš" for o in oyuncular)


def test_sakatlik_gecmisi_ve_sayfalama():
    html = sayfa("tm_injuries_salah.html")
    kayitlar = parse_injuries(html)

    assert len(kayitlar) == 15
    assert kayitlar[0] == {
        "season": "25/26",
        "injury_raw": "Thigh problems",
        "date_from": date(2026, 4, 26),
        "date_until": date(2026, 5, 12),
        "days_out": 17,
        "games_missed": 2,
    }
    assert injury_page_count(html) == 2


def test_tablosuz_sayfa_bos_liste_doner():
    assert parse_squad("<html></html>") == []
    assert parse_injuries("<html></html>") == []
    assert parse_competition_clubs("<html></html>") == []


def test_sakat_listesi_oyuncu_kimliklerini_verir():
    ids = parse_injured_list(sayfa("tm_injured_GB1.html"))
    assert len(ids) == 80 and len(set(ids)) == 80
    assert ids[:3] == [223979, 927353, 362108]


def test_sakat_listesi_tablo_yoksa_bos():
    assert parse_injured_list("<html></html>") == []


def test_sakat_listesi_donus_tarihlerini_verir():
    donus = parse_injured_returns(sayfa("tm_injured_GB1.html"))
    assert list(donus)[:3] == [223979, 927353, 362108]
    assert donus[223979] is None                     # tarih yazılmamış
    assert date(2026, 12, 12) in donus.values()      # Ewen Jaouen
    assert len(donus) == 80
