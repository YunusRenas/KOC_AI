from db import get_connection

from scout_engine import scout_raporu_olustur
from player_profile_engine import oyuncu_rol_uyumunu_hesapla
from similar_player_engine import benzer_oyunculari_bul
from team_fit_engine import takim_uyumunu_hesapla
from potential_engine import potansiyel_hesapla
from data_confidence_engine import veri_guvenilirligi_hesapla
from transfer_risk_engine import transfer_riski_hesapla
from tactical_fit_engine import taktik_uyum_hesapla
from professional_player_report_engine import profesyonel_oyuncu_raporu_verisi_getir


# ============================================================
# GENEL YARDIMCI FONKSİYONLAR
# ============================================================

def safe_float(value, default=0):
    try:
        if value is None:
            return default
        return float(value)
    except:
        return default


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def clamp(value, min_value=0, max_value=100):
    value = safe_float(value)

    if value < min_value:
        return min_value

    if value > max_value:
        return max_value

    return value


def per90(value, minutes):
    minutes = safe_float(minutes)

    if minutes <= 0:
        return 0

    return safe_float(value) / minutes * 90


def normalize_simple(text):
    text = safe_text(text, "").lower().strip()

    replacements = {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "â": "a",
        "î": "i",
        "û": "u"
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text


def format_score(value):
    return round(safe_float(value), 2)


# ============================================================
# OYUNCU VERİSİ
# ============================================================

def oyuncu_temel_istatistiklerini_getir(player_id):
    """
    Bu fonksiyon transfer raporu için oyuncunun en güvenilir sezon verisini alır.
    Öncelik xG/xA bulunan kayıttadır.
    """

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                p.id,
                p.full_name,
                p.age,
                p.position,
                p.secondary_position,
                t.name AS team_name,
                ps.season,
                ps.competition,
                ps.appearances,
                ps.starts,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.shots,
                ps.shots_on_target,
                ps.key_passes,
                ps.successful_dribbles,
                ps.pass_accuracy,
                ps.tackles,
                ps.interceptions,
                ps.clearances,
                ps.aerial_duels_won,
                ps.xg,
                ps.xa
            FROM player_stats ps
            JOIN players p ON ps.player_id = p.id
            LEFT JOIN teams t ON p.current_team_id = t.id
            WHERE p.id = %s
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

        (
            player_id,
            full_name,
            age,
            position,
            secondary_position,
            team_name,
            season,
            competition,
            appearances,
            starts,
            minutes,
            goals,
            assists,
            shots,
            shots_on_target,
            key_passes,
            successful_dribbles,
            pass_accuracy,
            tackles,
            interceptions,
            clearances,
            aerial_duels_won,
            xg,
            xa
        ) = sonuc

        minutes = safe_float(minutes)
        goals = safe_float(goals)
        assists = safe_float(assists)
        xg = safe_float(xg)
        xa = safe_float(xa)

        return {
            "id": player_id,
            "full_name": safe_text(full_name),
            "age": safe_int(age, 0),
            "position": safe_text(position, "Unknown"),
            "secondary_position": safe_text(secondary_position, "None"),
            "team_name": safe_text(team_name, "Bilinmiyor"),
            "season": safe_text(season, "Bilinmiyor"),
            "competition": safe_text(competition, "Bilinmiyor"),
            "appearances": safe_int(appearances, 0),
            "starts": safe_int(starts, 0),
            "minutes": minutes,
            "goals": goals,
            "assists": assists,
            "shots": safe_float(shots),
            "shots_on_target": safe_float(shots_on_target),
            "key_passes": safe_float(key_passes),
            "successful_dribbles": safe_float(successful_dribbles),
            "pass_accuracy": safe_float(pass_accuracy),
            "tackles": safe_float(tackles),
            "interceptions": safe_float(interceptions),
            "clearances": safe_float(clearances),
            "aerial_duels_won": safe_float(aerial_duels_won),
            "xg": xg,
            "xa": xa,
            "goals_90": per90(goals, minutes),
            "assists_90": per90(assists, minutes),
            "xg_90": per90(xg, minutes),
            "xa_90": per90(xa, minutes),
            "goal_contribution_90": per90(goals + assists, minutes),
            "shots_90": per90(shots, minutes),
            "shots_on_target_90": per90(shots_on_target, minutes),
            "key_passes_90": per90(key_passes, minutes),
            "successful_dribbles_90": per90(successful_dribbles, minutes),
            "tackles_90": per90(tackles, minutes),
            "interceptions_90": per90(interceptions, minutes)
        }

    except Exception as e:
        print("Transfer raporu oyuncu verisi alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


def pozisyon_grubu_belirle(oyuncu, veri):
    """
    Bazı veri kaynaklarında Salah gibi oyuncular MF görünebiliyor.
    Bu yüzden sadece pozisyona değil, performans profiline de bakıyoruz.
    """

    position = normalize_simple(oyuncu.get("position", ""))
    secondary = normalize_simple(oyuncu.get("secondary_position", ""))

    combined = position + " " + secondary

    if veri:
        gc90 = safe_float(veri.get("goal_contribution_90"))
        xg90 = safe_float(veri.get("xg_90"))
        xa90 = safe_float(veri.get("xa_90"))

        if gc90 >= 0.45 or xg90 >= 0.25:
            return "attacker"

        if xa90 >= 0.18:
            return "creative"

    if "gk" in combined or "goalkeeper" in combined or "kaleci" in combined:
        return "goalkeeper"

    if "df" in combined or "cb" in combined or "rb" in combined or "lb" in combined:
        return "defender"

    if "fw" in combined or "st" in combined or "wing" in combined or "forvet" in combined:
        return "attacker"

    if "mf" in combined or "cm" in combined or "am" in combined or "dm" in combined:
        return "midfielder"

    return "unknown"


def pozisyon_grubu_turkce(position_group):
    mapping = {
        "attacker": "Hücum Oyuncusu",
        "creative": "Yaratıcı Hücum / Oyun Kurucu",
        "midfielder": "Orta Saha",
        "defender": "Savunmacı",
        "goalkeeper": "Kaleci",
        "unknown": "Bilinmeyen Profil"
    }

    return mapping.get(position_group, "Bilinmeyen Profil")


# ============================================================
# BEKLENEN PERFORMANS / xG-xA
# ============================================================

def beklenen_performans_verisi_getir(player_name, season="2024/2025", competition="EPL"):
    try:
        return profesyonel_oyuncu_raporu_verisi_getir(
            player_name,
            season,
            competition
        )
    except Exception as e:
        print("Beklenen performans verisi alınırken hata oluştu:")
        print(repr(e))
        return None


def beklenen_performans_skoru_hesapla(
    player_name,
    season="2024/2025",
    competition="EPL",
    position_group="unknown"
):
    expected_data = beklenen_performans_verisi_getir(
        player_name,
        season,
        competition
    )

    if expected_data is None:
        return None

    minutes = safe_float(expected_data.get("minutes"))
    xg_90 = safe_float(expected_data.get("xg_90"))
    xa_90 = safe_float(expected_data.get("xa_90"))
    goal_contribution_90 = safe_float(expected_data.get("goal_contribution_90"))
    goal_minus_xg = safe_float(expected_data.get("goal_minus_xg"))
    assist_minus_xa = safe_float(expected_data.get("assist_minus_xa"))

    skor = 50

    # Dakika güvenilirliği
    if minutes >= 2500:
        skor += 10
    elif minutes >= 1500:
        skor += 7
    elif minutes >= 700:
        skor += 3
    else:
        skor -= 8

    # Pozisyon grubuna göre adil değerlendirme
    if position_group in ["attacker", "creative"]:
        if xg_90 >= 0.55:
            skor += 15
        elif xg_90 >= 0.35:
            skor += 10
        elif xg_90 >= 0.18:
            skor += 5
        else:
            skor -= 3

        if xa_90 >= 0.30:
            skor += 15
        elif xa_90 >= 0.18:
            skor += 10
        elif xa_90 >= 0.10:
            skor += 5

        if goal_contribution_90 >= 0.75:
            skor += 15
        elif goal_contribution_90 >= 0.45:
            skor += 10
        elif goal_contribution_90 >= 0.20:
            skor += 5

    elif position_group == "midfielder":
        if xa_90 >= 0.20:
            skor += 15
        elif xa_90 >= 0.12:
            skor += 10
        elif xa_90 >= 0.06:
            skor += 5

        if goal_contribution_90 >= 0.35:
            skor += 12
        elif goal_contribution_90 >= 0.18:
            skor += 7

        if xg_90 >= 0.18:
            skor += 8

    elif position_group in ["defender", "goalkeeper"]:
        # Savunmacı ve kaleci xG/xA üzerinden haksız cezalandırılmasın
        skor += 5

        if minutes >= 1800:
            skor += 10

        if goal_contribution_90 >= 0.10:
            skor += 5

    else:
        if goal_contribution_90 >= 0.45:
            skor += 10
        elif goal_contribution_90 >= 0.20:
            skor += 5

    # Sürdürülebilirlik kontrolleri
    if position_group in ["attacker", "creative", "midfielder"]:
        if goal_minus_xg >= 8:
            skor -= 5
        elif goal_minus_xg >= 5:
            skor -= 2

        if goal_minus_xg <= -6:
            skor -= 8
        elif goal_minus_xg <= -3:
            skor -= 4

        if assist_minus_xa <= -6:
            skor -= 2

    return round(clamp(skor), 2)


def beklenen_performans_bolumu_olustur(
    player_name,
    season="2024/2025",
    competition="EPL",
    position_group="unknown"
):
    expected_data = beklenen_performans_verisi_getir(
        player_name,
        season,
        competition
    )

    bolum = """
========================================
5. BEKLENEN PERFORMANS / xG-xA ANALİZİ
========================================
"""

    if expected_data is None:
        bolum += """
Bu oyuncu için xG/xA verisi bulunamadı.
Not: Oyuncu Understat verisinde olmayabilir veya lig/sezon bilgisi farklı olabilir.
"""
        return bolum

    data_note = expected_data.get(
        "data_note",
        "Veri notu bulunamadı."
    )

    bolum += f"""
Kullanılan Veri Sezonu: {expected_data['season']}
Kullanılan Veri Ligi: {expected_data['competition']}
Veri Notu: {data_note}

Pozisyon Grubu: {pozisyon_grubu_turkce(position_group)}

Veri Takımı: {expected_data['team']}
Maç: {expected_data['appearances']}
Dakika: {expected_data['minutes']}
Gol: {expected_data['goals']}
Asist: {expected_data['assists']}

xG: {round(expected_data['xg'], 2)}
xA: {round(expected_data['xa'], 2)}
Gol / 90: {round(expected_data['goals_90'], 2)}
Asist / 90: {round(expected_data['assists_90'], 2)}
xG / 90: {round(expected_data['xg_90'], 2)}
xA / 90: {round(expected_data['xa_90'], 2)}
Gol Katkısı / 90: {round(expected_data['goal_contribution_90'], 2)}

Gol - xG Farkı: {round(expected_data['goal_minus_xg'], 2)}
Asist - xA Farkı: {round(expected_data['assist_minus_xa'], 2)}

Profil:
{expected_data['profile']}
"""

    if position_group in ["defender", "goalkeeper"]:
        bolum += """
Pozisyon Yorumu:
Bu oyuncu savunma/kaleci profiline yakın değerlendirildiği için xG/xA verisi tek başına ana karar kriteri değildir.
"""
    else:
        if expected_data["goal_minus_xg"] >= 5:
            bolum += "\nBitiricilik Yorumu: Oyuncu xG değerinin belirgin üstünde gol atmış. Sürdürülebilirlik ayrıca kontrol edilmeli.\n"
        elif expected_data["goal_minus_xg"] <= -5:
            bolum += "\nBitiricilik Yorumu: Oyuncu xG değerinin belirgin altında kalmış. Pozisyona giriyor fakat bitiricilikte sorun olabilir.\n"
        else:
            bolum += "\nBitiricilik Yorumu: Oyuncunun gol üretimi xG değerine yakın görünüyor.\n"

        if expected_data["assist_minus_xa"] >= 4:
            bolum += "Yaratıcılık Yorumu: Asist sayısı xA değerinin üstünde. Takım arkadaşları fırsatları iyi bitirmiş olabilir.\n"
        elif expected_data["assist_minus_xa"] <= -4:
            bolum += "Yaratıcılık Yorumu: Oyuncu pozisyon hazırlıyor fakat bu üretim asist sayısına tam yansımamış.\n"
        else:
            bolum += "Yaratıcılık Yorumu: Asist ve xA dengesi normal seviyede görünüyor.\n"

    return bolum


# ============================================================
# TAKIM UYUMU FALLBACK
# ============================================================

TEAM_FALLBACK_PROFILES = {
    "liverpool": {
        "display_name": "Liverpool",
        "style": "gegenpress / yüksek tempo / hızlı hücum",
        "description": "Yüksek pres, tempo, geçiş hücumu ve skor katkısı isteyen takım profili.",
        "needs": {
            "minutes": 1200,
            "xg_90": 0.25,
            "xa_90": 0.10,
            "goal_contribution_90": 0.35
        },
        "aliases": ["liverpool", "lfc"]
    },
    "manchester city": {
        "display_name": "Manchester City",
        "style": "possession / pozisyon oyunu / teknik kalite",
        "description": "Topa sahip olma, yaratıcılık, pas kalitesi ve karar verme isteyen takım profili.",
        "needs": {
            "minutes": 1200,
            "xg_90": 0.18,
            "xa_90": 0.16,
            "goal_contribution_90": 0.30
        },
        "aliases": ["manchester city", "man city", "city"]
    },
    "arsenal": {
        "display_name": "Arsenal",
        "style": "yüksek tempo / positional play / dinamik hücum",
        "description": "Topla kalite, tempo, baskı ve çok yönlü hücum katkısı isteyen takım profili.",
        "needs": {
            "minutes": 1000,
            "xg_90": 0.22,
            "xa_90": 0.12,
            "goal_contribution_90": 0.30
        },
        "aliases": ["arsenal"]
    },
    "chelsea": {
        "display_name": "Chelsea",
        "style": "dinamik hücum / geçiş oyunu / bireysel kalite",
        "description": "Atletizm, skor tehdidi ve yaratıcı aksiyon isteyen takım profili.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.20,
            "xa_90": 0.10,
            "goal_contribution_90": 0.28
        },
        "aliases": ["chelsea"]
    },
    "tottenham": {
        "display_name": "Tottenham",
        "style": "tempo / geçiş hücumu / önde baskı",
        "description": "Hızlı hücum, pres, geniş alan koşuları ve skor katkısı isteyen takım profili.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.22,
            "xa_90": 0.08,
            "goal_contribution_90": 0.28
        },
        "aliases": ["tottenham", "spurs"]
    },
    "fenerbahce": {
        "display_name": "Fenerbahçe",
        "style": "dominant oyun / baskılı hücum",
        "description": "Büyük takım baskısı, topa sahip olma ve skor katkısı isteyen takım profili.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.22,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30
        },
        "aliases": ["fenerbahce", "fenerbahçe"]
    },
    "galatasaray": {
        "display_name": "Galatasaray",
        "style": "dominant hücum / baskı / kalite beklentisi",
        "description": "Büyük takım baskısını kaldırabilecek, skor katkısı yüksek oyuncu profili.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.22,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30
        },
        "aliases": ["galatasaray"]
    },
    "besiktas": {
        "display_name": "Beşiktaş",
        "style": "tempo / mücadele / hücum katkısı",
        "description": "Tempo, mücadele gücü ve skor katkısı isteyen takım profili.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.20,
            "xa_90": 0.08,
            "goal_contribution_90": 0.26
        },
        "aliases": ["besiktas", "beşiktaş"]
    }
}


def fallback_takim_profili_bul(takim_adi):
    aranan = normalize_simple(takim_adi)

    for _, profil in TEAM_FALLBACK_PROFILES.items():
        for alias in profil["aliases"]:
            temiz_alias = normalize_simple(alias)

            if temiz_alias == aranan:
                return profil

    for _, profil in TEAM_FALLBACK_PROFILES.items():
        for alias in profil["aliases"]:
            temiz_alias = normalize_simple(alias)

            if temiz_alias in aranan or aranan in temiz_alias:
                return profil

    return None


def fallback_takim_uyumu_hesapla(takim_adi, veri):
    profil = fallback_takim_profili_bul(takim_adi)

    if profil is None:
        return None

    if veri is None:
        return {
            "takim_adi": profil["display_name"],
            "takim_stili": profil["style"],
            "description": profil["description"],
            "uyum_puani": 35,
            "sonuc": "Takım profili bulundu fakat oyuncu istatistiği yetersiz.",
            "guclu_nedenler": [],
            "bonuslar": [],
            "riskler": [
                "Oyuncunun dakika, gol, asist veya xG/xA verisi bulunamadı."
            ],
            "source": "fallback"
        }

    needs = profil["needs"]

    puan = 40
    guclu = []
    bonus = []
    riskler = []

    if veri["minutes"] >= needs["minutes"]:
        puan += 12
        guclu.append(f"Yeterli süre almış: {int(veri['minutes'])} dakika.")
    else:
        puan -= 5
        riskler.append(f"Dakika örneklemi düşük olabilir: {int(veri['minutes'])} dakika.")

    if veri["xg_90"] >= needs["xg_90"]:
        puan += 15
        guclu.append(f"xG/90 takım ihtiyacına uygun: {round(veri['xg_90'], 2)}.")
    elif veri["xg_90"] >= needs["xg_90"] * 0.70:
        puan += 7
        bonus.append(f"xG/90 kabul edilebilir seviyede: {round(veri['xg_90'], 2)}.")
    else:
        puan -= 6
        riskler.append(f"xG/90 takım ihtiyacının altında: {round(veri['xg_90'], 2)}.")

    if veri["xa_90"] >= needs["xa_90"]:
        puan += 15
        guclu.append(f"xA/90 takımın yaratıcılık ihtiyacına uygun: {round(veri['xa_90'], 2)}.")
    elif veri["xa_90"] >= needs["xa_90"] * 0.70:
        puan += 7
        bonus.append(f"xA/90 kabul edilebilir seviyede: {round(veri['xa_90'], 2)}.")
    else:
        puan -= 5
        riskler.append(f"xA/90 takım ihtiyacının altında: {round(veri['xa_90'], 2)}.")

    if veri["goal_contribution_90"] >= needs["goal_contribution_90"]:
        puan += 18
        guclu.append(f"Gol katkısı/90 güçlü: {round(veri['goal_contribution_90'], 2)}.")
    elif veri["goal_contribution_90"] >= needs["goal_contribution_90"] * 0.70:
        puan += 8
        bonus.append(f"Gol katkısı/90 kabul edilebilir: {round(veri['goal_contribution_90'], 2)}.")
    else:
        puan -= 8
        riskler.append(f"Gol katkısı/90 düşük kalıyor: {round(veri['goal_contribution_90'], 2)}.")

    if veri["minutes"] >= 2500:
        puan += 4
        bonus.append("Yüksek dakika yükü, tempolu sistemlere dayanıklılık sinyali verir.")

    puan = round(clamp(puan), 2)

    if puan >= 85:
        sonuc = "Takım oyun stiline çok yüksek uyum gösteriyor."
    elif puan >= 75:
        sonuc = "Takım oyun stiline güçlü uyum gösteriyor."
    elif puan >= 65:
        sonuc = "Takım oyun stiline orta-iyi seviyede uyum gösteriyor."
    elif puan >= 50:
        sonuc = "Takım oyun stiline izlenebilir seviyede uyum gösteriyor."
    else:
        sonuc = "Takım oyun stiline uyumu düşük görünüyor."

    return {
        "takim_adi": profil["display_name"],
        "takim_stili": profil["style"],
        "description": profil["description"],
        "uyum_puani": puan,
        "sonuc": sonuc,
        "guclu_nedenler": guclu,
        "bonuslar": bonus,
        "riskler": riskler,
        "source": "fallback"
    }


def guvenli_takim_uyumu_hesapla(player_id, takim_adi, veri):
    try:
        sonuc = takim_uyumunu_hesapla(player_id, takim_adi)

        if sonuc is not None:
            sonuc["source"] = "engine"

            # Eğer eski motor çok düşük veya boş sonuç döndürürse fallback daha mantıklı olabilir.
            if safe_float(sonuc.get("uyum_puani")) > 0:
                return sonuc

    except Exception as e:
        print("Takım uyumu motoru hata verdi, fallback kullanılacak:")
        print(repr(e))

    return fallback_takim_uyumu_hesapla(takim_adi, veri)


# ============================================================
# TAKTİK UYUMU FALLBACK
# ============================================================

TACTIC_FALLBACK_PROFILES = {
    "gegenpress": {
        "display_name": "gegenpress",
        "description": "Yüksek pres, tempo, hızlı reaksiyon ve hücum sürekliliği isteyen sistem.",
        "needs": {
            "minutes": 1200,
            "xg_90": 0.22,
            "xa_90": 0.10,
            "goal_contribution_90": 0.30
        },
        "aliases": ["gegenpress", "gegen press", "high press", "yüksek pres", "yuksek pres"]
    },
    "4-3-3 possession": {
        "display_name": "4-3-3 possession",
        "description": "Topa sahip olma, pas kalitesi, pozisyon oyunu ve hücum sürekliliği isteyen sistem.",
        "needs": {
            "minutes": 1000,
            "xg_90": 0.16,
            "xa_90": 0.14,
            "goal_contribution_90": 0.25
        },
        "aliases": ["4-3-3 possession", "433 possession", "possession", "pas oyunu", "topa sahip olma"]
    },
    "counter attack": {
        "display_name": "counter attack",
        "description": "Hızlı geçiş, direkt hücum, geniş alan koşuları ve skor katkısı isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.22,
            "xa_90": 0.08,
            "goal_contribution_90": 0.28
        },
        "aliases": ["counter attack", "counter", "transition", "kontra", "kontra atak", "gecis oyunu", "geçiş oyunu"]
    },
    "low block": {
        "display_name": "low block",
        "description": "Savunma disiplini, dar alan oyunu ve geçiş fırsatlarını değerlendirme isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.10,
            "xa_90": 0.05,
            "goal_contribution_90": 0.15
        },
        "aliases": ["low block", "deep block", "alcak blok", "alçak blok"]
    },
    "wing play": {
        "display_name": "wing play",
        "description": "Kanat genişliği, bire bir tehdit, orta/asist üretimi ve çizgi/yarı alan katkısı isteyen sistem.",
        "needs": {
            "minutes": 900,
            "xg_90": 0.16,
            "xa_90": 0.16,
            "goal_contribution_90": 0.26
        },
        "aliases": ["wing play", "wing", "kanat", "kanat oyunu", "cizgi oyunu", "çizgi oyunu"]
    }
}


def fallback_taktik_profili_bul(taktik_adi):
    aranan = normalize_simple(taktik_adi)

    for _, profil in TACTIC_FALLBACK_PROFILES.items():
        for alias in profil["aliases"]:
            temiz_alias = normalize_simple(alias)

            if temiz_alias == aranan:
                return profil

    for _, profil in TACTIC_FALLBACK_PROFILES.items():
        for alias in profil["aliases"]:
            temiz_alias = normalize_simple(alias)

            if temiz_alias in aranan or aranan in temiz_alias:
                return profil

    return None


def fallback_taktik_uyumu_hesapla(taktik_adi, veri):
    profil = fallback_taktik_profili_bul(taktik_adi)

    if profil is None:
        return None

    if veri is None:
        return {
            "taktik": profil["display_name"],
            "description": profil["description"],
            "fit_score": 35,
            "comment": "Taktik profili bulundu fakat oyuncu istatistiği yetersiz.",
            "strengths": [],
            "weaknesses": [
                "Oyuncunun dakika, gol, asist veya xG/xA verisi eksik."
            ],
            "source": "fallback"
        }

    needs = profil["needs"]

    puan = 40
    strengths = []
    weaknesses = []

    if veri["minutes"] >= needs["minutes"]:
        puan += 15
        strengths.append(f"Yeterli süre almış: {int(veri['minutes'])} dakika.")
    elif veri["minutes"] >= needs["minutes"] * 0.60:
        puan += 7
        strengths.append(f"Dakika örneklemi orta seviyede: {int(veri['minutes'])} dakika.")
    else:
        puan -= 8
        weaknesses.append(f"Dakika örneklemi düşük: {int(veri['minutes'])} dakika.")

    if veri["xg_90"] >= needs["xg_90"]:
        puan += 15
        strengths.append(f"xG/90 taktik ihtiyaca uygun: {round(veri['xg_90'], 2)}.")
    elif veri["xg_90"] >= needs["xg_90"] * 0.70:
        puan += 7
        strengths.append(f"xG/90 kabul edilebilir seviyede: {round(veri['xg_90'], 2)}.")
    else:
        puan -= 6
        weaknesses.append(f"xG/90 taktik ihtiyacın altında: {round(veri['xg_90'], 2)}.")

    if veri["xa_90"] >= needs["xa_90"]:
        puan += 15
        strengths.append(f"xA/90 taktik yaratıcılık ihtiyacına uygun: {round(veri['xa_90'], 2)}.")
    elif veri["xa_90"] >= needs["xa_90"] * 0.70:
        puan += 7
        strengths.append(f"xA/90 kabul edilebilir seviyede: {round(veri['xa_90'], 2)}.")
    else:
        puan -= 5
        weaknesses.append(f"xA/90 taktik ihtiyacın altında: {round(veri['xa_90'], 2)}.")

    if veri["goal_contribution_90"] >= needs["goal_contribution_90"]:
        puan += 20
        strengths.append(f"Gol katkısı/90 güçlü: {round(veri['goal_contribution_90'], 2)}.")
    elif veri["goal_contribution_90"] >= needs["goal_contribution_90"] * 0.70:
        puan += 10
        strengths.append(f"Gol katkısı/90 kabul edilebilir: {round(veri['goal_contribution_90'], 2)}.")
    else:
        puan -= 7
        weaknesses.append(f"Gol katkısı/90 düşük: {round(veri['goal_contribution_90'], 2)}.")

    taktik = normalize_simple(profil["display_name"])

    if taktik == "gegenpress":
        if veri["minutes"] >= 2500:
            puan += 5
            strengths.append("Yüksek dakika yükü, yoğun tempolu sistem için olumlu dayanıklılık sinyali verir.")

        if veri["goal_contribution_90"] >= 0.60:
            puan += 5
            strengths.append("Yüksek skor katkısı, önde kazanılan topların hızlı hücuma dönüşmesi için değerlidir.")

    if taktik == "wing play" and veri["xa_90"] >= 0.18:
        puan += 5
        strengths.append("xA üretimi, kanat oyununda servis ve pozisyon hazırlama katkısı sunabilir.")

    if taktik == "4-3-3 possession" and veri["xa_90"] >= 0.18:
        puan += 5
        strengths.append("Yaratıcılık verisi, topa sahip olma oyununda değerli olabilir.")

    if len(weaknesses) == 0:
        weaknesses.append("Mevcut istatistiklere göre belirgin taktik risk görünmüyor. Video analiziyle doğrulanmalı.")

    puan = round(clamp(puan), 2)

    if puan >= 85:
        comment = "Bu taktik sistem için çok güçlü uyum gösteriyor."
    elif puan >= 75:
        comment = "Bu taktik sistem için güçlü uyum gösteriyor."
    elif puan >= 65:
        comment = "Bu taktik sistem için orta-iyi seviyede uyum gösteriyor."
    elif puan >= 50:
        comment = "Bu taktik sistem için izlenebilir seviyede uyum gösteriyor."
    else:
        comment = "Bu taktik sistem için uyum düşük görünüyor."

    return {
        "taktik": profil["display_name"],
        "description": profil["description"],
        "fit_score": puan,
        "comment": comment,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "source": "fallback"
    }


def guvenli_taktik_uyum_hesapla(player_id, taktik_adi, veri):
    try:
        sonuc = taktik_uyum_hesapla(player_id, taktik_adi)

        if sonuc is not None:
            sonuc["source"] = "engine"

            if safe_float(sonuc.get("fit_score")) > 0:
                return sonuc

    except Exception as e:
        print("Taktik uyum motoru hata verdi, fallback kullanılacak:")
        print(repr(e))

    return fallback_taktik_uyumu_hesapla(taktik_adi, veri)


# ============================================================
# ROL UYUMU
# ============================================================

def guvenli_rol_uyumu_hesapla(player_id):
    try:
        roller = oyuncu_rol_uyumunu_hesapla(player_id)

        if roller is None:
            return []

        return roller

    except Exception as e:
        print("Rol uyumu motoru hata verdi:")
        print(repr(e))
        return []


def rol_ortalama_skoru(roller):
    if roller is None or len(roller) == 0:
        return None

    ilk_uc = roller[:3]

    toplam = 0

    for rol in ilk_uc:
        toplam += safe_float(rol.get("fit_score"))

    return round(toplam / len(ilk_uc), 2)


# ============================================================
# GÜVENLİ DIŞ MOTOR ÇAĞRILARI
# ============================================================

def guvenli_scout_raporu_olustur(oyuncu):
    try:
        scout = scout_raporu_olustur(oyuncu)

        if isinstance(scout, dict):
            return scout

        return {
            "rapor_metni": str(scout)
        }

    except Exception as e:
        return {
            "rapor_metni": f"Scout raporu oluşturulurken hata oluştu: {repr(e)}"
        }


def guvenli_benzer_oyunculari_bul(player_id):
    try:
        benzerler = benzer_oyunculari_bul(player_id, limit=5)

        if benzerler is None:
            return []

        return benzerler

    except Exception as e:
        print("Benzer oyuncu motoru hata verdi:")
        print(repr(e))
        return []


def guvenli_potansiyel_hesapla(player_id):
    try:
        sonuc = potansiyel_hesapla(player_id)

        if sonuc is None:
            raise Exception("Potansiyel sonucu None döndü.")

        return sonuc

    except Exception as e:
        print("Potansiyel motoru hata verdi, varsayılan değer kullanılacak:")
        print(repr(e))
        return {
            "potential_score": 50,
            "comment": "Potansiyel verisi sınırlı. Varsayılan değerlendirme kullanıldı."
        }


def guvenli_veri_guvenilirligi_hesapla(player_id, veri):
    try:
        sonuc = veri_guvenilirligi_hesapla(player_id)

        if sonuc is None:
            raise Exception("Veri güvenilirliği sonucu None döndü.")

        return sonuc

    except Exception as e:
        print("Veri güvenilirliği motoru hata verdi, fallback kullanılacak:")
        print(repr(e))

        if veri is None:
            skor = 30
            missing = ["Oyuncu için temel istatistik bulunamadı."]
        else:
            skor = 45
            missing = []

            if veri["minutes"] > 700:
                skor += 15
            else:
                missing.append("Dakika örneklemi düşük.")

            if veri["xg"] > 0 or veri["xa"] > 0:
                skor += 20
            else:
                missing.append("xG/xA verisi eksik.")

            if veri["goals"] > 0 or veri["assists"] > 0:
                skor += 10

            skor = clamp(skor)

        return {
            "confidence_score": skor,
            "comment": "Fallback veri güvenilirliği hesabı kullanıldı.",
            "missing_points": missing
        }


def guvenli_transfer_riski_hesapla(player_id, oyuncu, veri, guven):
    try:
        sonuc = transfer_riski_hesapla(player_id)

        if sonuc is None:
            raise Exception("Risk sonucu None döndü.")

        return sonuc

    except Exception as e:
        print("Transfer risk motoru hata verdi, fallback kullanılacak:")
        print(repr(e))

        age = safe_int(oyuncu.get("age"), 0)
        confidence = safe_float(guven.get("confidence_score"))

        risk = 40
        positives = []
        risks = []

        if age >= 32:
            risk += 20
            risks.append("Yaş faktörü transfer riskini artırıyor.")
        elif age <= 23 and age > 0:
            risk -= 8
            positives.append("Yaş profili gelişim ve yeniden satış açısından olumlu.")

        if confidence < 50:
            risk += 15
            risks.append("Veri güvenilirliği düşük.")
        else:
            positives.append("Veri güvenilirliği karar için kabul edilebilir seviyede.")

        if veri and veri["minutes"] >= 2000:
            risk -= 8
            positives.append("Oyuncunun sürekliliği olumlu.")
        else:
            risk += 5
            risks.append("Süreklilik/dakika verisi dikkatle incelenmeli.")

        risk = round(clamp(risk), 2)

        if risk >= 70:
            result = "Yüksek riskli transfer."
        elif risk >= 50:
            result = "Orta riskli transfer."
        else:
            result = "Düşük-orta riskli transfer."

        return {
            "risk_score": risk,
            "result": result,
            "positives": positives,
            "risks": risks
        }


# ============================================================
# GENEL SKOR VE AKSİYON PLANI
# ============================================================

def skor_bilesenleri_olustur(
    takim_uyumu,
    taktik_uyum,
    potansiyel,
    risk,
    guven,
    beklenen_performans_skoru,
    rol_skoru,
    position_group
):
    bilesenler = []

    if takim_uyumu is not None:
        bilesenler.append(
            {
                "baslik": "Takım Uyum Skoru",
                "skor": safe_float(takim_uyumu.get("uyum_puani")),
                "aciklama": "Oyuncunun hedef takım oyun stiline uyumunu gösterir."
            }
        )

    if taktik_uyum is not None:
        bilesenler.append(
            {
                "baslik": "Taktik Uyum Skoru",
                "skor": safe_float(taktik_uyum.get("fit_score")),
                "aciklama": "Oyuncunun seçilen taktik sisteme uygunluğunu gösterir."
            }
        )

    if rol_skoru is not None:
        bilesenler.append(
            {
                "baslik": "Rol Uyum Skoru",
                "skor": safe_float(rol_skoru),
                "aciklama": "Oyuncunun en uygun ilk üç rol ortalamasını gösterir."
            }
        )

    bilesenler.append(
        {
            "baslik": "Potansiyel Skoru",
            "skor": safe_float(potansiyel.get("potential_score")),
            "aciklama": "Oyuncunun gelişim ve gelecek katkı ihtimalini gösterir."
        }
    )

    bilesenler.append(
        {
            "baslik": "Riskten Arındırılmış Skor",
            "skor": 100 - safe_float(risk.get("risk_score")),
            "aciklama": "Transfer risk puanı ters çevrilerek hesaplanır. Risk azaldıkça skor yükselir."
        }
    )

    bilesenler.append(
        {
            "baslik": "Veri Güvenilirliği Skoru",
            "skor": safe_float(guven.get("confidence_score")),
            "aciklama": "Oyuncu hakkında elimizdeki verinin karar vermeye ne kadar uygun olduğunu gösterir."
        }
    )

    if beklenen_performans_skoru is not None:
        bilesenler.append(
            {
                "baslik": "Beklenen Performans Skoru",
                "skor": safe_float(beklenen_performans_skoru),
                "aciklama": "xG, xA, dakika, gol katkısı ve sürdürülebilirlik riskine göre hesaplanır."
            }
        )

    return bilesenler


def agirlikli_genel_skor_hesapla(skor_bilesenleri, position_group):
    if position_group in ["attacker", "creative"]:
        agirliklar = {
            "Takım Uyum Skoru": 18,
            "Taktik Uyum Skoru": 18,
            "Rol Uyum Skoru": 14,
            "Potansiyel Skoru": 10,
            "Riskten Arındırılmış Skor": 12,
            "Veri Güvenilirliği Skoru": 10,
            "Beklenen Performans Skoru": 18
        }

    elif position_group == "midfielder":
        agirliklar = {
            "Takım Uyum Skoru": 20,
            "Taktik Uyum Skoru": 20,
            "Rol Uyum Skoru": 15,
            "Potansiyel Skoru": 12,
            "Riskten Arındırılmış Skor": 13,
            "Veri Güvenilirliği Skoru": 10,
            "Beklenen Performans Skoru": 10
        }

    elif position_group in ["defender", "goalkeeper"]:
        agirliklar = {
            "Takım Uyum Skoru": 22,
            "Taktik Uyum Skoru": 22,
            "Rol Uyum Skoru": 16,
            "Potansiyel Skoru": 12,
            "Riskten Arındırılmış Skor": 16,
            "Veri Güvenilirliği Skoru": 12,
            "Beklenen Performans Skoru": 5
        }

    else:
        agirliklar = {
            "Takım Uyum Skoru": 18,
            "Taktik Uyum Skoru": 18,
            "Rol Uyum Skoru": 14,
            "Potansiyel Skoru": 12,
            "Riskten Arındırılmış Skor": 14,
            "Veri Güvenilirliği Skoru": 12,
            "Beklenen Performans Skoru": 12
        }

    agirlikli_toplam = 0
    toplam_agirlik = 0

    for bilesen in skor_bilesenleri:
        baslik = bilesen["baslik"]
        skor = safe_float(bilesen["skor"])
        agirlik = agirliklar.get(baslik, 10)

        bilesen["agirlik"] = agirlik

        agirlikli_toplam += skor * agirlik
        toplam_agirlik += agirlik

    if toplam_agirlik == 0:
        return 0

    return round(agirlikli_toplam / toplam_agirlik, 2)


def karar_olustur(genel_skor):
    if genel_skor >= 85:
        return "Transfer için çok güçlü aday."
    elif genel_skor >= 75:
        return "Transfer için olumlu aday."
    elif genel_skor >= 65:
        return "Takip edilmeli, ek analiz gerekli."
    elif genel_skor >= 50:
        return "Riskleri var, düşük maliyetli fırsat olarak izlenebilir."
    else:
        return "Transfer için riskli aday."


def transfer_aksiyon_plani_olustur(
    genel_skor,
    risk_skoru,
    guven_skoru,
    beklenen_performans_skoru,
    position_group
):
    if guven_skoru < 40:
        aksiyon = "Karar için yeterli veri yok."
        strateji = "Transfer kararı verilmeden önce oyuncu için ek veri, maç videosu ve canlı scout raporu toplanmalı."
        izleme = "En az 3-5 maçlık detaylı gözlem yapılmalı."

    elif risk_skoru >= 75:
        aksiyon = "Yüksek riskli transfer adayı."
        strateji = "Bonservisle yüksek maliyetli transfer önerilmez. Kiralama, düşük bedelli opsiyon veya performans şartlı anlaşma daha mantıklı olabilir."
        izleme = "Sakatlık geçmişi, adaptasyon riski ve oyun rolü detaylı incelenmeli."

    elif genel_skor >= 85 and risk_skoru <= 40:
        aksiyon = "Güçlü transfer adayı."
        strateji = "Oyuncu hedef sistemle uyumluysa transfer süreci ciddi şekilde başlatılabilir."
        izleme = "Son maç formu, fiziksel durum ve maliyet analiziyle son kontrol yapılmalı."

    elif genel_skor >= 75:
        aksiyon = "Olumlu transfer adayı."
        strateji = "Oyuncu kısa listeye alınmalı. Maliyet uygunsa transfer görüşmesi değerlendirilebilir."
        izleme = "Sistem uyumu ve lig adaptasyonu canlı scout raporuyla desteklenmeli."

    elif genel_skor >= 65:
        aksiyon = "Takip listesine alınmalı."
        strateji = "Hemen transfer yerine oyuncu gelişimi ve form durumu izlenmeli."
        izleme = "Oyuncunun farklı rakiplere karşı performansı ve istikrarı takip edilmeli."

    elif genel_skor >= 50:
        aksiyon = "Fırsat transferi olarak izlenebilir."
        strateji = "Düşük maliyet, kiralama veya opsiyonlu anlaşma dışında agresif transfer önerilmez."
        izleme = "Eksik veri alanları tamamlanmalı ve alternatif oyuncularla kıyaslanmalı."

    else:
        aksiyon = "Transfer için zayıf aday."
        strateji = "Mevcut verilerle transfer önerilmez. Alternatif oyunculara yönelmek daha doğru olabilir."
        izleme = "Sadece çok düşük maliyetli fırsat transferi olarak izlenebilir."

    if beklenen_performans_skoru is None:
        izleme += " Ayrıca oyuncu için xG/xA verisi eksik olduğu için performans değerlendirmesi sınırlı."
    elif beklenen_performans_skoru >= 80 and position_group in ["attacker", "creative"]:
        izleme += " Beklenen performans verisi oyuncu lehine güçlü hücum sinyali veriyor."
    elif beklenen_performans_skoru < 55 and position_group in ["attacker", "creative"]:
        izleme += " Beklenen performans skoru düşük olduğu için hücum katkısı dikkatli incelenmeli."

    return {
        "aksiyon": aksiyon,
        "strateji": strateji,
        "izleme": izleme
    }


# ============================================================
# RAPOR BÖLÜMLERİ
# ============================================================

def rol_bolumu_olustur(roller):
    bolum = """
========================================
2. ROL UYUMU
========================================
"""

    if roller is None or len(roller) == 0:
        bolum += "\nRol uyumu hesaplanamadı.\n"
        return bolum

    for sira, rol in enumerate(roller, start=1):
        bolum += f"\n{sira}. {rol.get('role_name', 'Bilinmeyen Rol')} (%{format_score(rol.get('fit_score'))})\n"

        bilgi = rol.get("knowledge")

        if bilgi:
            bolum += f"Türkçe Rol: {bilgi.get('turkish_name', 'Bilinmiyor')}\n"
            bolum += f"Açıklama: {bilgi.get('description', 'Açıklama yok.')}\n"

        if "comment" in rol:
            bolum += f"Rol Yorumu: {rol['comment']}\n"

        if "season" in rol and "competition" in rol:
            bolum += f"Rol Verisi: {rol['season']} - {rol['competition']}\n"

    return bolum


def takim_uyumu_bolumu_olustur(takim_uyumu):
    bolum = """
========================================
3. TAKIM UYUMU
========================================
"""

    if takim_uyumu is None:
        bolum += """
Takım oyun stili bulunamadı.
Not: Bu takım için profil tanımı eklenirse daha doğru takım uyumu hesaplanabilir.
"""
        return bolum

    bolum += f"""
Takım: {takim_uyumu.get('takim_adi', 'Bilinmiyor')}
Takım Stili: {takim_uyumu.get('takim_stili', takim_uyumu.get('style', 'Bilinmiyor'))}
Açıklama: {takim_uyumu.get('description', 'Açıklama yok.')}
Takım Uyum Puanı: %{format_score(takim_uyumu.get('uyum_puani'))}
Sonuç: {takim_uyumu.get('sonuc', 'Sonuç yok.')}
Veri Kaynağı: {takim_uyumu.get('source', 'engine')}
"""

    bolum += "\nGüçlü Uyum Nedenleri:\n"
    guclu = takim_uyumu.get("guclu_nedenler", [])

    if len(guclu) == 0:
        bolum += "- Belirgin güçlü neden bulunamadı.\n"
    else:
        for madde in guclu:
            bolum += f"- {madde}\n"

    bolum += "\nBonuslar:\n"
    bonuslar = takim_uyumu.get("bonuslar", [])

    if len(bonuslar) == 0:
        bolum += "- Ek bonus bulunamadı.\n"
    else:
        for madde in bonuslar:
            bolum += f"- {madde}\n"

    bolum += "\nRiskler:\n"
    riskler = takim_uyumu.get("riskler", [])

    if len(riskler) == 0:
        bolum += "- Belirgin takım uyumu riski görünmüyor.\n"
    else:
        for madde in riskler:
            bolum += f"- {madde}\n"

    return bolum


def taktik_uyumu_bolumu_olustur(taktik_uyum):
    bolum = """
========================================
4. TAKTİK UYUMU
========================================
"""

    if taktik_uyum is None:
        bolum += """
Taktik sistemi bulunamadı.
Not: Bu taktik için profil tanımı eklenirse daha doğru taktik uyumu hesaplanabilir.
"""
        return bolum

    bolum += f"""
Taktik: {taktik_uyum.get('taktik', 'Bilinmiyor')}
Açıklama: {taktik_uyum.get('description', 'Açıklama yok.')}
Taktik Uyum Puanı: %{format_score(taktik_uyum.get('fit_score'))}
Yorum: {taktik_uyum.get('comment', 'Yorum yok.')}
Veri Kaynağı: {taktik_uyum.get('source', 'engine')}
"""

    bolum += "\nGüçlü Yönler:\n"
    strengths = taktik_uyum.get("strengths", [])

    if len(strengths) == 0:
        bolum += "- Belirgin güçlü yön bulunamadı.\n"
    else:
        for madde in strengths:
            bolum += f"- {madde}\n"

    bolum += "\nEksikler/Riskler:\n"
    weaknesses = taktik_uyum.get("weaknesses", [])

    if len(weaknesses) == 0:
        bolum += "- Belirgin eksik/risk görünmüyor.\n"
    else:
        for madde in weaknesses:
            bolum += f"- {madde}\n"

    return bolum


def benzer_oyuncular_bolumu_olustur(benzerler):
    bolum = """
========================================
9. BENZER OYUNCULAR
========================================
"""

    if benzerler is None or len(benzerler) == 0:
        bolum += "\nKarşılaştırılacak oyuncu bulunamadı.\n"
        return bolum

    for sira, b in enumerate(benzerler, start=1):
        bolum += f"\n{sira}. {b.get('full_name', 'Bilinmeyen Oyuncu')} (%{format_score(b.get('similarity_score'))})\n"

        if "team_name" in b:
            bolum += f"Takım: {b['team_name']}\n"

        if "season" in b and "competition" in b:
            bolum += f"Veri: {b['season']} - {b['competition']}\n"

        if "comment" in b:
            bolum += f"Yorum: {b['comment']}\n"

    return bolum


# ============================================================
# ANA TRANSFER RAPORU
# ============================================================

def transfer_uygunluk_raporu_olustur(
    oyuncu,
    takim_adi,
    taktik_adi,
    veri_sezonu="2024/2025",
    veri_ligi="EPL"
):
    print("Transfer uygunluk raporu hazırlanıyor...")

    oyuncu_id = oyuncu.get("id")
    oyuncu_adi = oyuncu.get("full_name")

    veri = oyuncu_temel_istatistiklerini_getir(oyuncu_id)

    position_group = pozisyon_grubu_belirle(oyuncu, veri)

    print("1/9 Scout raporu hazırlanıyor...")
    scout = guvenli_scout_raporu_olustur(oyuncu)

    print("2/9 Rol uyumu hesaplanıyor...")
    roller = guvenli_rol_uyumu_hesapla(oyuncu_id)
    rol_skoru = rol_ortalama_skoru(roller)

    print("3/9 Benzer oyuncular hesaplanıyor...")
    benzerler = guvenli_benzer_oyunculari_bul(oyuncu_id)

    print("4/9 Takım uyumu hesaplanıyor...")
    takim_uyumu = guvenli_takim_uyumu_hesapla(
        oyuncu_id,
        takim_adi,
        veri
    )

    print("5/9 Taktik uyum hesaplanıyor...")
    taktik_uyum = guvenli_taktik_uyum_hesapla(
        oyuncu_id,
        taktik_adi,
        veri
    )

    print("6/9 Potansiyel hesaplanıyor...")
    potansiyel = guvenli_potansiyel_hesapla(oyuncu_id)

    print("7/9 Veri güvenilirliği hesaplanıyor...")
    guven = guvenli_veri_guvenilirligi_hesapla(
        oyuncu_id,
        veri
    )

    print("8/9 Transfer riski hesaplanıyor...")
    risk = guvenli_transfer_riski_hesapla(
        oyuncu_id,
        oyuncu,
        veri,
        guven
    )

    print("9/9 Beklenen performans hesaplanıyor...")
    beklenen_performans_skoru = beklenen_performans_skoru_hesapla(
        oyuncu_adi,
        veri_sezonu,
        veri_ligi,
        position_group
    )

    skor_bilesenleri = skor_bilesenleri_olustur(
        takim_uyumu,
        taktik_uyum,
        potansiyel,
        risk,
        guven,
        beklenen_performans_skoru,
        rol_skoru,
        position_group
    )

    genel_skor = agirlikli_genel_skor_hesapla(
        skor_bilesenleri,
        position_group
    )

    karar = karar_olustur(genel_skor)

    aksiyon_plani = transfer_aksiyon_plani_olustur(
        genel_skor,
        safe_float(risk.get("risk_score")),
        safe_float(guven.get("confidence_score")),
        beklenen_performans_skoru,
        position_group
    )

    rapor = f"""
========================================
      KOÇ AI TRANSFER UYGUNLUK RAPORU v2
========================================

Oyuncu: {safe_text(oyuncu_adi)}
Hedef Takım: {safe_text(takim_adi)}
Hedef Taktik: {safe_text(taktik_adi)}
Veri Sezonu: {safe_text(veri_sezonu)}
Veri Ligi: {safe_text(veri_ligi)}
Pozisyon Grubu: {pozisyon_grubu_turkce(position_group)}

========================================
1. TEMEL SCOUT RAPORU
========================================
{scout.get("rapor_metni", "Scout raporu bulunamadı.")}
"""

    rapor += rol_bolumu_olustur(roller)

    rapor += takim_uyumu_bolumu_olustur(takim_uyumu)

    rapor += taktik_uyumu_bolumu_olustur(taktik_uyum)

    rapor += beklenen_performans_bolumu_olustur(
        oyuncu_adi,
        veri_sezonu,
        veri_ligi,
        position_group
    )

    rapor += f"""
========================================
6. POTANSİYEL
========================================

Potansiyel Puanı: %{format_score(potansiyel.get('potential_score'))}
Yorum: {potansiyel.get('comment', 'Yorum bulunamadı.')}

========================================
7. TRANSFER RİSKİ
========================================

Risk Puanı: %{format_score(risk.get('risk_score'))}
Sonuç: {risk.get('result', 'Sonuç bulunamadı.')}

Olumlu Noktalar:
"""

    positives = risk.get("positives", [])

    if len(positives) == 0:
        rapor += "- Belirgin olumlu nokta bulunamadı.\n"
    else:
        for madde in positives:
            rapor += f"- {madde}\n"

    rapor += "\nRiskler:\n"

    risk_items = risk.get("risks", [])

    if len(risk_items) == 0:
        rapor += "- Belirgin risk bulunamadı.\n"
    else:
        for madde in risk_items:
            rapor += f"- {madde}\n"

    rapor += f"""
========================================
8. VERİ GÜVENİLİRLİĞİ
========================================

Güvenilirlik Puanı: %{format_score(guven.get('confidence_score'))}
Yorum: {guven.get('comment', 'Yorum bulunamadı.')}

Eksik Noktalar:
"""

    missing = guven.get("missing_points", [])

    if len(missing) == 0:
        rapor += "- Belirgin eksik veri noktası bulunamadı.\n"
    else:
        for madde in missing:
            rapor += f"- {madde}\n"

    rapor += benzer_oyuncular_bolumu_olustur(benzerler)

    rapor += f"""
========================================
10. GENEL KARAR
========================================

Genel Transfer Uygunluk Skoru: %{format_score(genel_skor)}
KOÇ AI Kararı: {karar}

Not:
Genel skor basit ortalama değildir. Pozisyon grubuna göre takım uyumu,
taktik uyum, rol uyumu, beklenen performans, risk ve veri güvenilirliği
farklı ağırlıklarla değerlendirilmiştir.

Skor Bileşenleri:
"""

    for bilesen in skor_bilesenleri:
        rapor += f"- {bilesen['baslik']}: %{format_score(bilesen['skor'])}\n"
        rapor += f"  Ağırlık: %{bilesen.get('agirlik', 10)}\n"
        rapor += f"  Açıklama: {bilesen['aciklama']}\n"

    if beklenen_performans_skoru is not None:
        rapor += f"""
Beklenen Performans Skoru: %{format_score(beklenen_performans_skoru)}
Not: Bu skor xG, xA, dakika, gol katkısı ve sürdürülebilirlik riskine göre hesaplanmıştır.
"""
    else:
        rapor += """
Beklenen Performans Skoru: Hesaplanamadı.
Not: Oyuncu için xG/xA verisi bulunamadı veya veri kaynağı eşleşmedi.
"""

    rapor += f"""
Transfer Aksiyon Planı:
- Aksiyon: {aksiyon_plani['aksiyon']}
- Strateji: {aksiyon_plani['strateji']}
- İzleme Notu: {aksiyon_plani['izleme']}

Genel Not:
Bu rapor mevcut veri setiyle oluşturulmuştur. Gerçek transfer kararı için
son maç videoları, sakatlık geçmişi, maaş/bonservis maliyeti, lig adaptasyonu
ve canlı scout raporu ile desteklenmelidir.
"""

    return rapor