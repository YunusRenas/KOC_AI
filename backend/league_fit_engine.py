from player_profile_engine import oyuncu_degerlerini_getir
from utils import normalize_text


LEAGUE_PROFILES = {
    "Premier League": {
        "description": "Yüksek tempo, fiziksel güç, pres ve atletizm isteyen lig.",
        "weights": {
            "pace": 0.18,
            "acceleration": 0.15,
            "stamina": 0.18,
            "strength": 0.18,
            "decision_making": 0.15,
            "pressing": 0.16
        }
    },
    "La Liga": {
        "description": "Teknik kalite, pas oyunu, karar verme ve top kontrolü isteyen lig.",
        "weights": {
            "technique": 0.22,
            "passing": 0.20,
            "vision": 0.18,
            "first_touch": 0.18,
            "decision_making": 0.15,
            "dribbling": 0.07
        }
    },
    "Serie A": {
        "description": "Taktik disiplin, pozisyon alma, karar verme ve fiziksel denge isteyen lig.",
        "weights": {
            "positioning": 0.20,
            "decision_making": 0.20,
            "technique": 0.15,
            "strength": 0.15,
            "pressing": 0.15,
            "stamina": 0.15
        }
    },
    "Bundesliga": {
        "description": "Tempo, geçiş oyunu, pres ve atletizm isteyen lig.",
        "weights": {
            "pace": 0.18,
            "acceleration": 0.18,
            "stamina": 0.18,
            "pressing": 0.18,
            "decision_making": 0.15,
            "dribbling": 0.13
        }
    },
    "Super Lig": {
        "description": "Fiziksel temas, teknik kalite ve değişken oyun temposuna uyum isteyen lig.",
        "weights": {
            "strength": 0.18,
            "stamina": 0.16,
            "technique": 0.18,
            "passing": 0.16,
            "decision_making": 0.16,
            "pressing": 0.16
        }
    }
}


LEAGUE_ALIASES = {
    "premier league": "Premier League",
    "premier lig": "Premier League",
    "la liga": "La Liga",
    "laliga": "La Liga",
    "serie a": "Serie A",
    "seriea": "Serie A",
    "bundesliga": "Bundesliga",
    "super lig": "Super Lig",
    "süper lig": "Super Lig",
    "superlig": "Super Lig",
    "süperlig": "Super Lig"
}


def lig_uyumu_hesapla(player_id, lig_adi):
    temiz_lig_adi = normalize_text(lig_adi)
    gercek_lig_adi = LEAGUE_ALIASES.get(temiz_lig_adi)

    if gercek_lig_adi is None:
        return None

    oyuncu = oyuncu_degerlerini_getir(player_id)
    lig = LEAGUE_PROFILES[gercek_lig_adi]

    puan = 0
    guclu_yonler = []
    riskler = []

    for ozellik, agirlik in lig["weights"].items():
        deger = oyuncu.get(ozellik, 0)
        puan += deger * agirlik

        if deger >= 80:
            guclu_yonler.append(f"{ozellik} lig gereksinimi için güçlü.")
        elif deger < 65:
            riskler.append(f"{ozellik} lig seviyesi için risk oluşturabilir.")

    puan = round(max(0, min(100, puan)), 2)

    if puan >= 85:
        yorum = "Bu lige çok yüksek uyum gösterebilir."
    elif puan >= 75:
        yorum = "Bu lige iyi uyum gösterebilir."
    elif puan >= 65:
        yorum = "Bu lige orta seviyede uyum gösterebilir, takip gerekir."
    else:
        yorum = "Bu lige uyum riski yüksek görünüyor."

    if len(guclu_yonler) == 0:
        guclu_yonler.append("Belirgin güçlü lig uyumu için daha fazla veri gerekli.")

    if len(riskler) == 0:
        riskler.append("Belirgin büyük lig uyum riski görünmüyor.")

    return {
        "league_name": gercek_lig_adi,
        "description": lig["description"],
        "fit_score": puan,
        "comment": yorum,
        "strengths": guclu_yonler,
        "risks": riskler
    }