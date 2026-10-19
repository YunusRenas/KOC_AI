import pytest

from features.injury_types import normalize_injury, severity


@pytest.mark.parametrize("ham, bolge, tur", [
    ("Hamstring injury", "hamstring", "muscle"),
    ("Hamstring muscle injury", "hamstring", "muscle"),
    ("Torn muscle fiber in the adductor area", "groin", "muscle"),
    ("Cruciate ligament tear", "knee", "ligament"),
    ("Cruciate ligament surgery", "knee", "surgery"),
    ("Meniscus tear", "knee", "ligament"),
    ("Ankle sprain", "ankle", "ligament"),
    ("Achilles tendon rupture", "achilles", "tendon"),
    ("Achilles tendon problems", "achilles", "tendon"),
    ("Metatarsal fracture", "foot", "bone"),
    ("Broken fibula", "leg", "bone"),
    ("Broken collarbone", "shoulder", "bone"),
    ("Stress reaction of the bone", "general", "bone"),
    ("Knock", "general", "impact"),
    ("Dead leg", "thigh", "impact"),
    ("concussion", "head", "impact"),
    ("Corona virus", "general", "illness"),
    ("Stomach flu", "general", "illness"),
    ("Ill", "general", "illness"),
    ("Appendectomy", "general", "illness"),
    ("Fitness", "general", "load"),
    ("Muscle fatigue", "general", "load"),
    ("Thigh problems", "thigh", "muscle"),   # uyluk/baldır/kasık "problemleri" pratikte kas kaynaklı
    ("Knee problems", "knee", "unknown"),
    ("Inflammation of pubic bone", "groin", "bone"),
    ("unknown injury", "general", "unknown"),
    (None, "general", "unknown"),
])
def test_normalizasyon(ham, bolge, tur):
    assert normalize_injury(ham) == (bolge, tur)


@pytest.mark.parametrize("gun, sinif", [(1, "minimal"), (3, "minimal"), (4, "mild"), (7, "mild"),
                                        (8, "moderate"), (28, "moderate"), (29, "severe"), (250, "severe"),
                                        (None, None)])
def test_siddet_uefa_siniflari(gun, sinif):
    assert severity(gun) == sinif
