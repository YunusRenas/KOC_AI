"""Ortak oyun yapısı veri katmanı (8.7c): rota, taktik motoru ve asistan aynı fonksiyonu kullanır."""

import pandas as pd

import opponent_play_veri


def test_analiz_verilince_yeniden_hesaplanmaz(monkeypatch):
    sayac = {"n": 0}

    def sahte(conn, club_id, last):
        sayac["n"] += 1
        raise AssertionError("analiz verildiği hâlde yeniden hesaplandı")

    monkeypatch.setattr(opponent_play_veri, "takim_analizi", sahte)
    analiz = {"frames": (pd.DataFrame(), None, None, None), "analysis": None, "club": {},
              "excluded_refs": [], "unavailable": []}

    sonuc = opponent_play_veri.oyun_verisi(None, 1, 10, analiz=analiz)

    assert sayac["n"] == 0
    assert sonuc["coverage"] == {"stats": False, "touches": False}


def test_rota_ortak_modulu_kullanir():
    import opponent_routes

    assert opponent_routes.oyun_verisi is opponent_play_veri.oyun_verisi
