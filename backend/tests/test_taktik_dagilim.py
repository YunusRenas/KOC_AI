from taktik.dagilim import say


def test_say_tetiklenme_dagilimi():
    sonuclar = [
        {"oneriler": [{"id": "a"}], "calismayanlar": [{"id": "b"}]},
        {"oneriler": [{"id": "a"}, {"id": "b"}], "calismayanlar": []},
        {"oneriler": [], "calismayanlar": [{"id": "a"}]},
    ]
    t = say(sonuclar, ["a", "b", "c"])
    assert t["a"] == {"tetiklendi": 2, "calismadi": 1, "tetiklenmedi": 0, "oran": 1.0}
    assert t["b"] == {"tetiklendi": 1, "calismadi": 1, "tetiklenmedi": 1, "oran": 1 / 2}
    assert t["c"] == {"tetiklendi": 0, "calismadi": 0, "tetiklenmedi": 3, "oran": 0.0}
    assert say([], ["a"])["a"]["oran"] is None


def test_oran_verisi_olan_takimlara_gore():
    sonuclar = [{"oneriler": [{"id": "a"}], "calismayanlar": []}] + [{"oneriler": [], "calismayanlar": [{"id": "a"}]}] * 9
    assert say(sonuclar, ["a"])["a"]["oran"] == 1.0        # verisi olan tek takımda tetiklendi: ölü değil
