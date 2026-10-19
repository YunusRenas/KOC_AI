from datetime import date

import pandas as pd

from ml.injury_risk import UFUK, etiketle


def test_etiketleme_ilk_olay_ve_sansur():
    anlik = pd.DataFrame({
        "player_id": [1, 2, 3, 4],
        "as_of": [date(2022, 7, 1)] * 3 + [date(2026, 7, 1)],
    })
    olay = pd.DataFrame({
        "player_id": [1, 1, 1, 2, 4],
        "date_from": [date(2022, 3, 1),   # önce: sayılmaz
                      date(2022, 9, 1),   # ilk olay: 62 gün sonra
                      date(2023, 1, 1),   # sonraki: önemsiz
                      date(2023, 8, 1),   # ufuk dışı (396 gün)
                      date(2026, 8, 1)],
    })

    e = etiketle(anlik, olay, bugun=date(2026, 10, 1)).set_index("player_id")

    assert (e.loc[1, "event"], e.loc[1, "duration"]) == (1, 62)
    assert (e.loc[2, "event"], e.loc[2, "duration"]) == (0, UFUK)     # ufuk dışındaki olay sayılmaz
    assert (e.loc[3, "event"], e.loc[3, "duration"]) == (0, UFUK)
    assert bool(e.loc[3, "full_followup"]) is True
    assert (e.loc[4, "event"], e.loc[4, "duration"]) == (1, 31)


def test_takibi_bitmemis_olaysiz_goruntu_sansurlu():
    anlik = pd.DataFrame({"player_id": [1], "as_of": [date(2026, 7, 1)]})
    e = etiketle(anlik, pd.DataFrame({"player_id": [], "date_from": []}), bugun=date(2026, 10, 1)).iloc[0]

    assert e.event == 0 and e.duration == 92 and bool(e.full_followup) is False
