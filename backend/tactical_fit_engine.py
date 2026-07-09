from db import get_connection
from utils import normalize_text


TACTICAL_PROFILES = {
    "gegenpress": {
        "display_name": "gegenpress",
        "description": "Yüksek pres, tempo, hızlı reaksiyon ve hücum sürekliliği isteyen yoğun oyun sistemi.",
        "needs": {
            "minutes": 1200,
            "xg_90": 0.22,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30
        },
        "keywords": [
            "gegenpress",
            "gegen press",
            "gegenpressing",
            "high press",
            "yüksek pres",
            "yuksek pres"
        ]
    },
    "4-3-3 possession": {
        "display_name": "4-3-3 possession",
        "description": "Topa sahip olma, pas kalitesi, pozisyon oyunu ve hücum sürekliliği isteyen sistem.",
        "needs": {
            "minutes": 1000,
            "xg_90": 0.18,
            "xa_90": 0.14,
            "goal_contribution_90": 0.25
        },
        "keywords": [
            "4-3-3 possession",
            "433 possession",
            "possession",
            "possession play",
            "topa sahip olma",
            "pas oyunu"
        ]
    },
    "counter attack": {
        "display_name": "counter attack",
        "description": "Hızlı geçiş, direkt hücum, geniş alan koşuları ve skor katkısı isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.24,
            "xa_90": 0.08,
            "goal_contribution_90": 0.30
        },
        "keywords": [
            "counter attack",
            "counter",
            "transition",
            "geçiş oyunu",
            "gecis oyunu",
            "kontra",
            "kontra atak"
        ]
    },
    "low block": {
        "display_name": "low block",
        "description": "Savunma disiplini, dar alan oyunu, fiziksel mücadele ve geçiş fırsatlarını değerlendirme isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.12,
            "xa_90": 0.06,
            "goal_contribution_90": 0.18
        },
        "keywords": [
            "low block",
            "deep block",
            "defensive block",
            "alçak blok",
            "alcak blok",
            "savunma bloğu",
            "savunma blogu"
        ]
    },
    "wing play": {
        "display_name": "wing play",
        "description": "Kanat genişliği, bire bir tehdit, orta/asist üretimi ve çizgi/yarı alan katkısı isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.18,
            "xa_90": 0.16,
            "goal_contribution_90": 0.28
        },
        "keywords": [
            "wing play",
            "wing",
            "wide play",
            "kanat oyunu",
            "kanat",
            "çizgi oyunu",
            "cizgi oyunu"
        ]
    }
}


def per90(deger, dakika):
    if dakika is None or dakika <= 0:
        return 0

    return float(deger or 0) / dakika * 90


def taktik_profili_bul(taktik_adi):
    aranan = normalize_text(taktik_adi)

    for _, profil in TACTICAL_PROFILES.items():
        for keyword in profil["keywords"]:
            if normalize_text(keyword) == aranan:
                return profil

    for _, profil in TACTICAL_PROFILES.items():
        for keyword in profil["keywords"]:
            temiz_keyword = normalize_text(keyword)

            if temiz_keyword in aranan or aranan in temiz_keyword:
                return profil

    return None


def oyuncu_taktik_verisi_getir(player_id):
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
        print("Taktik uyum verisi alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


def taktik_yorumu_olustur(puan):
    if puan >= 85:
        return "Bu taktik sistem için çok güçlü uyum gösteriyor."
    elif puan >= 75:
        return "Bu taktik sistem için güçlü uyum gösteriyor."
    elif puan >= 65:
        return "Bu taktik sistem için orta-iyi seviyede uyum gösteriyor."
    elif puan >= 50:
        return "Bu taktik sistem için izlenebilir seviyede uyum gösteriyor."
    else:
        return "Bu taktik sistem için uyum düşük görünüyor."


def taktik_uyum_hesapla(player_id, taktik_adi):
    profil = taktik_profili_bul(taktik_adi)

    if profil is None:
        return None

    veri = oyuncu_taktik_verisi_getir(player_id)

    if veri is None:
        return {
            "taktik": profil["display_name"],
            "description": profil["description"],
            "fit_score": 35,
            "comment": "Oyuncu için yeterli maç ve performans verisi bulunamadı.",
            "strengths": [],
            "weaknesses": [
                "Oyuncunun sezon, dakika, gol, asist veya xG/xA verisi eksik."
            ]
        }

    needs = profil["needs"]

    puan = 40
    strengths = []
    weaknesses = []

    # Dakika güvenilirliği
    if veri["minutes"] >= needs["minutes"]:
        puan += 15
        strengths.append(
            f"Yeterli süre almış: {veri['minutes']} dakika."
        )
    elif veri["minutes"] >= needs["minutes"] * 0.60:
        puan += 7
        strengths.append(
            f"Dakika örneklemi orta seviyede: {veri['minutes']} dakika."
        )
    else:
        puan -= 8
        weaknesses.append(
            f"Dakika örneklemi düşük: {veri['minutes']} dakika."
        )

    # xG / 90
    if veri["xg_90"] >= needs["xg_90"]:
        puan += 15
        strengths.append(
            f"xG/90 taktik ihtiyaca uygun: {round(veri['xg_90'], 2)}."
        )
    elif veri["xg_90"] >= needs["xg_90"] * 0.70:
        puan += 7
        strengths.append(
            f"xG/90 kabul edilebilir seviyede: {round(veri['xg_90'], 2)}."
        )
    else:
        puan -= 7
        weaknesses.append(
            f"xG/90 taktik ihtiyacın altında: {round(veri['xg_90'], 2)}."
        )

    # xA / 90
    if veri["xa_90"] >= needs["xa_90"]:
        puan += 15
        strengths.append(
            f"xA/90 taktik yaratıcılık ihtiyacına uygun: {round(veri['xa_90'], 2)}."
        )
    elif veri["xa_90"] >= needs["xa_90"] * 0.70:
        puan += 7
        strengths.append(
            f"xA/90 kabul edilebilir seviyede: {round(veri['xa_90'], 2)}."
        )
    else:
        puan -= 6
        weaknesses.append(
            f"xA/90 taktik ihtiyacın altında: {round(veri['xa_90'], 2)}."
        )

    # Gol + asist katkısı / 90
    if veri["goal_contribution_90"] >= needs["goal_contribution_90"]:
        puan += 20
        strengths.append(
            f"Gol katkısı/90 güçlü: {round(veri['goal_contribution_90'], 2)}."
        )
    elif veri["goal_contribution_90"] >= needs["goal_contribution_90"] * 0.70:
        puan += 10
        strengths.append(
            f"Gol katkısı/90 kabul edilebilir: {round(veri['goal_contribution_90'], 2)}."
        )
    else:
        puan -= 8
        weaknesses.append(
            f"Gol katkısı/90 düşük: {round(veri['goal_contribution_90'], 2)}."
        )

    # Taktik bazlı ekstra yorumlar
    taktik_normalized = normalize_text(profil["display_name"])

    if taktik_normalized == "gegenpress":
        if veri["minutes"] >= 2500:
            puan += 5
            strengths.append(
                "Yüksek dakika yükü, yoğun tempolu sistem için olumlu dayanıklılık sinyali verir."
            )

        if veri["goal_contribution_90"] >= 0.60:
            puan += 5
            strengths.append(
                "Yüksek skor katkısı, önde kazanılan topların hızlı hücuma dönüşmesi için değerli olabilir."
            )

    elif taktik_normalized == "4-3-3 possession":
        if veri["xa_90"] >= 0.18:
            puan += 5
            strengths.append(
                "Yaratıcılık verisi, topa sahip olma oyununda değerli olabilir."
            )

    elif taktik_normalized == "counter attack":
        if veri["xg_90"] >= 0.30:
            puan += 5
            strengths.append(
                "xG üretimi, hızlı geçişlerde bitirici tehdit sunabileceğini gösterir."
            )

    elif taktik_normalized == "wing play":
        if veri["xa_90"] >= 0.18:
            puan += 5
            strengths.append(
                "xA üretimi, kanat oyununda servis ve pozisyon hazırlama katkısı sunabilir."
            )

    elif taktik_normalized == "low block":
        if veri["goal_contribution_90"] >= 0.35:
            puan += 5
            strengths.append(
                "Sınırlı hücum fırsatlarını skor katkısına çevirebilme potansiyeli var."
            )

    if len(weaknesses) == 0:
        weaknesses.append(
            "Mevcut istatistiklere göre belirgin taktik risk görünmüyor. Yine de video analizi yapılmalı."
        )

    if puan > 100:
        puan = 100

    if puan < 0:
        puan = 0

    puan = round(puan, 2)

    return {
        "taktik": profil["display_name"],
        "description": profil["description"],
        "fit_score": puan,
        "comment": taktik_yorumu_olustur(puan),
        "strengths": strengths,
        "weaknesses": weaknesses,
        "data": veri
    }