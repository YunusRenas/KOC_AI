import pytest

from assistant.araclar import ARACLAR, calistir


BEKLENEN = {"player_profile", "player_stats", "player_injuries", "player_goals", "compare_players", "find_players",
            "similar_players", "team_analysis", "next_match", "predict_match", "watchlist", "watchlist_add",
            "watchlist_remove"}


def test_arac_kaydi_ve_aciklamalar():
    assert BEKLENEN <= set(ARACLAR)
    assert all(a.aciklama for a in ARACLAR.values())


def test_gecersiz_girdi_dogrulama_hatasi_verir():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        calistir("compare_players", {"players": ["tek oyuncu"]})


@pytest.fixture
def ornek_oyuncu():
    """Veritabanındaki en değerli aktif oyunculardan biri (veri değişse de test çalışsın)."""

    from db import get_connection

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT id, name FROM core.players WHERE is_active AND market_value_eur IS NOT NULL "
                    "ORDER BY market_value_eur DESC LIMIT 2;")
        satirlar = cur.fetchall()
    conn.close()
    if len(satirlar) < 2:
        pytest.skip("Oyuncu verisi yok")
    return satirlar


@pytest.mark.db
def test_oyuncu_araclari_adla_ve_kimlikle(ornek_oyuncu):
    (pid, ad), (pid2, _) = ornek_oyuncu

    r = calistir("player_profile", {"player": ad})
    assert r["ok"] and r["player"]["id"] == pid

    assert calistir("player_profile", {"player": pid})["player"]["name"] == ad
    assert calistir("player_stats", {"player": pid})["ok"]
    assert calistir("player_injuries", {"player": pid})["ok"]
    assert "summary" in calistir("player_goals", {"player": pid})
    assert len(calistir("compare_players", {"players": [pid, pid2]})["players"]) == 2


@pytest.mark.db
def test_bulunamayan_oyuncu_acik_hata_doner():
    r = calistir("player_profile", {"player": "qqqxzzz yokoyuncu"})
    assert r == {"tool": "player_profile", "ok": False, "reason": "not_found", "entity": "player",
                 "query": "qqqxzzz yokoyuncu", "candidates": []}


@pytest.mark.db
def test_oyuncu_bulma_filtreleri():
    r = calistir("find_players", {"position": "Defender", "age_max": 24, "limit": 5})
    assert r["ok"] and len(r["players"]) <= 5
    assert all(p["age"] <= 24 for p in r["players"])
