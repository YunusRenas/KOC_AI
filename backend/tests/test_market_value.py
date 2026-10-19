from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ml.market_value import baz_tahmin, guven_seviyesi, metrikler


def oyuncu(**kw):
    taban = dict(club_elo=1600.0, league_elo=1550.0, minutes_365=2000, current_league="TUR1", main_league="TUR1")
    return SimpleNamespace(**{**taban, **kw})


@pytest.mark.parametrize("ozellik, beklenen", [
    ({}, "high"),
    ({"minutes_365": 700}, "medium"),
    ({"league_elo": np.nan}, "medium"),
    ({"main_league": "ARG1"}, "medium"),          # yeni transfer
    ({"club_elo": np.nan}, "low"),                # kulüp gücü bilinmiyor
    ({"minutes_365": 300}, "low"),
])
def test_guven_seviyesi(ozellik, beklenen):
    assert guven_seviyesi(oyuncu(**ozellik)) == beklenen


def test_metrikler_kat_hata():
    m = metrikler(np.log10([200.0, 50.0]), np.log10([100.0, 100.0]))

    assert m["ortalama_kat_hata"] == pytest.approx(2.0)
    assert m["yuzde50_icinde"] == 0.0


def test_baz_tahmin_uc_seviyeli_geri_dusus():
    egitim = pd.DataFrame({
        "position": ["Attack"] * 3 + ["Defender"],
        "age": [22, 22, 22, 30],
        "main_league": ["ENG1", "ENG1", "TUR1", "ENG1"],
        "y": [7.0, 7.2, 6.0, 6.5],
    })
    test = pd.DataFrame({
        "position": ["Attack", "Attack", "Goalkeeper"],
        "age": [23, 23, 25],
        "main_league": ["ENG1", "BUL1", "ENG1"],
    })

    t = baz_tahmin(egitim, test)

    assert t[0] == pytest.approx(7.1)                 # pozisyon × yaş × lig
    assert t[1] == pytest.approx(7.0)                 # lig yok → pozisyon × yaş
    assert t[2] == pytest.approx(egitim.y.median())   # hiçbiri yok → genel
