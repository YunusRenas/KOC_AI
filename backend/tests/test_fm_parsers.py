import gzip
from datetime import date
from pathlib import Path

import pytest

from ingest.fotmob.parsers import (
    ParseError,
    parse_league_teams,
    parse_player,
    parse_team_squad,
    team_offers_squad,
)


FIXTURES = Path(__file__).parent / "fixtures"


def sayfa(ad):
    with gzip.open(FIXTURES / f"{ad}.gz", "rt", encoding="utf-8") as f:
        return f.read()


def test_lig_takimlari():
    takimlar = parse_league_teams(sayfa("fm_league_48.html"))

    assert len(takimlar) == 24
    assert {"fotmob_id": 10003, "name": "Swansea City"} in takimlar


def test_takim_kadrosu_teknik_ekibi_icermez():
    oyuncular = parse_team_squad(sayfa("fm_team_8687.html"))

    assert len(oyuncular) == 26
    assert all(o["position_group"] != "coach" for o in oyuncular)

    gutesa = next(o for o in oyuncular if o["fotmob_id"] == 1666979)
    assert gutesa["name"] == "Ivan Guteša"
    assert gutesa["date_of_birth"] == date(2002, 4, 4)
    assert gutesa["team_fotmob_id"] == 8687


def test_tam_veri_seviyesindeki_oyuncu():
    p = parse_player(sayfa("fm_player_292462.html"))

    assert p["profile"]["name"] == "Mohamed Salah"
    assert p["profile"]["date_of_birth"] == date(1992, 6, 15)
    assert p["profile"]["height_cm"] == 175

    sezon = p["season_stats"]
    assert sezon["league_fotmob_id"] == 71
    assert sezon["minutes"] == 558
    assert sezon["stats"]["expected_goals"]["value"] == pytest.approx(3.9)
    assert 0 <= sezon["stats"]["expected_goals"]["pct90"] <= 100

    assert len(p["matches"]) == 60
    assert len(p["shots"]) == 20
    assert all(s["xg"] is not None for s in p["shots"])
    assert any(poz["is_main"] for poz in p["positions"])


def test_temel_veri_seviyesindeki_oyuncu_reytingi_bos():
    p = parse_player(sayfa("fm_player_bul.html"))

    assert set(p["season_stats"]["stats"]) == {
        "goals", "assists", "minutes_played", "yellow_cards", "red_cards"
    }
    assert "expected_goals" not in p["season_stats"]["stats"]
    assert p["shots"] == []

    # Detaylı veri olmayan lig maçlarında FotMob 0 gösterir; biz None saklarız
    lig_maclari = [m for m in p["matches"] if m["league_fotmob_id"] == 270]
    assert lig_maclari and all(m["rating"] is None for m in lig_maclari)


def test_veri_olmayan_sayfa_parse_error():
    with pytest.raises(ParseError):
        parse_player("<html></html>")


def test_kadro_sekmesi_olmayan_takim_kadro_sunmaz():
    # FotMob bazı küçük liglerde (TUR2, MKD1, ...) kadro sekmesi yayınlamıyor; kadro sayfası HTTP 500 veriyor
    assert team_offers_squad(sayfa("fm_team_8687.html")) is True
    assert team_offers_squad(sayfa("fm_team_10182_kadrosuz.html")) is False


def test_next_data_etiketinde_ek_ozellik_olsa_da_okunur():
    # 2026-11-24: FotMob etikete crossorigin="anonymous" ekledi; tüm ligler düştü.
    from ingest.fotmob.parsers import page_props

    html = (
        '<script id="__NEXT_DATA__" type="application/json" crossorigin="anonymous">'
        '{"props":{"pageProps":{"a":1}}}</script>'
    )

    assert page_props(html) == {"a": 1}
