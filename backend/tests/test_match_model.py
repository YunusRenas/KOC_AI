from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.match_model import (
    anahtar, dc_beklenti, dc_egit, olc, rps, skor_matrisi, sonuc_olasiligi, tahmin,
)


def test_anahtar():
    assert anahtar(123) == "tm:123"
    assert anahtar("fm:45") == "fm:45"


def test_skor_matrisi_toplami_ve_olasiliklar():
    m = skor_matrisi(1.6, 1.0, rho=-0.1)
    p = sonuc_olasiligi(m)

    assert m.sum() == pytest.approx(1.0)
    assert p.sum() == pytest.approx(1.0)
    assert p[0] > p[2]                         # daha çok gol beklenen taraf favori


def test_rps():
    assert rps(np.array([1.0, 0.0, 0.0]), "H") == pytest.approx(0.0)
    assert rps(np.array([0.0, 0.0, 1.0]), "H") == pytest.approx(1.0)
    assert rps(np.array([0.0, 1.0, 0.0]), "H") == pytest.approx(0.5)  # komşu sonuç yarı ceza


def test_olc_baz():
    o = olc([np.array([0.45, 0.27, 0.28])] * 2, ["H", "A"])
    assert o["matches"] == 2 and o["accuracy"] == pytest.approx(0.5)


def _yapay_lig(n_hafta=40, seed=0):
    """Güçlü 'tm:1', zayıf 'tm:4' olan 4 takımlı lig."""

    rng = np.random.default_rng(seed)
    guc = {"tm:1": 0.5, "tm:2": 0.1, "tm:3": -0.1, "tm:4": -0.5}
    satirlar = []
    bas = date(2025, 1, 1)
    for h in range(n_hafta):
        for ev, dep in (("tm:1", "tm:4"), ("tm:2", "tm:3"), ("tm:4", "tm:2"), ("tm:3", "tm:1")) if h % 2 else \
                (("tm:4", "tm:1"), ("tm:3", "tm:2"), ("tm:2", "tm:4"), ("tm:1", "tm:3")):
            satirlar.append({
                "date": bas + timedelta(days=7 * h), "ev": ev, "dep": dep,
                "gol_ev": rng.poisson(np.exp(0.25 + 0.2 + guc[ev] - guc[dep])),
                "gol_dep": rng.poisson(np.exp(0.25 + guc[dep] - guc[ev])),
            })
    return pd.DataFrame(satirlar)


def test_dixon_coles_gucleri_sirali_bulur():
    p = dc_egit(_yapay_lig(), date(2026, 1, 1), xi=0.002, ceza=0.0005)

    assert p["attack"]["tm:1"] > p["attack"]["tm:4"]
    assert p["defence"]["tm:1"] > p["defence"]["tm:4"]
    assert p["home"] > 0
    lam, mu = dc_beklenti(p, "tm:1", "tm:4")
    assert lam > mu
    assert dc_beklenti(p, "tm:1", "tm:99") is None


def test_az_maclik_lig_modellenmez():
    assert dc_egit(_yapay_lig(n_hafta=5), date(2026, 1, 1), xi=0.002, ceza=0.0005) is None


MODEL = {
    "settings": {"a": 0.5},
    "elo": {"home_goals": [0.3, 0.6], "away_goals": [0.05, -0.6], "home_advantage": 65.0},
    "leagues": {"TUR1": {"mu": 0.2, "home": 0.2, "rho": -0.05}},
}


def test_tahmin_ayni_lig_karisim():
    ev = {"elo": 1700, "league": "TUR1", "attack": 0.3, "defence": 0.2}
    dep = {"elo": 1500, "league": "TUR1", "attack": -0.2, "defence": -0.1}
    t = tahmin(ev, dep, MODEL)

    assert t["method"] == "blend"
    assert t["home_win"] + t["draw"] + t["away_win"] == pytest.approx(1.0, abs=1e-3)
    assert t["home_win"] > t["away_win"] and t["home_xg"] > t["away_xg"]
    assert len(t["scores"]) == 5 and t["scores"][0]["p"] >= t["scores"][-1]["p"]


def test_tahmin_farkli_lig_sadece_elo():
    ev = {"elo": 1500, "league": "SRB1", "attack": 0.1, "defence": 0.1}
    dep = {"elo": 1800, "league": "TUR1", "attack": 0.1, "defence": 0.1}
    t = tahmin(ev, dep, MODEL)

    assert t["method"] == "elo" and t["away_win"] > t["home_win"]
