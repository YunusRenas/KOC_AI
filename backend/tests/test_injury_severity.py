from datetime import date

import pandas as pd

from ml.injury_severity import MIN_GRUP, dagilim_tablosu, gecmis_ozellikleri, tablodan


def test_gecmis_ozellikleri_sadece_onceki_sakatliklari_kullanir():
    df = pd.DataFrame({
        "player_id": [1, 1, 1, 2],
        "date_from": [date(2020, 1, 1), date(2021, 1, 1), date(2022, 1, 1), date(2021, 6, 1)],
        "days_out": [10, 100, 20, 5],
        "body_part": ["hamstring", "knee", "hamstring", "ankle"],
        "category": ["muscle", "surgery", "muscle", "ligament"],
        "date_of_birth": [date(2000, 1, 1)] * 3 + [date(1995, 1, 1)],
        "position": ["Attack"] * 4,
        "height_cm": [180] * 4,
    })

    g = gecmis_ozellikleri(df).set_index(["player_id", "date_from"])
    ucuncu = g.loc[(1, pd.Timestamp("2022-01-01"))]

    assert ucuncu.prior_injuries == 2
    assert ucuncu.prior_same_part == 1           # önceki hamstring
    assert ucuncu.prior_mean_days == 55           # (10 + 100) / 2, kendi 20 günü dahil değil
    assert ucuncu.prior_surgeries == 1
    assert ucuncu.prior_severe == 1
    assert ucuncu.days_since_prev == 365

    ilk = g.loc[(1, pd.Timestamp("2020-01-01"))]
    assert ilk.prior_injuries == 0 and pd.isna(ilk.prior_mean_days)
    assert g.loc[(2, pd.Timestamp("2021-06-01"))].prior_injuries == 0   # başka oyuncunun geçmişi karışmaz


def test_dagilim_tablosu_az_ornekli_grupta_ust_seviyeye_duser():
    satirlar = [{"body_part": "hamstring", "category": "muscle", "days_out": 20}] * MIN_GRUP
    satirlar += [{"body_part": "calf", "category": "muscle", "days_out": 60}] * 3       # az örnek
    satirlar += [{"body_part": "knee", "category": "ligament", "days_out": 120}] * 2   # az örnek
    tablo = dagilim_tablosu(pd.DataFrame(satirlar))

    assert tablodan(tablo, "hamstring", "muscle")["median"] == 20
    assert tablodan(tablo, "calf", "muscle") == tablo["tur:muscle"]       # türe düşer
    assert tablodan(tablo, "knee", "ligament") == tablo["genel"]          # tür de az → genele
    assert 0 <= tablo["genel"]["p_severe"] <= 1
