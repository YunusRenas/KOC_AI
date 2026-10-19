import numpy as np
import pandas as pd

from ml.roles import rol_tanimi


def test_iki_kanattan_olusan_kume_kanat_sayilir_ve_one_cikan_istatistik_bulunur():
    M = pd.DataFrame({
        "dribbles": [90, 85, 20, 25],
        "aerials": [20, 25, 90, 80],
        "konum_x": [15, 85, 50, 52],      # ilk ikisi sol ve sağ kanat
        "konum_y": [25, 28, 20, 22],
    })
    etiket = np.array([0, 0, 1, 1])

    kanat = rol_tanimi(M, etiket, 0)
    merkez = rol_tanimi(M, etiket, 1)

    assert kanat["side"] == "wide" and merkez["side"] == "central"
    assert kanat["traits"][0] == "dribbles" and merkez["traits"][0] == "aerials"
    assert kanat["depth"] == "advanced" and kanat["size"] == 2
