import random

from assistant.veri_uret import NIYETLER, ornek, sablon_bol, uret
from assistant.varliklar import KULUP_ETIKETI, OYUNCU_ETIKETI


def test_sablonlar_egitim_ve_testte_cakismaz():
    egitim, test = sablon_bol()

    for niyet in NIYETLER:
        assert set(egitim[niyet]).isdisjoint(test[niyet])
        assert test[niyet] and egitim[niyet]
        assert set(egitim[niyet]) | set(test[niyet]) == set(NIYETLER[niyet])


def test_uretim_tekrarlanabilir_ve_tekil():
    egitim, _ = sablon_bol()
    a, b = uret(egitim, ornek_sayisi=30, tohum=5), uret(egitim, ornek_sayisi=30, tohum=5)

    assert a == b
    assert len({m for m, _ in a}) == len(a)


def test_ornek_maskeli_ve_normallestirilmis():
    rng = random.Random(0)
    for _ in range(50):
        m = ornek("{O}'nun {K}'ye karşı 2,5 milyon değeri [var|yok]", rng, hata_orani=0, dolgu_orani=0)
        assert m.startswith(OYUNCU_ETIKETI) and KULUP_ETIKETI in m
        assert "2.5 milyon" in m and m == m.strip()
        # Türkçe karakter ve noktalama kalmaz (soru sırasındaki maskeli metinle aynı biçim)
        assert all(c.isascii() for c in m) and "'" not in m


def test_yazim_hatasi_etiket_ve_sayilara_dokunmaz():
    rng = random.Random(1)
    for _ in range(200):
        kelimeler = ornek("{O} 23 yaş altı oyuncular", rng, hata_orani=1.0, dolgu_orani=0).split()
        assert kelimeler[0] == OYUNCU_ETIKETI and "23" in kelimeler


def test_bir_niyete_sablon_eklemek_digerlerinin_testini_degistirmez(monkeypatch):
    """Ölçüm karşılaştırılabilir kalsın: player_stats'a şablon eklenince diğer niyetlerin test şablonları aynı kalmalı."""
    import assistant.veri_uret as vu

    _, once = sablon_bol()
    monkeypatch.setitem(vu.NIYETLER, "player_stats", vu.NIYETLER["player_stats"] + [f"{{O}} yeni kalıp {i}" for i in range(14)])
    _, sonra = sablon_bol()
    for niyet in NIYETLER:
        if niyet != "player_stats":
            assert sonra[niyet] == once[niyet], niyet
