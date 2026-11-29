import numpy as np
import pandas as pd
import pytest

from ml.dl_deneyi import ab_ata, ayar_rapor_bol, ayar_sec, grup_deneyi, rastgele_sec
from ml.similarity import pca_kur
from ml.similarity_mac12 import BOLGE_SUTUNLARI


def test_ayar_rapor_bol_sabit_ve_yari():
    ids = np.arange(101)
    m1, m2 = ayar_rapor_bol(ids, 9), ayar_rapor_bol(ids, 9)
    assert np.array_equal(m1, m2)
    assert m1.dtype == bool and abs(m1.sum() - 50.5) <= 1


def test_ayar_sec_sirasi():
    d = [{"k": 8, "gizli": 32, "ilk5": 0.4, "ilk1": 0.2},
         {"k": 6, "gizli": 64, "ilk5": 0.4, "ilk1": 0.3},
         {"k": 4, "gizli": 64, "ilk5": 0.4, "ilk1": 0.3},
         {"k": 4, "gizli": 32, "ilk5": 0.4, "ilk1": 0.3},
         {"k": 16, "gizli": 32, "ilk5": 0.3, "ilk1": 0.9}]
    assert ayar_sec(d) == {"k": 4, "gizli": 32, "ilk5": 0.4, "ilk1": 0.3}


def test_rastgele_sec_kaleci_ve_haric():
    rng = np.random.default_rng(0)
    gruplar = ["ATT"] * 20 + ["MID"] * 20 + ["DEF"] * 20 + ["GK"] * 20
    adaylar = pd.DataFrame({"player_id": np.arange(80), "position_group": gruplar,
                            "competition_ref": rng.choice(list("ABCDEFG"), 80)})
    haric = {0, 1, 60}

    s = rastgele_sec(adaylar, haric, tohum=9)

    assert len(s) == 10 and len(set(s)) == 10 and not set(s) & haric
    gk = adaylar.set_index("player_id").loc[s, "position_group"].eq("GK").sum()
    assert gk <= 2
    assert s == rastgele_sec(adaylar, haric, tohum=9)


def test_ab_ata_dengeli_ve_sabit():
    a = ab_ata(list(range(1, 21)), tohum=9)
    assert a == ab_ata(list(range(1, 21)), tohum=9)
    assert all({v["A"], v["B"]} == {"pca", "ae"} for v in a.values())
    assert 0 < sum(v["A"] == "ae" for v in a.values()) < 20


def _grup(n, tohum=0):
    rng = np.random.default_rng(tohum)
    M = pd.DataFrame(rng.normal(50, 15, size=(n, 8)), columns=[f"s{i}" for i in range(8)],
                     index=np.arange(n) + 100)
    for c in BOLGE_SUTUNLARI:
        M[c] = rng.uniform(0, 100, n)
    A = M + rng.normal(0, 3, size=M.shape)
    B = M + rng.normal(0, 3, size=M.shape)
    A.attrs["isi"] = np.ones(n, dtype=bool)
    B.attrs["isi"] = np.r_[np.ones(n - 3, dtype=bool), np.zeros(3, dtype=bool)]
    alt = {int(i): ("LB" if j % 2 else "CB") for j, i in enumerate(M.index)}
    return M, A, B, alt


def _sahte_ae(M, agirliklar, k, gizli, tohumlar=(0, 1, 2, 3, 4)):
    g = pca_kur(M, agirliklar)
    g.ad, g.bilesen = "ae", k
    return g


def test_grup_yetersiz():
    M, A, B, alt = _grup(60)
    sonuc, listeler = grup_deneyi(M, A.iloc[:9], B.iloc[:9], alt, {}, ae_kurucu=_sahte_ae)
    assert sonuc["durum"] == "yetersiz" and sonuc["kapsam"] == 9
    assert listeler is None


def test_grup_deneyi_yapisi():
    M, A, B, alt = _grup(80)
    sonuc, listeler = grup_deneyi(M, A, B, alt, {}, ae_kurucu=_sahte_ae)

    assert sonuc["durum"] == "tamam" and sonuc["kapsam"] == 80 and sonuc["oyuncu"] == 80
    for yontem in ("pca", "ae"):
        kb = sonuc[yontem]["kendini_bulma"]
        assert kb["tum"]["ilk1"] > 0.5                       # gürültü küçük → kendini bulur
        assert kb["tum"]["n"] + sonuc["ayar_n"] == 80
        assert kb["isisiz"]["n"] <= 3
        assert 0 <= sonuc[yontem]["alt_mevki"] <= 1
    assert len(sonuc["ae"]["tohum_oynakligi"]) == 5
    assert {"k", "gizli"} <= set(sonuc["ae"]["ayar"])
    assert len(sonuc["ayar_denemeleri"]) == 5 * 2           # 14 sütun: k ∈ {4,6,8,10,12} × gizli ∈ {32,64}
    assert set(listeler) == {"ids", "pca", "ae"} and listeler["pca"].shape[0] == 80


@pytest.mark.db
def test_kullanici_oyunculari_coz():
    from db import get_connection
    from ml.common import sql_df
    from ml.dl_deneyi import kullanici_oyunculari_coz

    conn = get_connection()
    try:
        d = sql_df(conn, "SELECT p.id, p.name FROM core.players p JOIN core.player_profile_12m f ON f.player_id = p.id "
                         "WHERE p.is_active ORDER BY p.market_value_eur DESC NULLS LAST LIMIT 1")
        oid, ad = int(d.id.iloc[0]), d.name.iloc[0]

        ids, sorunlar = kullanici_oyunculari_coz(conn, [ad.upper(), "Zzzqx Yokoyuncu"], {oid})
        assert ids == [oid]
        assert len(sorunlar) == 1 and "Zzzqx" in sorunlar[0] and "bulunamadı" in sorunlar[0]

        ids, sorunlar = kullanici_oyunculari_coz(conn, [ad], set())
        assert ids == [] and "yetersiz" in sorunlar[0]
    finally:
        conn.close()


def test_kart_yaz_tamam_ve_yetersiz(tmp_path, monkeypatch):
    import ml.dl_deneyi as d

    monkeypatch.setattr(d, "KART_DIR", tmp_path)
    M, A, B, alt = _grup(80)
    tamam, _ = grup_deneyi(M, A, B, alt, {}, ae_kurucu=_sahte_ae)
    yetersiz, _ = grup_deneyi(M, A.iloc[:3], B.iloc[:3], alt, {}, ae_kurucu=_sahte_ae)

    d._kart_yaz({"gruplar": {"Attack": tamam, "Goalkeeper": yetersiz}})
    metin = (tmp_path / "dl_deneyi.md").read_text(encoding="utf-8")

    assert "Kör oy bekleniyor" in metin
    assert "| Goalkeeper | 80 | 3 | yetersiz" in metin
    assert "AE (k=" in metin
