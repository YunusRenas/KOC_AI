from player_compare import artilar_eksiler


def ist(pct=None, per90=None):
    return {"pct90": pct, "per90": per90, "value": per90}


def test_ayni_pozisyon_dilim_farki():
    a = {"goals": ist(90), "assists": ist(40), "shots": ist(70), "dribbles_succeeded": ist(20)}
    b = {"goals": ist(60), "assists": ist(80), "shots": ist(65), "dribbles_succeeded": ist(50)}
    r = artilar_eksiler(a, b, list(a))

    assert [x["key"] for x in r["pros"]] == ["goals"]                         # shots farkı 5: belirgin değil
    assert [x["key"] for x in r["cons"]] == ["assists", "dribbles_succeeded"]  # büyük farktan küçüğe
    assert r["basis"] == "percentile"


def test_farkli_pozisyon_ham_deger_ve_ters_istatistik():
    a = {"goals": ist(per90=0.6), "dribbled_past": ist(per90=2.0)}
    b = {"goals": ist(per90=0.3), "dribbled_past": ist(per90=1.0)}
    r = artilar_eksiler(a, b, list(a), ayni_pozisyon=False)

    assert [x["key"] for x in r["pros"]] == ["goals"]
    assert [x["key"] for x in r["cons"]] == ["dribbled_past"]   # daha çok çalımla geçilmek eksidir


def test_eksik_veri_atlanir():
    assert artilar_eksiler({"goals": ist(90)}, {}, ["goals"]) == {"pros": [], "cons": [], "basis": "percentile"}
