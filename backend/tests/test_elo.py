import pytest

from features.elo import (
    BASLANGIC,
    EloSistemi,
    beklenen,
    gol_farki_carpani,
)


def test_esit_takimlarda_ev_sahibi_avantajli():
    assert beklenen(1500, 1500) > 0.5
    assert beklenen(1500, 1500, ic_saha=0) == pytest.approx(0.5)


def test_400_puan_fark_yaklasik_yuzde_91():
    assert beklenen(1900, 1500, ic_saha=0) == pytest.approx(0.909, abs=0.001)


@pytest.mark.parametrize("fark, carpan", [(0, 1), (1, 1), (-1, 1), (2, 1.5), (3, 1.75), (-5, 2.0)])
def test_gol_farki_carpani(fark, carpan):
    assert gol_farki_carpani(fark) == carpan


def test_puan_toplami_korunur_ve_kazanan_artar():
    e = EloSistemi()
    e.oyna("A", "B", 2, 0)

    assert e.puan["A"] > BASLANGIC > e.puan["B"]
    assert e.puan["A"] + e.puan["B"] == pytest.approx(2 * BASLANGIC)


def test_surpriz_sonuc_beklenenden_cok_puan_tasir():
    e = EloSistemi()
    e.puan.update({"Guclu": 1800.0, "Zayif": 1400.0})
    e.mac_sayisi.update({"Guclu": 100, "Zayif": 100})

    e.oyna("Zayif", "Guclu", 1, 0)
    surpriz = e.puan["Zayif"] - 1400.0

    e2 = EloSistemi()
    e2.puan.update({"Guclu": 1800.0, "Zayif": 1400.0})
    e2.mac_sayisi.update({"Guclu": 100, "Zayif": 100})
    e2.oyna("Guclu", "Zayif", 1, 0)
    beklenen_kazanc = e2.puan["Guclu"] - 1800.0

    assert surpriz > 3 * beklenen_kazanc


def test_yeni_kulup_ligin_alt_ceyreginden_baslar():
    e = EloSistemi()
    for i, puan in enumerate([1400.0, 1500.0, 1600.0, 1700.0]):
        e.puan[f"K{i}"] = puan
        e.lig[f"K{i}"] = "BUL1"

    e.oyna("Yeni", "K3", 0, 0, tur="league", lig_ref="BUL1")

    # Başlangıç alt çeyrek (1500), beraberlikte güçlü rakibe karşı biraz kazanır
    assert 1500.0 < e.puan["Yeni"] < 1520.0


def test_kupa_maci_kulubun_ligini_degistirmez():
    e = EloSistemi()
    e.oyna("A", "B", 1, 0, tur="league", lig_ref="ENG1")
    e.oyna("A", "C", 1, 0, tur="continental", lig_ref="tm:CL")

    assert e.lig["A"] == "ENG1"
    assert "C" not in e.lig


def test_sezon_gecisinde_lig_ortalamasina_donus():
    e = EloSistemi()
    e.puan.update({"A": 1700.0, "B": 1300.0})
    e.lig.update({"A": "L", "B": "L"})
    e.sezon.update({"A": 2024, "B": 2024})
    e.mac_sayisi.update({"A": 100, "B": 100})

    r_ev, r_dep, _ = e.oyna("A", "B", 1, 1, lig_ref="L", sezon=2025)

    # Ortalama 1500; %20 dönüş → A 1660'a, B 1340'a çekilir (maç öncesi değerler)
    assert r_ev == pytest.approx(1660.0)
    assert r_dep == pytest.approx(1340.0)


def test_avrupa_maci_ligleri_birbirine_baglar():
    """Güçlü ligin takımları Avrupa'da sürekli kazanırsa iki ligin ortalaması ayrışır."""

    e = EloSistemi()

    for s in range(3):
        for ev, dep in [("G1", "G2"), ("G2", "G1"), ("Z1", "Z2"), ("Z2", "Z1")]:
            lig = "GUCLU" if ev.startswith("G") else "ZAYIF"
            e.oyna(ev, dep, 1, 1, lig_ref=lig, sezon=2020 + s)

        for g, z in [("G1", "Z1"), ("G2", "Z2")]:
            e.oyna(g, z, 3, 0, tur="continental", sezon=2020 + s)
            e.oyna(z, g, 0, 2, tur="continental", sezon=2020 + s)

    assert e.lig_ortalamasi("GUCLU") - e.lig_ortalamasi("ZAYIF") > 100


def test_baslangic_fn_kadro_degerinden_puan_verir_yoksa_kurallara_doner():
    tahminler = {"Zengin": 1800.0}
    e = EloSistemi(baslangic_fn=lambda kulup, lig, tarih: tahminler.get(kulup), disaridan_baslangic=1350.0)

    r_ev, r_dep, _ = e.oyna("Zengin", "Bilinmeyen", 0, 0, tur="cup")

    assert r_ev == 1800.0
    assert r_dep == 1350.0  # değeri yok + sadece kupada görüldü → dışarıdan başlangıç


def test_k_degeri_ayarlanabilir():
    sabit = EloSistemi(k_degeri={"league": 20.0, "continental": 30.0, "cup": 0.0})
    sabit.oyna("A", "B", 5, 0, tur="cup")

    assert sabit.puan["A"] == sabit.puan["B"] == BASLANGIC


def test_fotmob_kaggle_cakismasi():
    from datetime import date

    import pandas as pd

    from features.league_strength import cakismayanlar

    kaggle = pd.DataFrame({
        "lig_ref": ["TUR1", "TUR1", "tm:CL"],
        "tur": ["league", "league", "continental"],
        "date": [date(2026, 5, 1), date(2026, 7, 6), date(2026, 5, 20)],
    })
    fm = pd.DataFrame({
        "competition_key": ["TUR1", "TUR1", "BUL1", "CUP_UCL", "CUP_UCL", "CUP_LIB"],
        "date": [date(2026, 6, 1), date(2026, 9, 1), date(2025, 3, 1), date(2026, 4, 1), date(2026, 9, 20), date(2024, 5, 1)],
    })

    kalan = cakismayanlar(fm, kaggle, {"CUP_UCL", "CUP_LIB"})

    assert list(zip(kalan.competition_key, kalan.date)) == [
        ("TUR1", date(2026, 9, 1)),      # Kaggle'ın son TUR1 tarihinden sonra
        ("BUL1", date(2025, 3, 1)),      # Kaggle'da hiç yok
        ("CUP_UCL", date(2026, 9, 20)),  # Kaggle'ın Avrupa son tarihinden sonra
        ("CUP_LIB", date(2024, 5, 1)),   # Libertadores Kaggle'da yok
    ]


def test_mac_listesi_zaman_damgali_tarihi_gune_cevirir(tmp_path):
    """Kaggle'ın yeni sürümünde games.date zaman damgası; FotMob tarihleriyle kıyaslanabilmeli."""
    from datetime import date

    import pandas as pd

    from features.league_strength import mac_listesi

    pd.DataFrame({
        "game_id": [1], "date": [pd.Timestamp("2026-05-01")], "season": [2025], "competition_id": ["TR1"],
        "competition_type": ["domestic_league"], "home_club_id": [10], "away_club_id": [20],
        "home_club_goals": [2], "away_club_goals": [1],
    }).to_parquet(tmp_path / "games.parquet")
    pd.DataFrame({"competition_id": ["TR1"], "type": ["domestic_league"]}).to_parquet(tmp_path / "competitions.parquet")

    df = mac_listesi(tmp_path)

    assert df.date.tolist() == [date(2026, 5, 1)] and type(df.date.iloc[0]) is date


def test_deger_elo_eslesmesi_karisik_kulup_kimlikleriyle_calisir():
    """FotMob'dan gelen 'fm:<id>' kulüpleri puan tablosunu object türüne çevirir; eşleşme yine çalışmalı."""
    import pandas as pd

    from features.league_strength import _deger_elo_eslesmesi

    degerler = pd.DataFrame({"club_id": [10], "date": [pd.Timestamp("2020-08-01")], "squad_value": [5e7], "players": [25]})
    uzun = pd.DataFrame({
        "date": pd.to_datetime(["2020-05-01", "2020-06-01", "2020-07-01"]),
        "club_id": pd.Series([10, "fm:99", 10], dtype=object),
        "elo": [1500.0, 1400.0, 1520.0], "mac_no": [1, 1, 2],
    })

    eslesme = _deger_elo_eslesmesi(degerler, uzun)

    assert eslesme[["club_id", "elo", "mac_no"]].values.tolist() == [[10, 1520.0, 2]]


def test_elo_gecmisi_karisik_kulup_kimlikleriyle_yazilir(tmp_path):
    """Transfermarkt (sayı) ve FotMob ('fm:<id>') kulüpleri aynı dosyaya metin olarak yazılır."""
    import duckdb
    import pandas as pd

    from features.league_strength import elo_gecmisi_yaz
    from ml.match_model import anahtar

    sonuclar = pd.DataFrame({"home_club_id": pd.Series([10, "fm:99"], dtype=object),
                             "away_club_id": pd.Series(["fm:7", 20], dtype=object), "home_elo_post": [1510.0, 1490.0]})
    yol = tmp_path / "club_elo_history.parquet"

    elo_gecmisi_yaz(sonuclar, yol)

    geri = pd.read_parquet(yol)
    assert [anahtar(k) for k in geri.home_club_id] == ["tm:10", "fm:99"]
    assert duckdb.sql(f"SELECT TRY_CAST(home_club_id AS BIGINT) FROM '{yol.as_posix()}'").fetchall() == [(10,), (None,)]
