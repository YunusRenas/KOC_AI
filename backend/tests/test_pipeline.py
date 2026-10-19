from ingest import pipeline


def test_haftalik_zincir_bir_lig_patlasa_da_devam_eder(monkeypatch):
    cagrilar = []

    def kaydet(ad, patla_lig=None):
        def f(*args, **kwargs):
            lig = args[0][0] if isinstance(args[0], list) else args[0]
            cagrilar.append((ad, lig))

            if lig == patla_lig:
                raise RuntimeError("site çöktü")
        return f

    monkeypatch.setattr(pipeline.kaggle_tm, "calistir", lambda: cagrilar.append(("kaggle", None)))
    monkeypatch.setattr(pipeline.transfermarkt, "run_squads", kaydet("tm_kadro", patla_lig="BUL1"))
    monkeypatch.setattr(pipeline.transfermarkt, "run_injuries", kaydet("tm_sakatlik"))
    monkeypatch.setattr(pipeline.fotmob, "run_league", kaydet("fotmob"))
    monkeypatch.setattr(pipeline, "_yukle", kaydet("yukle"))

    pipeline.haftalik(["BUL1", "KOS1"])

    assert cagrilar[0] == ("kaggle", None)
    # BUL1'in TM kadrosu patladı ama diğer adımları ve sonraki lig yine çalıştı
    assert ("fotmob", "BUL1") in cagrilar
    assert ("yukle", "BUL1") in cagrilar
    assert ("tm_kadro", "KOS1") in cagrilar
    # KOS1'in FotMob kimliği yok → FotMob adımı atlanır
    assert ("fotmob", "KOS1") not in cagrilar
