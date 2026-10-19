import numpy as np
import pandas as pd

from ml.similarity import alt_pozisyon_uyumu, komsular, profil_matrisi


def test_komsular_kendini_dislar_ve_benzerlige_gore_siralar():
    E = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9]], dtype=float)
    E /= np.linalg.norm(E, axis=1, keepdims=True)

    sira, skor = komsular(E, k=2)

    assert sira[0, 0] == 1 and sira[2, 0] == 3
    assert all(i not in sira[i] for i in range(4))
    assert (np.diff(skor, axis=1) <= 0).all()


def test_profil_matrisi_yetersiz_veriyi_atar_eksigi_50_ile_doldurur():
    istat = [f"s{i}" for i in range(8)]
    tam = {k: {"pct90": 80.0} for k in istat}
    eksik = {k: {"pct90": 80.0} for k in istat[:7]}          # 7 dilim < MIN_ISTATISTIK (8)
    df = pd.DataFrame({
        "player_id": [1, 2, 3],
        "stats": [tam, eksik, {**tam, "s0": {"pct": 10.0}}],    # pct90 yoksa pct kullanılır
        "minutes": [900, 900, 100],                             # 3. oyuncu az dakika
        "pitch_x": [0.8, 0.2, 0.5], "pitch_y": [0.3, 0.3, 0.5],
    })

    M = profil_matrisi(df, istat + ["s_yok"])

    assert list(M.index) == [1]
    assert M.loc[1, "s_yok"] == 50.0
    assert M.loc[1, "konum_x"] == 80.0


def test_alt_pozisyon_uyumu():
    alt = ["RW", "RW", "LW", "LW"]
    sira = np.array([[1, 2, 3], [0, 2, 3], [3, 0, 1], [2, 0, 1]])

    uyum, _ = alt_pozisyon_uyumu(alt, sira, np.random.default_rng(0), n=1)

    assert uyum == 1.0
