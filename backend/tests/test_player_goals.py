from datetime import date

import pandas as pd

from player_goals import gol_dokumu


def olay(i, mac, takim, dk, oyuncu=None, tur="goal", penalti=False, uzatma=0):
    return {"source": "fotmob", "match_id": mac, "id": i, "team_ref": takim, "type": tur, "minute": dk,
            "added": uzatma, "player_id": oyuncu, "penalty": penalti}


def mac(mid, gf, ga):
    return {"source": "fotmob", "match_id": mid, "team_ref": "fm:1", "date": date(2026, 10, mid),
            "opponent_name": f"Rakip {mid}", "goals_for": gf, "goals_against": ga}


def test_skor_akisi():
    olaylar = pd.DataFrame([
        # Maç 1: 0-1 geride → 7 eşitler (penaltı) → 1-1 → 7 öne geçirir 2-1 → takım 3-1 kazanır
        olay(1, 1, "fm:9", 10),
        olay(2, 1, "fm:1", 30, oyuncu=7, penalti=True),
        olay(3, 1, "fm:1", 45, oyuncu=7, uzatma=2),
        olay(4, 1, "fm:1", 80, oyuncu=8),
        # Maç 2: kendi kalesine gol takımı 1-0 öne geçirir, 7 farkı 2'ye çıkarır, maç 2-1 biter
        olay(5, 2, "fm:1", 5, oyuncu=33, tur="own_goal"),
        olay(6, 2, "fm:1", 50, oyuncu=7),
        olay(7, 2, "fm:9", 90, uzatma=4),
    ])
    maclar = pd.DataFrame([mac(1, 3, 1), mac(2, 2, 1)])

    s = gol_dokumu(olaylar, maclar, player_id=7)["summary"]

    assert s["goals"] == 3 and s["penalty"] == 1 and s["non_penalty"] == 2
    assert s["first_team_goal"] == 1 and s["second_team_goal"] == 2
    assert s["equalizers"] == 1 and s["go_ahead"] == 1 and s["score_changing"] == 2
    # Maç 1: rakip 1 gol → galibiyet golü takımın 2. golü (7'nin 45+2'si); maç 2: 2. gol (7'nin 50'si)
    assert s["winners"] == 2


def test_dakikasi_bilinmeyen_mac_sayilir_ama_baglami_sayilmaz():
    olaylar = pd.DataFrame([olay(1, 3, "fm:1", None, oyuncu=7), olay(2, 3, "fm:9", 20)])
    s = gol_dokumu(olaylar, pd.DataFrame([mac(3, 1, 1)]), player_id=7)["summary"]

    assert s["goals"] == 1 and s["unordered"] == 1 and s["equalizers"] == 0


def test_bos():
    assert gol_dokumu(pd.DataFrame(), pd.DataFrame(), 7)["summary"]["goals"] == 0
