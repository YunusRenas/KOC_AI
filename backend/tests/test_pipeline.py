import pytest

from ingest import pipeline


@pytest.fixture
def cagrilar(monkeypatch):
    kayit = []

    def kaydet(ad, patla_lig=None):
        def f(*args, **kwargs):
            lig = args[0][0] if isinstance(args[0], list) else args[0]
            kayit.append((ad, lig))

            if lig == patla_lig:
                raise RuntimeError("site çöktü")
        return f

    monkeypatch.setattr(pipeline, "close_abandoned_runs", lambda kaynaklar: None)
    monkeypatch.setattr(pipeline.kaggle_tm, "calistir", lambda: kayit.append(("kaggle", None)))
    monkeypatch.setattr(pipeline.kaggle_loader, "calistir", lambda: kayit.append(("kaggle_gecmis", None)))
    monkeypatch.setattr(pipeline.transfermarkt, "run_squads", kaydet("tm_kadro", patla_lig="BUL1"))
    monkeypatch.setattr(pipeline.transfermarkt, "run_injuries", kaydet("tm_sakatlik"))
    monkeypatch.setattr(pipeline.fotmob, "run_league", kaydet("fotmob"))
    monkeypatch.setattr(pipeline.fotmob_fikstur, "main", lambda ligler: kayit.append(("fikstur", None)))
    monkeypatch.setattr(pipeline.fotmob_maclar, "run_league", kaydet("fotmob_mac"))
    monkeypatch.setattr(pipeline.match_loader, "calistir", lambda: kayit.append(("mac_yukle", None)))
    monkeypatch.setattr(pipeline.match_profile, "calistir", lambda: kayit.append(("mac_profili", None)))
    monkeypatch.setattr(pipeline.profile_12m, "calistir", lambda: kayit.append(("profil_12m", None)))
    monkeypatch.setattr(pipeline, "bundesliga_kosu", lambda: kayit.append(("bundesliga_kosu", None)))    # ağ yok
    monkeypatch.setattr(pipeline, "_yukle", kaydet("yukle"))
    # Gerçek olay üretici tüm oyuncuları gerçek veritabanında karşılaştırırdı
    monkeypatch.setattr(pipeline, "_olay_uret", lambda: kayit.append(("olay_uret", None)))

    return kayit


def test_bir_lig_patlasa_da_zincir_devam_eder(cagrilar):
    pipeline.haftalik(["BUL1", "KOS1"])

    assert cagrilar[0] == ("kaggle", None)
    # BUL1'in TM kadrosu patladı ama diğer adımları ve sonraki lig yine çalıştı
    assert ("tm_sakatlik", "BUL1") in cagrilar
    assert ("fotmob", "BUL1") in cagrilar
    assert ("tm_kadro", "KOS1") in cagrilar
    # KOS1'in FotMob kimliği yok → FotMob adımı atlanır
    assert ("fotmob", "KOS1") not in cagrilar


def test_once_tum_kadrolar_sonra_sakatliklar(cagrilar):
    pipeline.haftalik(["SRB1", "KOS1"], kaynaklar=("tm",))

    sira = [c for c in cagrilar if c[0] in ("tm_kadro", "tm_sakatlik")]
    assert sira == [("tm_kadro", "SRB1"), ("tm_kadro", "KOS1"),
                    ("tm_sakatlik", "SRB1"), ("tm_sakatlik", "KOS1")]
    assert not any(c[0] == "fotmob" for c in cagrilar)


def test_sadece_fotmob_kaynagi(cagrilar):
    pipeline.haftalik(["SRB1"], kaynaklar=("fm",))

    assert ("fotmob", "SRB1") in cagrilar
    assert not any(c[0] in ("kaggle", "tm_kadro", "tm_sakatlik") for c in cagrilar)


def test_mac_detaylari_fiksturden_sonra_yukleme_en_sonda(cagrilar):
    pipeline.haftalik(["SRB1", "KOS1"], kaynaklar=("fm",))

    adlar = [c[0] for c in cagrilar]
    assert adlar.index("fikstur") < adlar.index("fotmob_mac") < adlar.index("mac_yukle")
    assert ("fotmob_mac", "KOS1") not in cagrilar          # FotMob Kosova'yı kapsamıyor
    assert adlar[-5:] == ["mac_yukle", "bundesliga_kosu", "mac_profili", "profil_12m", "olay_uret"]   # brifing olayları en sonda


@pytest.fixture
def kwargs_kayit(cagrilar, monkeypatch):
    kayit = []

    def sakatlik(*args, **kwargs):
        cagrilar.append(("tm_sakatlik", args[0][0]))
        kayit.append(("tm_sakatlik", kwargs))

    monkeypatch.setattr(pipeline.transfermarkt, "run_injuries", sakatlik)
    monkeypatch.setattr(pipeline, "_log_ayarla", lambda etiket: "x")
    monkeypatch.setattr(pipeline, "_uyanik_tut", lambda: None)
    return kayit


def test_tam_sakatlik_bayragi_toplayiciya_gecer(kwargs_kayit):
    pipeline.main(["haftalik", "--kaynak", "tm", "--tam-sakatlik", "SRB1"])
    assert ("tm_sakatlik", {"tam": True}) in kwargs_kayit


def test_varsayilan_akilli_mod(kwargs_kayit):
    pipeline.main(["haftalik", "--kaynak", "tm", "SRB1"])
    assert ("tm_sakatlik", {"tam": False}) in kwargs_kayit


def test_toplayici_komutu_tam_bayragi(monkeypatch):
    from ingest.transfermarkt import collector

    cagri = []
    monkeypatch.setattr(collector, "run_injuries", lambda ligler, **kw: cagri.append((ligler, kw)))
    collector.main(["injuries", "--tam", "SVN1"])
    collector.main(["injuries", "SVN1"])
    assert cagri == [(["SVN1"], {"tam": True}), (["SVN1"], {"tam": False})]
