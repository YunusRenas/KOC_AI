import numpy as np
import pandas as pd
import pytest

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


# --- 8.7d Task 7: iki model, birleştirme, yazım ---

import pytest

from ml.similarity import birlestir, kur, satirlar, uyum_kumede, yaz


def test_birlestir_kazanan_onceligi():
    k = [(1, 2, 0.9, 1, "mac12"), (3, 4, 0.8, 1, "mac12")]
    d = [(1, 5, 0.7, 1, "sezon"), (6, 7, 0.6, 1, "sezon")]

    assert sorted(birlestir(k, d)) == sorted(k + [(6, 7, 0.6, 1, "sezon")])


def test_uyum_kumede_yalniz_ortak_oyuncular():
    ids = np.array([10, 11, 12, 13])
    alt = {10: "RW", 11: "RW", 12: "LW", 13: "LW"}
    sira = np.array([[1], [0], [3], [2]])

    assert uyum_kumede(ids, sira, alt, {10, 11}, n=1) == 1.0
    assert uyum_kumede(ids, sira, alt, set(), n=1) is None
    # 10 ve 12 seçili: 10 → 11 (RW, aynı), 12 → 13 (LW, aynı)
    assert uyum_kumede(ids, sira, alt, {10, 12}, n=1) == 1.0
    # komşusu farklı alt mevkide
    assert uyum_kumede(ids, np.array([[2], [3], [0], [1]]), alt, {10, 11}, n=1) == 0.0


def test_satirlar_ve_kur():
    rng = np.random.default_rng(0)
    M = pd.DataFrame(rng.normal(size=(12, 4)), index=range(100, 112), columns=list("abcd"))

    sonuc = kur(M, {"a": 1.0})

    assert list(sonuc["ids"]) == list(range(100, 112))
    assert sonuc["sira"].shape == sonuc["skor"].shape and sonuc["bilesen"] >= 1

    s = satirlar(sonuc, "mac12")

    assert len(s) == sonuc["sira"].size
    assert s[0][4] == "mac12" and s[0][3] == 1 and s[0][0] == 100 and s[0][1] != 100


def _gecici_tablo(cur):
    cur.execute("CREATE TEMP TABLE pytest_benzer (LIKE core.player_similar INCLUDING ALL)")


@pytest.mark.db
def test_yaz_hata_verirse_tablo_degismez():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            _gecici_tablo(cur)
        conn.commit()

        yaz(conn, [(1, 2, 0.9, 1, "mac12")], tablo="pytest_benzer")

        with pytest.raises(Exception):
            yaz(conn, [(5, 6, None, 1, "sezon")], tablo="pytest_benzer")     # score NOT NULL ihlali

        with conn.cursor() as cur:
            cur.execute("SELECT player_id, similar_id, rank, model FROM pytest_benzer")
            assert cur.fetchall() == [(1, 2, 1, "mac12")]
    finally:
        conn.rollback()
        conn.close()


def test_yaz_gecersiz_tablo_adini_reddeder():
    with pytest.raises(ValueError):
        yaz(None, [], tablo="x; DROP TABLE core.players")


# --- fix round 1 ---

from ml.similarity import _kazanan_sec, _metrikler, rastgele_kumede


def test_rastgele_kumede_yalniz_secili_ve_tekrarlanabilir():
    ids = np.arange(20)
    alt = {int(i): "A" if i < 10 else "B" for i in ids}

    a = rastgele_kumede(ids, alt, {0, 1, 2}, np.random.default_rng(0))
    b = rastgele_kumede(ids, alt, {0, 1, 2}, np.random.default_rng(0))

    assert a == b and 0.0 <= a <= 1.0
    assert rastgele_kumede(ids, alt, set(), np.random.default_rng(0)) is None
    assert rastgele_kumede(ids, {int(i): "A" for i in ids}, {0}, np.random.default_rng(0)) == 1.0


def test_metrikler_ortak_kumede_rastgele_var():
    ids = np.arange(6)
    sira = np.array([[1], [0], [3], [2], [5], [4]])
    s = {"ids": ids, "sira": sira, "skor": np.ones((6, 1)), "bilesen": 1}
    alt = {i: "A" if i < 3 else "B" for i in range(6)}

    _, ortak = _metrikler({"sezon": {"Attack": s}, "mac12": {"Attack": s}}, alt, np.random.default_rng(0))

    assert ortak["Attack"]["oyuncu"] == 6 and "rastgele" in ortak["Attack"]
    assert 0.0 <= ortak["Attack"]["rastgele"] <= 1.0


def test_kazanan_sec():
    assert _kazanan_sec("mac12", {"winner": "sezon"}) == ("mac12", True)
    assert _kazanan_sec(None, {"winner": "mac12"}) == ("mac12", True)
    assert _kazanan_sec(None, {}) == ("sezon", False)
    assert _kazanan_sec(None, None) == ("sezon", False)


def test_birlestir_bos_kazananda_digerinin_hepsi_kalir():
    d = [(1, 2, 0.5, 1, "sezon"), (3, 4, 0.4, 1, "sezon")]

    assert birlestir([], d) == d


@pytest.mark.db
def test_yaz_bos_liste_tabloyu_silmez():
    from db import get_connection

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            _gecici_tablo(cur)
        conn.commit()
        yaz(conn, [(1, 2, 0.9, 1, "sezon")], tablo="pytest_benzer")

        with pytest.raises(ValueError):
            yaz(conn, [], tablo="pytest_benzer")

        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM pytest_benzer")
            assert cur.fetchone()[0] == 1
    finally:
        conn.rollback()
        conn.close()


# --- final fix: bilinmeyen alt mevki ("?") uyum sayılmaz; ısısız komşu oranı ---

from ml.similarity import isisiz_komsu_orani


def test_alt_pozisyon_uyumu_bilinmeyen_alt_mevki_puanlanmaz_ve_eslesmez():
    # 0: RW (komşu 1 = RW → 1), 1: RW (komşu 2 = ? → 0), 2 ve 3: ? (puanlanmaz)
    alt = ["RW", "RW", "?", "?"]
    sira = np.array([[1], [2], [3], [2]])

    uyum, rastgele = alt_pozisyon_uyumu(alt, sira, np.random.default_rng(0), n=1)

    assert uyum == 0.5                      # "?" komşu eşleşme değil; "?" oyuncular paydada yok
    assert 0.0 <= rastgele <= 1.0
    assert alt_pozisyon_uyumu(["?", "?", "?"], np.array([[1], [2], [0]]), np.random.default_rng(0), n=1) == (None, None)


def test_uyum_kumede_bilinmeyen_alt_mevki():
    ids = np.array([10, 11, 12])
    sira = np.array([[1, 2], [0, 2], [0, 1]])
    alt = {10: "RW", 11: "RW"}               # 12 bilinmiyor

    # 10: komşular 11 (RW), 12 (?) → 1/2; 11: 10 (RW), 12 (?) → 1/2; 12 puanlanmaz
    assert uyum_kumede(ids, sira, alt, {10, 11, 12}, n=2) == 0.5
    assert uyum_kumede(ids, sira, alt, {12}, n=2) is None


def test_rastgele_kumede_bilinmeyen_alt_mevki():
    ids = np.arange(4)
    alt = {0: "A", 1: "A", 2: "A"}           # 3 bilinmiyor
    rng = np.random.default_rng(0)

    assert rastgele_kumede(ids, alt, {3}, rng, n=2) is None
    # 0 için adaylar 1,2,3: n=3 → hepsi seçilir, 2/3 eşleşir
    assert rastgele_kumede(ids, alt, {0}, rng, n=3) == pytest.approx(2 / 3)


def test_isisiz_komsu_orani():
    isi = np.array([True, False, False, True])
    sira = np.array([[1, 2], [2, 0], [1, 3], [0, 1]])

    # 1: komşular 2 (ısısız), 0 (ısılı) → 0.5; 2: 1 (ısısız), 3 (ısılı) → 0.5
    assert isisiz_komsu_orani(isi, sira, n=2) == 0.5
    assert isisiz_komsu_orani(np.array([True, True]), np.array([[1], [0]]), n=1) is None


def test_metrikler_mac12_isisiz_komsu_ve_taban_orani():
    ids = np.arange(6)
    sira = np.array([[1], [0], [3], [2], [5], [4]])
    isi = np.array([True, True, False, False, False, True])
    s = {"ids": ids, "sira": sira, "skor": np.ones((6, 1)), "bilesen": 1}
    alt = {i: "A" for i in range(6)}

    metrik, _ = _metrikler({"sezon": {"Attack": s}, "mac12": {"Attack": {**s, "isi": isi}}}, alt,
                           np.random.default_rng(0))

    m = metrik["mac12"]["Attack"]
    assert m["isisiz_oyuncu"] == 3 and m["isisiz_pay"] == 0.5
    # ısısız 2 → 3 (ısısız), 3 → 2 (ısısız), 4 → 5 (ısılı): top-1 üzerinden (1 + 1 + 0) / 3
    assert m["isisiz_komsu_orani_top5"] == pytest.approx(2 / 3, abs=1e-3)
    assert "isisiz_pay" not in metrik["sezon"]["Attack"]


def test_kart_yaz_isisiz_ve_ortak_kume_notlari(tmp_path, monkeypatch):
    import ml.similarity as sim

    monkeypatch.setattr(sim, "KART_DIR", tmp_path)
    satir = {"oyuncu": 100, "pca_bilesen": 5, "alt_pozisyon_uyumu_top5": 0.5, "rastgele": 0.25}
    rapor = {"metrics": {"sezon": {"Attack": satir},
                         "mac12": {"Attack": {**satir, "isisiz_oyuncu": 20, "isisiz_pay": 0.2,
                                              "isisiz_komsu_orani_top5": 0.4}}},
             "common": {"Attack": {"oyuncu": 90, "sezon": 0.5, "mac12": None, "rastgele": 0.25}},
             "coverage": {"sezon": {"ENG1": 100}, "mac12": {"ENG1": 100}}, "examples": []}

    sim._kart_yaz(rapor, "sezon", False)
    metin = (tmp_path / "similarity.md").read_text(encoding="utf-8")

    assert "| Attack | 20 | 20.0% | 40.0% |" in metin
    assert "ortak kümeyle sınırlı değil" in metin and "tüm grubunda" in metin
    assert "sezon grubunun tamamından" in metin and "kasıtlıdır" in metin


def _rastgele_M(n=80, tohum=0):
    rng = np.random.default_rng(tohum)
    M = pd.DataFrame(rng.normal(50, 15, size=(n, 8)), columns=[f"s{i}" for i in range(8)])
    M["konum_x"] = rng.uniform(0, 100, n)
    M["konum_y"] = rng.uniform(0, 100, n)
    M.index = np.arange(1000, 1000 + n)
    return M


def test_pca_kur_tam_matris_gomme_ile_ayni():
    from ml.similarity import gomme, pca_kur

    M = _rastgele_M()
    g = pca_kur(M, None)
    E, n = gomme(M)

    assert g.ad == "pca"
    assert g.bilesen == n
    assert np.allclose(g.donustur(M), E)


def test_donustur_yeni_satir_ayni_olcekle():
    from ml.similarity import pca_kur

    M = _rastgele_M()
    g = pca_kur(M, None)
    parca = M.iloc[:5].copy()

    assert np.allclose(g.donustur(parca), g.donustur(M)[:5])


def test_kur_gomucu_verilirse_onu_kullanir():
    from ml.similarity import kur, pca_kur

    M = _rastgele_M()
    s = kur(M, None, gomucu=pca_kur(M, None))
    assert s["bilesen"] == pca_kur(M, None).bilesen
    assert s["sira"].shape == (len(M), 50)


def _mac_df(n=70, tohum=0):
    from ml.similarity_mac12 import MAC12_PROFIL

    rng = np.random.default_rng(tohum)
    satirlar = []
    for i in range(n):
        stats = {k: {"percentile": float(rng.uniform(0, 100))} for k in MAC12_PROFIL["ATT"]}
        satirlar.append({"player_id": 5000 + i, "position_group": "ATT", "sub_position": "CF", "minutes": 900,
                         "stats": stats, "zones": None, "pitch_x": rng.uniform(), "pitch_y": rng.uniform(),
                         "competition_ref": "L"})
    return pd.DataFrame(satirlar)


def _bos_sezon_df():
    return pd.DataFrame(columns=["player_id", "position", "sub_position", "minutes", "stats", "pitch_x", "pitch_y"])


def test_torch_yoksa_pca(monkeypatch, caplog):
    import logging

    from ml.similarity import _modelleri_kur

    monkeypatch.setattr("ml.similarity_ae.torch_var", lambda: False)
    with caplog.at_level(logging.WARNING):
        modeller, kullanilan = _modelleri_kur(_bos_sezon_df(), _mac_df(), mac12_yontem="ae",
                                              ae_ayar={"Attack": {"k": 4, "gizli": 32}})

    assert kullanilan == "pca"
    assert "Attack" in modeller["mac12"]
    assert "torch" in caplog.text


def test_varsayilan_pca():
    from ml.similarity import _modelleri_kur, pca_kur
    from ml.similarity_mac12 import BOLGE_AGIRLIGI, BOLGE_SUTUNLARI, MAC12_PROFIL, mac12_matrisi

    modeller, kullanilan = _modelleri_kur(_bos_sezon_df(), _mac_df())
    M = mac12_matrisi(_mac_df(), MAC12_PROFIL["ATT"])
    assert kullanilan == "pca"
    assert modeller["mac12"]["Attack"]["bilesen"] == pca_kur(M, {c: BOLGE_AGIRLIGI for c in BOLGE_SUTUNLARI}).bilesen


def test_ae_ayari_kullanilir():
    pytest.importorskip("torch")
    from ml.similarity import _modelleri_kur

    modeller, kullanilan = _modelleri_kur(_bos_sezon_df(), _mac_df(), mac12_yontem="ae",
                                          ae_ayar={"Attack": {"k": 4, "gizli": 32}})
    assert kullanilan == "ae"
    assert modeller["mac12"]["Attack"]["bilesen"] == 4


def test_rapor_alanlari_tasi():
    from ml.similarity import _rapor_alanlari_tasi

    rapor = {"metrics": {}, "winner": "sezon"}
    _rapor_alanlari_tasi({"winner": "mac12", "mac12_yontem": "ae", "ae_ayar": {"Attack": {"k": 6}}}, rapor)
    assert rapor == {"metrics": {}, "winner": "sezon", "mac12_yontem": "ae", "ae_ayar": {"Attack": {"k": 6}}}
    _rapor_alanlari_tasi(None, rapor)


def test_kart_yaz_gomme_yontemi_satiri(tmp_path, monkeypatch):
    import ml.similarity as sim

    monkeypatch.setattr(sim, "KART_DIR", tmp_path)
    satir = {"oyuncu": 100, "pca_bilesen": 5, "alt_pozisyon_uyumu_top5": 0.5, "rastgele": 0.25}
    rapor = {"metrics": {"sezon": {"Attack": satir}, "mac12": {"Attack": satir}}, "common": {},
             "coverage": {"sezon": {}, "mac12": {}}, "examples": [],
             "mac12_yontem": "ae", "mac12_yontem_kullanilan": "pca"}

    sim._kart_yaz(rapor, "mac12", True)
    metin = (tmp_path / "similarity.md").read_text(encoding="utf-8")

    assert "mac12 gömme yöntemi: **PCA**" in metin and "dl_deneyi.md" in metin
    assert "torch olmadığı için PCA" in metin
    assert "Bileşen (k)" in metin
