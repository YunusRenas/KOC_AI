import numpy as np
import pandas as pd
import pytest

from ml.similarity import KONUM_AGIRLIGI, gomme
from ml.similarity_mac12 import BOLGE_SUTUNLARI, MAC12_PROFIL, mac12_matrisi, tm_bolgeleri

ISTAT = MAC12_PROFIL["ATT"][:9]


def _stats(n, deger=70.0):
    return {k: {"p90": 1.0, "pct": 1.0, "percentile": deger} for k in ISTAT[:n]}


def _satir(pid, dk, n, zones=None, x=0.5, y=0.1):
    return {"player_id": pid, "minutes": dk, "stats": _stats(n), "zones": zones, "pitch_x": x, "pitch_y": y}


def test_tm_bolgeleri_ornekler():
    assert tm_bolgeleri(0.17, 0.74) == pytest.approx([80, 20, 0, 80, 20, 0])
    assert tm_bolgeleri(0.50, 0.10) == pytest.approx([100 / 6, 400 / 6, 100 / 6, 0, 20, 80])
    assert tm_bolgeleri(0.83, 0.26) == pytest.approx([0, 20, 80, 0, 20, 80])
    assert tm_bolgeleri(None, None) == tm_bolgeleri(0.5, 0.5)


def test_mac12_matrisi_kapsam():
    df = pd.DataFrame([_satir(1, 900, 8), _satir(2, 900, 7), _satir(3, 300, 8)])
    M = mac12_matrisi(df, ISTAT)
    assert list(M.index) == [1]
    assert list(M.columns) == ISTAT + BOLGE_SUTUNLARI
    assert M.loc[1, ISTAT[:8]].tolist() == [70.0] * 8
    df = pd.DataFrame([_satir(1, 900, 9), _satir(2, 900, 8)])
    M = mac12_matrisi(df, ISTAT)
    assert M.loc[1, ISTAT[8]] == 70.0 and M.loc[2, ISTAT[:8]].notna().all()
    df = pd.DataFrame([_satir(1, 900, 8)])
    assert mac12_matrisi(df, ISTAT + ["yok"]).loc[1, "yok"] == 50.0


def test_mac12_matrisi_bolge_kaynagi():
    zones = {"lanes": {"left": 60, "center": 30, "right": 10}, "thirds": {"own": 20, "middle": 30, "final": 50}}
    df = pd.DataFrame([_satir(1, 900, 8, zones=zones), _satir(2, 900, 8, zones=None, x=0.17, y=0.74)])
    M = mac12_matrisi(df, ISTAT)
    assert M.loc[1, BOLGE_SUTUNLARI].tolist() == [60, 30, 10, 20, 30, 50]
    assert M.loc[2, BOLGE_SUTUNLARI].tolist() == pytest.approx(tm_bolgeleri(0.17, 0.74))


def test_gomme_varsayilan_agirlik_degismedi():
    rng = np.random.default_rng(1)
    M = pd.DataFrame(rng.normal(size=(40, 6)), columns=list("abcdef"))
    M["konum_x"] = rng.uniform(0, 100, 40)
    M["konum_y"] = rng.uniform(0, 100, 40)
    E1, b1 = gomme(M)
    E2, b2 = gomme(M, {"konum_x": KONUM_AGIRLIGI, "konum_y": KONUM_AGIRLIGI})
    assert b1 == b2 and np.allclose(E1, E2)


@pytest.mark.parametrize("zones", [
    {"lanes": {"center": 30, "right": 10}, "thirds": {"own": 20, "middle": 30, "final": 50}},
    {"lanes": {"left": None, "center": 30, "right": 10}, "thirds": {"own": 20, "middle": 30, "final": 50}},
    {"lanes": {"left": 60, "center": 30, "right": 10}, "thirds": {"own": 20, "middle": 30}},
])
def test_mac12_matrisi_eksik_bolge_konuma_doner(zones):
    df = pd.DataFrame([_satir(1, 900, 8, zones=zones, x=0.17, y=0.74)])
    M = mac12_matrisi(df, ISTAT)
    assert M.loc[1, BOLGE_SUTUNLARI].tolist() == pytest.approx(tm_bolgeleri(0.17, 0.74))
    assert not M.isna().any().any()


# --- final fix: ısı haritası yoksa alt mevki / saha hücresi ortalaması ---

def _bolgeli(pid, alt, sol, x=0.5, y=0.1):
    """sol: sol şerit payı; kalan şerit/üçte bir payları sabit, toplamlar 100."""
    zones = {"lanes": {"left": sol, "center": 100 - sol - 10, "right": 10},
             "thirds": {"own": 10, "middle": 40, "final": 50}}
    return {**_satir(pid, 900, 8, zones=zones, x=x, y=y), "sub_position": alt}


def _isisiz(pid, alt, x=0.5, y=0.1):
    return {**_satir(pid, 900, 8, zones=None, x=x, y=y), "sub_position": alt}


def test_isisiz_oyuncu_alt_mevki_esleri_ortalamasini_alir():
    # 5 "Centre-Forward" eşi: sol şerit payı 20..40 → ortalama 30
    satirlar = [_bolgeli(i, "Centre-Forward", 20 + 5 * i) for i in range(5)]
    satirlar.append(_isisiz(99, "Centre-Forward", x=0.17, y=0.74))
    M = mac12_matrisi(pd.DataFrame(satirlar), ISTAT)

    assert M.loc[99, BOLGE_SUTUNLARI].tolist() == pytest.approx([30, 60, 10, 10, 40, 50])
    assert M.loc[99, BOLGE_SUTUNLARI[:3]].sum() == pytest.approx(100)
    assert M.loc[99, BOLGE_SUTUNLARI[3:]].sum() == pytest.approx(100)


def test_isisiz_oyuncu_az_alt_mevki_esi_varsa_saha_hucresi_ortalamasi():
    # alt mevkide yalnız 4 eş var → saha hücresi (x=0.5, y=0.1) ortalaması: 4 CF + 2 "Second Striker" = 6 oyuncu
    satirlar = [_bolgeli(i, "Centre-Forward", 20) for i in range(4)]
    satirlar += [_bolgeli(10 + i, "Second Striker", 40) for i in range(2)]
    satirlar.append(_isisiz(99, "Centre-Forward"))
    M = mac12_matrisi(pd.DataFrame(satirlar), ISTAT)

    ortalama_sol = (4 * 20 + 2 * 40) / 6
    assert M.loc[99, "bolge_left"] == pytest.approx(ortalama_sol)
    assert M.loc[99, BOLGE_SUTUNLARI[:3]].sum() == pytest.approx(100)


def test_isisiz_oyuncu_hucrede_da_yeterli_es_yoksa_tm_bolgeleri():
    # hücre eşleri (y=0.1) yok: ısılı oyuncular başka hücrede (y=0.9) ve yalnız 4 kişi
    satirlar = [_bolgeli(i, "Centre-Forward", 20, y=0.9) for i in range(4)]
    satirlar.append(_isisiz(99, "Centre-Forward", x=0.17, y=0.74))
    M = mac12_matrisi(pd.DataFrame(satirlar), ISTAT)

    assert M.loc[99, BOLGE_SUTUNLARI].tolist() == pytest.approx(tm_bolgeleri(0.17, 0.74))
    assert not M.isna().any().any()


def test_isisiz_oyuncu_sub_position_yok_saha_hucresine_bakar():
    satirlar = [_bolgeli(i, "Centre-Forward", 20) for i in range(5)]
    satirlar.append(_isisiz(99, None))
    M = mac12_matrisi(pd.DataFrame(satirlar), ISTAT)

    assert M.loc[99, "bolge_left"] == pytest.approx(20)


def test_isi_bayragi_matriste():
    satirlar = [_bolgeli(1, "CF", 20), _isisiz(2, "CF")]
    M = mac12_matrisi(pd.DataFrame(satirlar), ISTAT)

    assert M.attrs["isi"].tolist() == [True, False]
