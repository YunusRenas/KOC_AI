import pytest

from unified_scout_score_service import UnifiedScoutScoreService


@pytest.fixture
def servis():
    return UnifiedScoutScoreService()


@pytest.mark.parametrize(
    "yas, beklenen",
    [(18, 15), (23, 13), (26, 10), (30, 7), (34, 4), (38, 2), (None, 4)],
)
def test_yas_puani(servis, yas, beklenen):
    assert servis._score_age({"age": yas})["score"] == beklenen


@pytest.mark.parametrize(
    "puan, not_",
    [(90, "A"), (85, "A"), (80, "B+"), (70, "B"), (60, "C+"), (50, "C"), (10, "D")],
)
def test_harf_notu(servis, puan, not_):
    assert servis._grade_score(puan) == not_


def test_skor_0_ile_100_arasinda_ve_aciklamali(servis):
    oyuncu = {
        "full_name": "Test Oyuncu",
        "age": 22,
        "position": "Centre-Forward",
        "market_value_eur": 5_000_000,
        "total_minutes": 2500,
        "total_goals": 12,
        "total_assists": 5,
        "data_quality_level": 3,
        "has_transfermarkt_source": True,
        "has_performance_data": True,
    }

    sonuc = servis.calculate_score(oyuncu)

    assert sonuc["ok"] is True
    assert 0 <= sonuc["score"] <= 100
    assert sonuc["grade"] == servis._grade_score(sonuc["score"])
    assert len(sonuc["breakdown"]) == 5


def test_bos_oyuncu_cokmez(servis):
    sonuc = servis.calculate_score({})

    assert sonuc["ok"] is True
    assert 0 <= sonuc["score"] <= 100
