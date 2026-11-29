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


def _oy_metni(n=20, harf="A"):
    return " ".join(f"{i}{harf}" for i in range(1, n + 1))


def test_oylari_coz_gecerli():
    from ml.dl_deneyi import oylari_coz

    o = oylari_coz("1a, 2B 3= " + " ".join(f"{i}A" for i in range(4, 21)))
    assert len(o) == 20 and o[1] == "A" and o[2] == "B" and o[3] == "="


@pytest.mark.parametrize("metin", [_oy_metni(19), "1C " + _oy_metni(20)[3:], "1A 1B " + _oy_metni(20)[6:],
                                   _oy_metni(20) + " 21A", "hepsi A"])
def test_oylari_coz_hatalar(metin):
    from ml.dl_deneyi import oylari_coz

    with pytest.raises(ValueError):
        oylari_coz(metin)


def _anahtar(n=20):
    return {no: ({"A": "ae", "B": "pca"} if no % 2 else {"A": "pca", "B": "ae"}) for no in range(1, n + 1)}


def _gruplar(pca_ilk5=0.5, ae_ilk5=0.5, pca_alt=0.8, ae_alt=0.8):
    kb = lambda v: {"tum": {"n": 100, "ilk5": v}}  # noqa: E731
    return {"Attack": {"durum": "tamam", "pca": {"kendini_bulma": kb(pca_ilk5), "alt_mevki": pca_alt},
                       "ae": {"kendini_bulma": kb(ae_ilk5), "alt_mevki": ae_alt}},
            "Goalkeeper": {"durum": "yetersiz"}}


def test_karar_cogunluk_ve_esitlik():
    from ml.dl_deneyi import karar_ver

    a = _anahtar()
    # tek no → A = ae. 8 ae, 7 pca, 5 eşit
    oylar = {no: ("A" if no % 2 else "B") for no in range(1, 9)}
    oylar.update({no: ("B" if no % 2 else "A") for no in range(9, 16)})
    oylar.update({no: "=" for no in range(16, 21)})
    k = karar_ver(oylar, a, _gruplar())
    assert (k["ae_oy"], k["pca_oy"], k["esit"], k["kazanan"], k["uyari"]) == (8, 7, 5, "ae", None)

    oylar.update({8: "="})                                   # 7–7
    assert karar_ver(oylar, a, _gruplar())["kazanan"] == "pca"
    assert karar_ver({no: "=" for no in range(1, 21)}, a, _gruplar())["kazanan"] == "pca"


def test_karar_uyari():
    from ml.dl_deneyi import karar_ver

    oylar = {no: ("A" if no % 2 else "B") for no in range(1, 21)}     # hepsi ae
    k = karar_ver(oylar, _anahtar(), _gruplar(pca_ilk5=0.50, ae_ilk5=0.44))
    assert k["kazanan"] == "ae" and k["uyari"] and "kendini bulma" in k["uyari"]
    k = karar_ver(oylar, _anahtar(), _gruplar(pca_alt=0.80, ae_alt=0.74))
    assert k["uyari"] and "alt mevki" in k["uyari"]
    assert karar_ver(oylar, _anahtar(), _gruplar(pca_ilk5=0.50, ae_ilk5=0.46))["uyari"] is None


@pytest.fixture
def gecici_model(tmp_path, monkeypatch):
    import ml.common
    import ml.dl_deneyi as d

    monkeypatch.setattr(ml.common, "MODEL_DIR", tmp_path / "models")
    monkeypatch.setattr(d, "MODEL_DIR", tmp_path / "models")
    monkeypatch.setattr(d, "KART_DIR", tmp_path)
    (tmp_path / "models").mkdir()
    return tmp_path / "models"


def test_oyla_deney_yokken(gecici_model):
    from ml.dl_deneyi import oyla

    assert oyla(_oy_metni(), onayla=False) == 2
    assert not (gecici_model / "similarity.json").exists()


def _deney_kaydet(klasor, gruplar):
    import json

    kor = [{"no": no, "player_id": 1000 + no, "ad": f"O{no}", "kaynak": "rastgele",
            "listeler": {"pca": [1], "ae": [2]}} for no in range(1, 21)]
    (klasor / "dl_deneyi.json").write_text(json.dumps(
        {"gruplar": gruplar, "kor": {"oyuncular": kor}, "ae_ayar": {"Attack": {"k": 6, "gizli": 32}}}),
        encoding="utf-8")
    (klasor / "dl_deneyi_anahtar.json").write_text(json.dumps({str(k): v for k, v in _anahtar().items()}),
                                                   encoding="utf-8")


def _tam_gruplar(ae_ilk5=None):
    import json

    M, A, B, alt = _grup(80)
    s, _ = grup_deneyi(M, A, B, alt, {}, ae_kurucu=_sahte_ae)
    s = json.loads(json.dumps(s))
    if ae_ilk5 is not None:
        s["ae"]["kendini_bulma"]["tum"]["ilk5"] = ae_ilk5
    return {"Attack": s}


def test_oyla_similarity_alanlarini_korur(gecici_model):
    import json

    from ml.dl_deneyi import oyla

    _deney_kaydet(gecici_model, _tam_gruplar())
    (gecici_model / "similarity.json").write_text(json.dumps({"winner": "mac12", "trained_at": "x"}), encoding="utf-8")

    assert oyla(" ".join(f"{no}{'A' if no % 2 else 'B'}" for no in range(1, 21)), onayla=False) == 0

    sim = json.loads((gecici_model / "similarity.json").read_text(encoding="utf-8"))
    assert sim["winner"] == "mac12" and sim["trained_at"] == "x"
    assert sim["mac12_yontem"] == "ae" and sim["ae_ayar"] == {"Attack": {"k": 6, "gizli": 32}}
    deney = json.loads((gecici_model / "dl_deneyi.json").read_text(encoding="utf-8"))
    assert deney["karar"]["kazanan"] == "ae" and deney["oylar"]["1"] == "A"
    kart = (gecici_model.parent / "dl_deneyi.md").read_text(encoding="utf-8")
    assert "Kazanan: autoencoder" in kart and "| 1 | O1 | A | autoencoder |" in kart


def test_oyla_uyarida_onaysiz_kaydetmez(gecici_model):
    from ml.dl_deneyi import oyla

    _deney_kaydet(gecici_model, _tam_gruplar(ae_ilk5=0.0))
    hepsi_ae = " ".join(f"{no}{'A' if no % 2 else 'B'}" for no in range(1, 21))

    assert oyla(hepsi_ae, onayla=False) == 3
    assert not (gecici_model / "similarity.json").exists()
    assert oyla(hepsi_ae, onayla=True) == 0
    assert (gecici_model / "similarity.json").exists()
