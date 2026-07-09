from db import get_connection
from utils import normalize_text


TEAM_PROFILES = {
    "liverpool": {
        "display_name": "Liverpool",
        "style": "gegenpress / hızlı hücum / yüksek tempo",
        "description": "Yüksek tempo, önde baskı, hızlı geçiş ve hücum üretimi isteyen takım profili.",
        "needs": {
            "xg_90": 0.30,
            "xa_90": 0.12,
            "goal_contribution_90": 0.35,
            "minutes": 1200
        },
        "keywords": [
            "liverpool",
            "lfc"
        ]
    },
    "manchester city": {
        "display_name": "Manchester City",
        "style": "possession / positional play / teknik oyun",
        "description": "Topa sahip olma, pas kalitesi, pozisyon oyunu ve karar verme isteyen takım profili.",
        "needs": {
            "xg_90": 0.22,
            "xa_90": 0.16,
            "goal_contribution_90": 0.30,
            "minutes": 1200
        },
        "keywords": [
            "manchester city",
            "man city",
            "city"
        ]
    },
    "arsenal": {
        "display_name": "Arsenal",
        "style": "yüksek tempo / positional play / genç ve dinamik yapı",
        "description": "Topla kalite, pres gücü, hareketlilik ve çok yönlü hücum katkısı isteyen takım profili.",
        "needs": {
            "xg_90": 0.25,
            "xa_90": 0.14,
            "goal_contribution_90": 0.32,
            "minutes": 1000
        },
        "keywords": [
            "arsenal"
        ]
    },
    "chelsea": {
        "display_name": "Chelsea",
        "style": "dinamik hücum / geçiş oyunu / bireysel kalite",
        "description": "Genç, atletik, yaratıcı ve yüksek potansiyelli oyunculara uygun takım profili.",
        "needs": {
            "xg_90": 0.22,
            "xa_90": 0.12,
            "goal_contribution_90": 0.28,
            "minutes": 900
        },
        "keywords": [
            "chelsea"
        ]
    },
    "tottenham": {
        "display_name": "Tottenham",
        "style": "tempo / geçiş hücumu / önde baskı",
        "description": "Hızlı hücum, pres, geniş alan koşuları ve skor katkısı isteyen takım profili.",
        "needs": {
            "xg_90": 0.25,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30,
            "minutes": 900
        },
        "keywords": [
            "tottenham",
            "spurs"
        ]
    },
    "newcastle united": {
        "display_name": "Newcastle United",
        "style": "fiziksel tempo / pres / direkt oyun",
        "description": "Fiziksel mücadele, tempo, pres ve direkt hücum katkısı isteyen takım profili.",
        "needs": {
            "xg_90": 0.25,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30,
            "minutes": 1000
        },
        "keywords": [
            "newcastle",
            "newcastle united"
        ]
    },
    "aston villa": {
        "display_name": "Aston Villa",
        "style": "organize hücum / geçiş oyunu / disiplin",
        "description": "Organize hücum, geçiş oyunu ve takım disiplinine uygun oyuncular isteyen profil.",
        "needs": {
            "xg_90": 0.22,
            "xa_90": 0.11,
            "goal_contribution_90": 0.28,
            "minutes": 900
        },
        "keywords": [
            "aston villa",
            "villa"
        ]
    },
    "brighton": {
        "display_name": "Brighton",
        "style": "pas oyunu / gelişim / veri odaklı oyuncu profili",
        "description": "Topla sakinlik, teknik kalite, gelişim potansiyeli ve oyun zekası isteyen takım profili.",
        "needs": {
            "xg_90": 0.18,
            "xa_90": 0.12,
            "goal_contribution_90": 0.24,
            "minutes": 700
        },
        "keywords": [
            "brighton"
        ]
    },
    "fenerbahce": {
        "display_name": "Fenerbahçe",
        "style": "dominant oyun / hücum baskısı / skor beklentisi",
        "description": "Topa sahip olma, baskılı oyun ve yüksek skor katkısı bekleyen takım profili.",
        "needs": {
            "xg_90": 0.25,
            "xa_90": 0.12,
            "goal_contribution_90": 0.32,
            "minutes": 900
        },
        "keywords": [
            "fenerbahce",
            "fenerbahçe"
        ]
    },
    "galatasaray": {
        "display_name": "Galatasaray",
        "style": "dominant hücum / baskı / kalite beklentisi",
        "description": "Büyük takım baskısını kaldırabilecek, skor katkısı ve kalite sunabilecek oyuncu profili.",
        "needs": {
            "xg_90": 0.25,
            "xa_90": 0.12,
            "goal_contribution_90": 0.32,
            "minutes": 900
        },
        "keywords": [
            "galatasaray"
        ]
    },
    "besiktas": {
        "display_name": "Beşiktaş",
        "style": "tempo / mücadele / hücum katkısı",
        "description": "Tempo, mücadele gücü, taraftar baskısı ve skor katkısı isteyen takım profili.",
        "needs": {
            "xg_90": 0.22,
            "xa_90": 0.10,
            "goal_contribution_90": 0.28,
            "minutes": 900
        },
        "keywords": [
            "besiktas",
            "beşiktaş"
        ]
    },
    "goztepe": {
        "display_name": "Göztepe",
        "style": "tempo / fiziksel mücadele / geçiş oyunu",
        "description": "Fiziksel mücadele, geçiş oyunu, tempo ve saha içi disiplin isteyen takım profili.",
        "needs": {
            "xg_90": 0.18,
            "xa_90": 0.08,
            "goal_contribution_90": 0.22,
            "minutes": 700
        },
        "keywords": [
            "goztepe",
            "göztepe"
        ]
    }
}


def takim_profili_bul(takim_adi):
    aranan = normalize_text(takim_adi)

    for _, profil in TEAM_PROFILES.items():
        for keyword in profil["keywords"]:
            if normalize_text(keyword) == aranan:
                return profil

    for _, profil in TEAM_PROFILES.items():
        for keyword in profil["keywords"]:
            if normalize_text(keyword) in aranan or aranan in normalize_text(keyword):
                return profil

    return None


def per90(deger, dakika):
    if dakika is None or dakika <= 0:
        return 0

    return float(deger or 0) / dakika * 90


def oyuncu_istatistiklerini_getir(player_id):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                ps.season,
                ps.competition,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.xg,
                ps.xa
            FROM player_stats ps
            WHERE ps.player_id = %s
            ORDER BY
                CASE
                    WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                    ELSE 1
                END,
                ps.minutes_played DESC
            LIMIT 1;
            """,
            (player_id,)
        )

        sonuc = cursor.fetchone()
        cursor.close()

        if sonuc is None:
            return None

        season, competition, minutes, goals, assists, xg, xa = sonuc

        minutes = minutes or 0
        goals = goals or 0
        assists = assists or 0
        xg = float(xg or 0)
        xa = float(xa or 0)

        return {
            "season": season,
            "competition": competition,
            "minutes": minutes,
            "goals": goals,
            "assists": assists,
            "xg": xg,
            "xa": xa,
            "goals_90": per90(goals, minutes),
            "assists_90": per90(assists, minutes),
            "xg_90": per90(xg, minutes),
            "xa_90": per90(xa, minutes),
            "goal_contribution_90": per90(goals + assists, minutes)
        }

    except Exception as e:
        print("Oyuncu istatistikleri alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


def takim_uyumunu_hesapla(player_id, takim_adi):
    profil = takim_profili_bul(takim_adi)

    if profil is None:
        return None

    istatistik = oyuncu_istatistiklerini_getir(player_id)

    if istatistik is None:
        return {
            "takim_adi": profil["display_name"],
            "takim_stili": profil["style"],
            "description": profil["description"],
            "uyum_puani": 35,
            "sonuc": "Oyuncu için yeterli istatistik bulunamadı.",
            "guclu_nedenler": [],
            "bonuslar": [],
            "riskler": [
                "Oyuncunun maç, dakika veya xG/xA verisi bulunamadı."
            ]
        }

    needs = profil["needs"]

    puan = 40
    guclu_nedenler = []
    bonuslar = []
    riskler = []

    # Dakika güvenilirliği
    if istatistik["minutes"] >= needs["minutes"]:
        puan += 12
        guclu_nedenler.append(
            f"Oyuncu yeterli süre almış: {istatistik['minutes']} dakika."
        )
    else:
        puan -= 6
        riskler.append(
            f"Oyuncunun süre örneklemi düşük olabilir: {istatistik['minutes']} dakika."
        )

    # Gol tehdidi
    if istatistik["xg_90"] >= needs["xg_90"]:
        puan += 15
        guclu_nedenler.append(
            f"xG/90 değeri takım ihtiyacına uygun: {round(istatistik['xg_90'], 2)}."
        )
    elif istatistik["xg_90"] >= needs["xg_90"] * 0.70:
        puan += 7
        bonuslar.append(
            f"xG/90 seviyesi kabul edilebilir: {round(istatistik['xg_90'], 2)}."
        )
    else:
        puan -= 8
        riskler.append(
            f"xG/90 değeri takım ihtiyacının altında: {round(istatistik['xg_90'], 2)}."
        )

    # Yaratıcılık
    if istatistik["xa_90"] >= needs["xa_90"]:
        puan += 15
        guclu_nedenler.append(
            f"xA/90 değeri takımın yaratıcılık ihtiyacına uygun: {round(istatistik['xa_90'], 2)}."
        )
    elif istatistik["xa_90"] >= needs["xa_90"] * 0.70:
        puan += 7
        bonuslar.append(
            f"xA/90 seviyesi kabul edilebilir: {round(istatistik['xa_90'], 2)}."
        )
    else:
        puan -= 6
        riskler.append(
            f"xA/90 değeri takım ihtiyacının altında: {round(istatistik['xa_90'], 2)}."
        )

    # Gol + asist katkısı
    if istatistik["goal_contribution_90"] >= needs["goal_contribution_90"]:
        puan += 15
        guclu_nedenler.append(
            f"Gol katkısı/90 güçlü: {round(istatistik['goal_contribution_90'], 2)}."
        )
    elif istatistik["goal_contribution_90"] >= needs["goal_contribution_90"] * 0.70:
        puan += 7
        bonuslar.append(
            f"Gol katkısı/90 kabul edilebilir: {round(istatistik['goal_contribution_90'], 2)}."
        )
    else:
        puan -= 8
        riskler.append(
            f"Gol katkısı/90 düşük kalıyor: {round(istatistik['goal_contribution_90'], 2)}."
        )

    # Takıma özel yorumlar
    style_normalized = normalize_text(profil["style"])

    if "gegenpress" in style_normalized or "tempo" in style_normalized:
        if istatistik["minutes"] >= 2500:
            bonuslar.append(
                "Yüksek dakika yükü, tempo isteyen sistemler için olumlu dayanıklılık sinyali verir."
            )
            puan += 4

    if "possession" in style_normalized or "pas" in style_normalized:
        if istatistik["xa_90"] >= 0.18:
            bonuslar.append(
                "Yaratıcılık verisi, topa sahip olma oyununda değerli olabilir."
            )
            puan += 4

    if puan > 100:
        puan = 100

    if puan < 0:
        puan = 0

    puan = round(puan, 2)

    if puan >= 85:
        sonuc = "Takım oyun stiline çok yüksek uyum gösteriyor."
    elif puan >= 75:
        sonuc = "Takım oyun stiline güçlü uyum gösteriyor."
    elif puan >= 65:
        sonuc = "Takım oyun stiline orta-iyi seviyede uyum gösteriyor."
    elif puan >= 50:
        sonuc = "Takım oyun stiline sınırlı ama izlenebilir uyum gösteriyor."
    else:
        sonuc = "Takım oyun stiline uyumu düşük görünüyor."

    return {
        "takim_adi": profil["display_name"],
        "takim_stili": profil["style"],
        "description": profil["description"],
        "uyum_puani": puan,
        "sonuc": sonuc,
        "guclu_nedenler": guclu_nedenler,
        "bonuslar": bonuslar,
        "riskler": riskler
    }