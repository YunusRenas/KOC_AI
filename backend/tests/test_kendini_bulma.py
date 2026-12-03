from datetime import date

import numpy as np
import pandas as pd
import pytest

from ml.kendini_bulma import kendini_bulma, referans_yuzdelikleri, yarim_matrisi, yarimlara_bol
from ml.similarity_mac12 import BOLGE_SUTUNLARI


def test_yarimlara_bol_sirali_donusumlu():
    maclar = pd.DataFrame({
        "player_id": [1, 1, 2, 1, 1, 2, 1],
        "match_id": [13, 11, 21, 15, 12, 22, 14],
        "date": [date(2026, 1, d) for d in (3, 1, 1, 5, 2, 2, 4)],
    })
    y = yarimlara_bol(maclar)

    sirali = maclar.assign(y=y).sort_values(["player_id", "date"])
    assert list(sirali[sirali.player_id == 1].y) == ["A", "B", "A", "B", "A"]
    assert list(sirali[sirali.player_id == 2].y) == ["A", "B"]
    assert list(y.index) == list(maclar.index)


def _st(**p90):
    return {ad: {"p90": v, "pct": None, "percentile": None} for ad, v in p90.items()}


def test_referans_yuzdelik_tam_akranlara_gore():
    tam = pd.DataFrame({
        "player_id": [1, 2, 3, 4, 5, 6, 7],
        "competition_ref": ["L"] * 6 + ["K"],
        "position_group": ["ATT"] * 7,
        "minutes": [900] * 7,
        "stats": [_st(xg=v, dispossessed=v) for v in (1, 2, 3, 4, 5, 6)] + [_st(xg=1.0, dispossessed=1.0)],
    })
    yarimlar = {1: {"A": {"minutes": 500, "stats": _st(xg=2.0, dispossessed=2.0)}},
                7: {"A": {"minutes": 500, "stats": _st(xg=2.0, dispossessed=2.0)}}}

    referans_yuzdelikleri(yarimlar, tam, ["xg", "dispossessed"])

    assert yarimlar[1]["A"]["stats"]["xg"]["percentile"] == 25
    assert yarimlar[1]["A"]["stats"]["dispossessed"]["percentile"] == 75
    assert yarimlar[7]["A"]["stats"]["xg"]["percentile"] is None      # K liginde 1 akran


def test_referans_yuzdelik_az_dakikali_akran_sayilmaz():
    tam = pd.DataFrame({
        "player_id": [1, 2, 3, 4, 5, 6],
        "competition_ref": ["L"] * 6,
        "position_group": ["ATT"] * 6,
        "minutes": [900, 900, 900, 900, 900, 300],
        "stats": [_st(xg=v) for v in (1, 2, 3, 4, 5, 6)],
    })
    yarimlar = {1: {"A": {"minutes": 500, "stats": _st(xg=2.0)}}}

    referans_yuzdelikleri(yarimlar, tam, ["xg"])

    assert yarimlar[1]["A"]["stats"]["xg"]["percentile"] == pytest.approx(30)   # 5 akran: (1+0.5)/5


def _yarim(dk, **yuzdelik):
    return {"minutes": dk, "stats": {ad: {"p90": 1.0, "percentile": v} for ad, v in yuzdelik.items()}}


def test_yarim_matrisi_sutunlar_ve_dolgu():
    tam_M = pd.DataFrame(
        [[60.0, 40.0] + [10, 20, 70, 5, 15, 80], [30.0, 50.0] + [70, 20, 10, 50, 30, 20],
         [50.0, 50.0] + [33, 34, 33, 33, 34, 33]],
        columns=["xg", "tackles"] + BOLGE_SUTUNLARI, index=[1, 2, 3])
    yarimlar = {
        1: {"A": _yarim(500, xg=90), "B": _yarim(500, xg=80, tackles=20)},
        2: {"A": _yarim(500, xg=10, tackles=60), "B": _yarim(460, tackles=70)},
        3: {"A": _yarim(400, xg=50), "B": _yarim(600, xg=50)},
    }
    bolgeler = {(1, "A"): [1, 2, 97, 3, 4, 93]}

    A = yarim_matrisi(yarimlar, bolgeler, tam_M, "A")

    assert list(A.columns) == list(tam_M.columns)
    assert list(A.index) == [1, 2]                       # 3: A yarısı 400 dk
    assert A.loc[1, "tackles"] == 50.0                    # eksik yüzdelik → 50
    assert list(A.loc[1, BOLGE_SUTUNLARI]) == [1, 2, 97, 3, 4, 93]
    assert list(A.loc[2, BOLGE_SUTUNLARI]) == list(tam_M.loc[2, BOLGE_SUTUNLARI])   # bölgesiz → tam profil
    assert list(A.attrs["isi"]) == [True, False]


def test_kendini_bulma_mukemmel_ve_maske():
    rng = np.random.default_rng(0)
    E = rng.normal(size=(20, 4))
    E /= np.linalg.norm(E, axis=1, keepdims=True)
    sorgu = np.zeros(20, dtype=bool)
    sorgu[:5] = True

    s = kendini_bulma(E, E, sorgu)

    assert s["n"] == 5 and s["havuz"] == 20
    assert s["ilk1"] == 1.0 and s["ilk5"] == 1.0 and s["ortanca_sira"] == 1
    assert s["rastgele_ilk1"] == pytest.approx(1 / 20) and s["rastgele_ilk5"] == pytest.approx(5 / 20)


def test_kendini_bulma_sira_hesabi():
    EA = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]])
    EB = np.array([[0.0, 1.0], [1.0, 0.0], [0.6, 0.8]])   # 0 ve 1 yer değiştirmiş
    s = kendini_bulma(EA, EB, np.ones(3, dtype=bool))

    assert s["ilk1"] == pytest.approx(1 / 3)
    assert s["ortanca_sira"] == 3                          # sıralar: 3, 3, 1


def test_yarim_istatistikleri_p90():
    from features.match_profile import tum_sutunlar
    from ml.kendini_bulma import yarim_istatistikleri

    satirlar = []
    for mac, (yarim, dk, xg) in enumerate([("A", 90, 1.0), ("B", 90, 0.0), ("A", 90, 0.5)]):
        s = {c: np.nan for c in tum_sutunlar()}
        s.update({"player_id": 7, "match_id": mac, "minutes": dk, "yarim": yarim, "xg": xg})
        satirlar.append(s)

    y = yarim_istatistikleri(pd.DataFrame(satirlar))

    assert y[7]["A"]["minutes"] == 180 and y[7]["B"]["minutes"] == 90
    assert y[7]["A"]["stats"]["xg"]["p90"] == pytest.approx(0.75)
    assert y[7]["B"]["stats"]["xg"]["p90"] == 0.0


def test_yarim_bolgeleri_yarim_basina_toplar():
    from ml.kendini_bulma import yarim_bolgeleri

    t = pd.DataFrame({"player_id": [1, 1, 1], "yarim": ["A", "A", "B"],
                      "xs": [[80.0, 90.0], [85.0], []], "ys": [[10.0, 12.0], [5.0], []]})
    b = yarim_bolgeleri(t)

    assert (1, "B") not in b
    assert len(b[(1, "A")]) == 6 and b[(1, "A")][5] > 50      # hücum üçte biri ağırlıklı


def test_izgaralar_parca_parca_toplanir():
    """Lig lig okumada dokunuşlar ızgaraya çevrilip bırakılır; sonuç hepsini birden işlemekle aynı."""

    from ml.kendini_bulma import bolgelere_cevir, izgaralari_topla, yarim_bolgeleri

    t1 = pd.DataFrame({"player_id": [1, 2], "yarim": ["A", "B"],
                       "xs": [[80.0, 90.0], [20.0]], "ys": [[10.0, 12.0], [50.0]]})
    t2 = pd.DataFrame({"player_id": [1, 2], "yarim": ["A", "B"],
                       "xs": [[30.0], [25.0, 60.0]], "ys": [[90.0], [40.0, 45.0]]})

    toplam = {}
    izgaralari_topla(t1, toplam)
    izgaralari_topla(t2, toplam)

    assert bolgelere_cevir(toplam) == yarim_bolgeleri(pd.concat([t1, t2], ignore_index=True))
