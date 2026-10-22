from datetime import date

from assistant.asistan import karar
from assistant.varliklar import Varliklar


def v(oyuncular=(), kulupler=(), **kw):
    x = Varliklar(**kw)
    x.players = [{"id": i, "name": f"O{i}"} for i in oyuncular]
    x.clubs = [{"id": i, "name": f"K{i}"} for i in kulupler]
    return x


def test_oyuncu_niyeti_varliktan_ya_da_baglamdan():
    assert karar("player_profile", v([5]), "", {}) == ("player_profile", {"player": 5})
    # "peki onun sakatlıkları?" → son konuşulan oyuncu
    assert karar("player_injuries", v(), "", {"player_id": 9}) == ("player_injuries", {"player": 9})
    assert karar("player_stats", v(), "", {}) == (None, "player")


def test_benzer_oyuncu_butce_ve_ucuz():
    arac, p = karar("similar_players", v([5], filters={"max_value": 5_000_000}), "OYUNCUADI yerine daha ucuz", {})
    assert arac == "similar_players" and p == {"player": 5, "max_value": 5_000_000, "cheaper": True}


def test_karsilastirma_baglamla_tamamlanir():
    assert karar("compare_players", v([1, 2]), "", {}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([2]), "", {"player_id": 1}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([2]), "", {}) == (None, "two_players")


def test_oyuncu_bulma_sadece_bilinen_filtreler():
    x = v(filters={"age_max": 22, "regions": ["balkans"], "contract_until_max": date(2027, 6, 30), "bilinmeyen": 1})
    arac, p = karar("find_players", x, "", {})
    assert arac == "find_players" and p == {"age_max": 22, "regions": ["balkans"], "contract_until_max": date(2027, 6, 30)}


def test_takim_analizi_ve_rakip_takim_baglami():
    assert karar("team_analysis", v(kulupler=[7], last_n=5), "", {}) == ("team_analysis", {"club": 7, "last": 5})
    # "rakip takım ... kaç gol attı" → son konuşulan kulüp
    assert karar("team_analysis", v(), "rakip takim", {"club_id": 8}) == ("team_analysis", {"club": 8, "last": 10})
    assert karar("next_match", v(), "siradaki rakibimiz kim", {"my_club_id": 3}) == ("next_match", {"club": 3})


def test_mac_tahmini_biz():
    assert karar("predict_match", v(kulupler=[1, 2]), "", {}) == ("predict_match", {"home": 1, "away": 2})
    assert karar("predict_match", v(kulupler=[2]), "biz KULUPADI yener miyiz", {"my_club_id": 1}) == \
        ("predict_match", {"home": 1, "away": 2})
    assert karar("predict_match", v(kulupler=[2]), "KULUPADI yener mi", {}) == (None, "two_clubs")


def test_aracsiz_niyetler():
    assert karar("greeting_help", v(), "merhaba", {}) == (None, None)
    assert karar("out_of_scope", v(), "hava nasil", {}) == (None, None)
