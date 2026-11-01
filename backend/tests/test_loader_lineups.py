import pandas as pd

from ingest.loader import kadro_maclardan


def _lineups(*satirlar):
    return pd.DataFrame(satirlar, columns=["match_id", "team_fotmob_id", "player_fotmob_id", "name"])


INFO = pd.DataFrame({"match_id": [1, 2, 3], "date": ["2025-08-08", "2026-02-01", "2025-09-01"]})


def test_oyuncunun_en_son_takimi_alinir():
    # 7 numaralı oyuncu 3. maçta (Eylül) ve 2. maçta (Şubat) farklı takımda → Şubat'taki takım
    lineups = _lineups((1, 100, 7, "Ali Veli"), (3, 100, 7, "Ali Veli"), (2, 200, 7, "Ali Veli"),
                       (1, 100, 8, "Can Er"))

    sonuc = kadro_maclardan(lineups, INFO)

    assert sorted(sonuc, key=lambda o: o["id"]) == [
        {"id": 7, "name": "Ali Veli", "club": 200, "date_of_birth": None},
        {"id": 8, "name": "Can Er", "club": 100, "date_of_birth": None},
    ]


def test_kadro_sayfasi_olan_takimlar_haric():
    lineups = _lineups((1, 100, 7, "Ali Veli"), (1, 300, 9, "Kadrolu Oyuncu"))

    sonuc = kadro_maclardan(lineups, INFO, haric_takimlar={300})

    assert [o["id"] for o in sonuc] == [7]


def test_bos_veri():
    assert kadro_maclardan(None, INFO) == []
    assert kadro_maclardan(_lineups(), INFO) == []
