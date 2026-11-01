"""taktik.veri.yukle oyun yapısını da yükler (8.7c); veritabanı sahte."""

import pandas as pd

from taktik import veri


class _Baglanti:
    def cursor(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass


def _kur(monkeypatch, oyun):
    bos = pd.DataFrame(columns=["player_id"])
    analiz = {"frames": (pd.DataFrame(), bos, pd.DataFrame(), pd.DataFrame()), "analysis": None,
              "club": {"id": 1, "competition_key": "TUR1"}, "unavailable": [], "excluded_refs": []}
    cagri = {}
    monkeypatch.setattr(veri, "get_connection", lambda: _Baglanti())
    monkeypatch.setattr(veri, "takim_analizi", lambda conn, club_id, son: analiz)
    monkeypatch.setattr(veri, "istatistikler", lambda cur, ids: {})
    monkeypatch.setattr(veri, "lig_baski_degerleri", lambda cur, lig, kid, onbellek=None: ([], None))

    def sahte_oyun(conn, club_id, last, analiz=None):
        cagri["analiz"] = analiz
        if isinstance(oyun, Exception):
            raise oyun
        return oyun

    monkeypatch.setattr(veri, "oyun_verisi", sahte_oyun)
    return analiz, cagri


def test_yukle_oyun_alanini_doldurur(monkeypatch):
    analiz, cagri = _kur(monkeypatch, {"coverage": {"stats": True, "touches": True}})
    t = veri.yukle(1, 10)
    assert t.oyun == {"coverage": {"stats": True, "touches": True}}
    assert cagri["analiz"] is analiz                 # takım analizi yeniden hesaplanmaz


def test_yukle_oyun_hatasi_motoru_durdurmaz(monkeypatch):
    _kur(monkeypatch, RuntimeError("beklenmeyen veri"))
    t = veri.yukle(1, 10)
    assert t.oyun is None
