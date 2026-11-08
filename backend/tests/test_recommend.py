import numpy as np
import pandas as pd
import pytest

from recommend import bilesenler, lig_carpani, nedenler, puanla


def aday(**kw):
    taban = dict(player_id=1, position="Attack", age=22, league_elo=1700.0, stats=None, ga_p90=0.5,
                 ratio=1.0, confidence="high", potential_pct=50.0, p_injury_365=0.5, data_level="A",
                 market_value_eur=1_000_000)
    return {**taban, **kw}


def test_lig_carpani_100_elo_zayif_lig_yuzde_22_asagi():
    c = lig_carpani(pd.Series([1800.0, 1700.0, np.nan]), 1800.0)

    assert c[0] == pytest.approx(1.0)
    assert c[1] == pytest.approx(0.777)
    assert c[2] == pytest.approx(0.85)          # Elo bilinmiyor → nötr


def test_dusuk_guvenli_deger_notr_kalir():
    df = bilesenler(pd.DataFrame([aday(ratio=4.0), aday(player_id=2, ratio=4.0, confidence="low")]))

    assert df.c_value.iloc[0] == pytest.approx(1.0)
    assert df.c_value.iloc[1] == pytest.approx(0.5)


def test_potansiyel_sadece_gencler_icin_sayilir():
    df = puanla(bilesenler(pd.DataFrame([aday(age=21, potential_pct=100.0), aday(player_id=2, age=29, potential_pct=100.0)])))

    assert pd.notna(df.c_potential.iloc[0]) and pd.isna(df.c_potential.iloc[1])
    assert df.score.iloc[0] > df.score.iloc[1]


def test_fotmob_dilimi_varsa_uretimden_once_gelir():
    stats = {k: {"pct90": 90.0} for k in ["goals", "expected_goals", "shots"]}
    df = bilesenler(pd.DataFrame([aday(stats=stats, league_elo=1800.0)]), referans_elo=1800.0)

    assert df.perf_kaynak.iloc[0] == "fotmob"
    assert df.c_performance.iloc[0] == pytest.approx(0.9)


def test_benzerlik_modu_puana_katilir():
    df = bilesenler(pd.DataFrame([aday(), aday(player_id=2)]))
    p = puanla(df, benzerlik={1: 0.95, 2: 0.10})

    assert p.score.iloc[0] > p.score.iloc[1]


def test_nedenler():
    r = bilesenler(pd.DataFrame([aday(ratio=2.0, p_injury_365=0.8, data_level="C", age=20, potential_pct=90.0)]))
    r = puanla(r).iloc[0].to_dict()
    anahtar = [n["key"] for n in nedenler(r)]

    assert "undervalued" in anahtar and "injury_risk_high" in anahtar
    assert "high_potential" in anahtar and "limited_data" in anahtar


def test_asiri_oran_kesin_sayiyla_gosterilmez():
    def neden(ratio):
        r = puanla(bilesenler(pd.DataFrame([aday(ratio=ratio)]))).iloc[0].to_dict()
        return next(n for n in nedenler(r) if "valued" in n["key"])

    assert neden(6.6) == {"key": "undervalued_strong", "ratio": 3.0}
    assert neden(0.2) == {"key": "overvalued_strong", "ratio": 3.0}
    assert neden(2.0)["key"] == "undervalued"


@pytest.mark.db
def test_oneri_ucu(client):
    cevap = client.post("/api/v2/recommend", json={"position": "Attack", "age_max": 30, "limit": 5})

    assert cevap.status_code == 200
    veri = cevap.json()
    assert len(veri["players"]) <= 5
    puanlar = [p["score"] for p in veri["players"]]
    assert puanlar == sorted(puanlar, reverse=True)


@pytest.mark.db
def test_benzerlik_profili_olmayan_oyuncu_404(client):
    assert client.post("/api/v2/recommend", json={"similar_to": 987654321}).status_code == 404


@pytest.mark.db
def test_benzer_oyuncular_ucu(client):
    assert client.get("/api/v2/players/987654321/similar").status_code == 404


@pytest.mark.db
def test_sozlesme_ve_boy_filtresi(client):
    istek = {"position": "Defender", "contract_until_max": "2027-06-30", "min_height_cm": 188,
             "min_minutes": 0, "limit": 20}
    veri = client.post("/api/v2/recommend", json=istek).json()

    assert veri["players"], "bu filtrelerle hiç oyuncu dönmedi"
    assert all(p["contract_until"] <= "2027-06-30" for p in veri["players"])

    from db import get_connection

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT min(height_cm) FROM core.players WHERE id = ANY(%s);",
                    ([p["player_id"] for p in veri["players"]],))
        assert cur.fetchone()[0] >= 188
    conn.close()


def test_dakika_tamamla_mac_verisine_duser():
    from recommend_routes import dakika_tamamla

    havuz = pd.DataFrame({"minutes_365": [3000.0, None, None, None, 0.0],
                          "fm_minutes": [100.0, 540.0, None, None, None],
                          "m12_minutes": [2000.0, 2500.0, 1300.0, None, 1500.0]})
    # Üç kaynağın büyüğü: özellik deposu TFF 1. Lig oyuncularına boş değil 0 yazıyor (son satır)
    assert dakika_tamamla(havuz).tolist() == [3000.0, 2500.0, 1300.0, 0.0, 1500.0]


# ---------------- Bundesliga koşu toplamı (2026-11-09) ----------------

def test_fiziksel_birlestir():
    from recommend_routes import fiziksel_birlestir
    bl = {"physical_metrics_topspeed": {"value": 33.1}, "physical_metrics_distance_covered": {"value": 9.0e4, "per90": 1.0e4}}
    sonuc = fiziksel_birlestir({"goals": {"value": 3}}, bl)
    assert sonuc["goals"] == {"value": 3} and sonuc["physical_metrics_topspeed"] == {"value": 33.1}
    fm = {"physical_metrics_distance_covered": {"value": 5.0e4, "per90": 1.1e4}}
    assert fiziksel_birlestir(fm, bl)["physical_metrics_distance_covered"]["per90"] == 1.1e4      # FotMob ezilmez
    assert fiziksel_birlestir(None, bl)["physical_metrics_topspeed"] == {"value": 33.1}
    assert fiziksel_birlestir({"goals": {"value": 1}}, None) == {"goals": {"value": 1}}


@pytest.mark.db
def test_bundesliga_koşuya_gore_liste(client):
    from db import get_connection
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM core.player_season_stats WHERE source = 'bundesliga' AND league_ref = 'GER1';")
            if cur.fetchone()[0] == 0:
                pytest.skip("Bundesliga koşu verisi henüz yüklenmedi")
    finally:
        conn.close()
    r = client.post("/api/v2/recommend", json={"competitions": ["GER1"], "sort_stat": "physical_metrics_topspeed", "limit": 10}).json()
    degerler = [o["stat_value"] for o in r["players"]]
    assert degerler and degerler == sorted(degerler, reverse=True)
