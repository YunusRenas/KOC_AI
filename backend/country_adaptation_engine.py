from db import get_connection
from player_profile_engine import oyuncu_degerlerini_getir
from utils import normalize_text


COUNTRY_PROFILES = {
    "Turkey": {
        "aliases": ["turkey", "turkiye", "türkiye"],
        "language": "Turkish",
        "football_intensity": 75,
        "physicality": 78,
        "media_pressure": 85,
        "fan_pressure": 90,
        "adaptation_difficulty": 75
    },
    "Spain": {
        "aliases": ["spain", "ispanya", "españa"],
        "language": "Spanish",
        "football_intensity": 82,
        "physicality": 70,
        "media_pressure": 78,
        "fan_pressure": 76,
        "adaptation_difficulty": 65
    },
    "Italy": {
        "aliases": ["italy", "italya"],
        "language": "Italian",
        "football_intensity": 80,
        "physicality": 76,
        "media_pressure": 82,
        "fan_pressure": 80,
        "adaptation_difficulty": 70
    },
    "England": {
        "aliases": ["england", "ingiltere", "premier league"],
        "language": "English",
        "football_intensity": 92,
        "physicality": 90,
        "media_pressure": 95,
        "fan_pressure": 88,
        "adaptation_difficulty": 85
    }
}


def ulke_profili_bul(ulke_adi):
    temiz = normalize_text(ulke_adi)

    for country_name, bilgi in COUNTRY_PROFILES.items():
        for alias in bilgi["aliases"]:
            if normalize_text(alias) == temiz:
                return country_name, bilgi

    return None, None


def ulke_adaptasyon_riski_hesapla(player_id, hedef_ulke):
    oyuncu = oyuncu_degerlerini_getir(player_id)
    ulke_adi, ulke = ulke_profili_bul(hedef_ulke)

    if ulke is None:
        return None

    mentalite = oyuncu.get("mentality", 50)
    karar = oyuncu.get("decision_making", 50)
    dayanıklılık = oyuncu.get("stamina", 50)
    guc = oyuncu.get("strength", 50)
    liderlik = oyuncu.get("leadership", 50)

    mental_uyum = (mentalite + karar + liderlik) / 3
    fizik_uyum = (dayanıklılık + guc) / 2

    baski_riski = (ulke["media_pressure"] + ulke["fan_pressure"]) / 2
    fizik_riski = max(0, ulke["physicality"] - fizik_uyum)
    mental_risk = max(0, baski_riski - mental_uyum)

    toplam_risk = (
        ulke["adaptation_difficulty"] * 0.35 +
        fizik_riski * 0.25 +
        mental_risk * 0.25 +
        (100 - mental_uyum) * 0.15
    )

    toplam_risk = round(max(0, min(100, toplam_risk)), 2)

    if toplam_risk <= 30:
        yorum = "Düşük adaptasyon riski."
    elif toplam_risk <= 55:
        yorum = "Orta seviye adaptasyon riski."
    elif toplam_risk <= 75:
        yorum = "Yüksek adaptasyon riski."
    else:
        yorum = "Çok yüksek adaptasyon riski."

    riskler = []
    olumlu_noktalar = []

    if fizik_riski > 15:
        riskler.append("Hedef ülkenin fiziksel futbol yapısına uyum riski var.")
    else:
        olumlu_noktalar.append("Fiziksel uyum açısından ciddi risk görünmüyor.")

    if mental_risk > 15:
        riskler.append("Medya ve taraftar baskısına adaptasyon takip edilmeli.")
    else:
        olumlu_noktalar.append("Mental uyum ve baskı yönetimi kabul edilebilir seviyede.")

    if ulke["adaptation_difficulty"] >= 80:
        riskler.append("Hedef ülkeye genel adaptasyon zorluğu yüksek.")

    if len(riskler) == 0:
        riskler.append("Belirgin büyük adaptasyon riski görünmüyor.")

    return {
        "country": ulke_adi,
        "risk_score": toplam_risk,
        "comment": yorum,
        "risks": riskler,
        "positives": olumlu_noktalar
    }