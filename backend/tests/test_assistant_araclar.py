import pytest

from assistant.araclar import ARACLAR, calistir


BEKLENEN = {"player_profile", "player_stats", "player_injuries", "player_goals", "compare_players", "find_players",
            "similar_players", "team_analysis", "next_match", "predict_match", "watchlist", "watchlist_add",
            "watchlist_remove", "opponent_play", "player_match_profile"}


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



# ---------------- 8.7c: rakip oyunu ve oyuncu maç profili ----------------

def test_opponent_play_hata_no_data(monkeypatch):
    import db
    import opponent_play_veri

    class Baglanti:
        def close(self):
            pass

    def bozuk(conn, club_id, last, analiz=None):
        raise RuntimeError("beklenmeyen veri")

    monkeypatch.setattr(db, "get_connection", lambda: Baglanti())
    monkeypatch.setattr(opponent_play_veri, "oyun_verisi", bozuk)
    sonuc = calistir("opponent_play", {"club": 1})
    assert sonuc["ok"] is False and sonuc["reason"] == "no_data" and sonuc["detail"] == "play_failed"


def _ilk(sorgu):
    from db import get_connection

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(sorgu)
        satir = cur.fetchone()
    conn.close()
    if not satir:
        pytest.skip("Veri yok")
    return satir[0]


@pytest.mark.db
def test_opponent_play_araci():
    kid = _ilk("SELECT id FROM core.clubs WHERE fotmob_id IS NOT NULL AND competition_key = 'ENG1' ORDER BY id LIMIT 1;")
    sonuc = calistir("opponent_play", {"club": kid, "topic": "kanat"})
    assert sonuc["ok"] is True and sonuc["club"]["id"] == kid and sonuc["club"]["name"]
    assert set(sonuc["coverage"]) == {"stats", "touches"} and "playmakers" in sonuc


@pytest.mark.db
def test_player_match_profile_araci():
    pid = _ilk("SELECT player_id FROM core.player_match_profile WHERE competition_ref = 'ENG1' "
               "ORDER BY season DESC, minutes DESC LIMIT 1;")
    sonuc = calistir("player_match_profile", {"player": pid, "topic": "saha"})
    assert sonuc["ok"] is True and sonuc["player"]["id"] == pid
    assert 1 <= len(sonuc["recent"]) <= 5
    tarihler = [m["date"] for m in sonuc["recent"]]
    assert tarihler == sorted(tarihler, reverse=True)
    assert set(sonuc["recent"][0]) == {"date", "competition", "competition_name", "minutes", "rating", "goals",
                                       "assists", "xg"}
    assert sonuc["heat_window"] in ("season", "last5")
    assert sum(sonuc["heat_summary"]["lanes"].values()) == 100


def test_yedek_ozeti():
    from assistant.araclar import yedek_ozeti

    # (girdiği dakika, oynadığı dakika, gol, asist)
    satirlar = [(60, 30, 1, 0), (75, 15, 0, 1), (85, 5, 1, 0), (46, None, None, None)]
    o = yedek_ozeti(satirlar, son_dakika=20)
    assert o["matches"] == 4 and o["minutes"] == 50 and o["goals"] == 2 and o["assists"] == 1
    assert o["filtered"] == {"matches": 2, "minutes": 20, "goals": 1, "assists": 1}
    assert yedek_ozeti(satirlar)["filtered"] is None


def test_yedek_ozeti_tam_sayi_dondurur():
    from decimal import Decimal

    from assistant.araclar import yedek_ozeti

    o = yedek_ozeti([(80, Decimal("10.0"), 1.0, 1.0)], son_dakika=20)
    assert str(o["minutes"]) == "10" and str(o["goals"]) == "1" and str(o["filtered"]["assists"]) == "1"


@pytest.mark.db
def test_izleme_araclari_oturumdaki_kullaniciyi_kullanir(gecici_kullanici, ornek_oyuncu):
    from assistant.araclar import KULLANICI

    (pid, _), _ = ornek_oyuncu

    # Oturumsuz çağrı kimsenin listesine dokunmaz
    assert calistir("watchlist", {})["ok"] is False
    assert calistir("watchlist_add", {"player": pid})["ok"] is False

    belirtec = KULLANICI.set(gecici_kullanici)
    try:
        assert calistir("watchlist_add", {"player": pid, "note": "aday"})["ok"]
        assert [(o["id"], o["note"]) for o in calistir("watchlist", {})["players"]] == [(pid, "aday")]
        assert calistir("watchlist_remove", {"player": pid})["ok"]
        assert calistir("watchlist", {})["players"] == []
    finally:
        KULLANICI.reset(belirtec)
