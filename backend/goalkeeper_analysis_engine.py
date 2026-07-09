from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - KALECİ ANALİZ MOTORU
# ============================================================


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def safe_float(value, default=0):
    try:
        if value is None:
            return default

        value = str(value).strip().replace(",", ".")

        if value == "":
            return default

        return float(value)
    except:
        return default


def safe_int(value, default=0):
    try:
        if value is None:
            return default

        value = str(value).strip()

        if value == "":
            return default

        return int(float(value))
    except:
        return default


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


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
    except:
        return 0


def evet_hayir(value):
    return "Evet" if value else "Hayır"


# ============================================================
# DB YARDIMCILARI
# ============================================================

def tablo_var_mi(cursor, tablo_adi):
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = %s
        );
        """,
        (tablo_adi,)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row[0])


def oyuncu_bul(cursor, player_name):
    cursor.execute(
        """
        SELECT id, full_name
        FROM players
        WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(%s))
        LIMIT 1;
        """,
        (player_name,)
    )

    row = cursor.fetchone()

    if row is not None:
        return {
            "id": row[0],
            "full_name": row[1]
        }

    cursor.execute(
        """
        SELECT id, full_name
        FROM players
        WHERE LOWER(full_name) LIKE LOWER(%s)
        ORDER BY full_name ASC
        LIMIT 1;
        """,
        ("%" + player_name + "%",)
    )

    row = cursor.fetchone()

    if row is not None:
        return {
            "id": row[0],
            "full_name": row[1]
        }

    return None


# ============================================================
# KALECİ ANALİZ KAYIT TABLOSU
# ============================================================

def kaleci_analiz_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS goalkeeper_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            goalkeeper_score NUMERIC(6, 2),
            shot_stopping_score NUMERIC(6, 2),
            goal_prevention_score NUMERIC(6, 2),
            distribution_score NUMERIC(6, 2),
            box_control_score NUMERIC(6, 2),
            sweeper_score NUMERIC(6, 2),
            reliability_score NUMERIC(6, 2),
            injury_risk_score NUMERIC(6, 2),
            data_completeness NUMERIC(6, 2),
            level_text VARCHAR(150),
            recommendation TEXT,
            missing_data_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_goalkeeper_assessments_player_id
        ON goalkeeper_assessments(player_id);
        """
    )


def kaleci_analiz_kaydet(cursor, sonuc):
    kaleci_analiz_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO goalkeeper_assessments (
            player_id,
            season,
            competition,
            goalkeeper_score,
            shot_stopping_score,
            goal_prevention_score,
            distribution_score,
            box_control_score,
            sweeper_score,
            reliability_score,
            injury_risk_score,
            data_completeness,
            level_text,
            recommendation,
            missing_data_notes,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """,
        (
            sonuc["player_id"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["goalkeeper_score"],
            sonuc["shot_stopping_score"],
            sonuc["goal_prevention_score"],
            sonuc["distribution_score"],
            sonuc["box_control_score"],
            sonuc["sweeper_score"],
            sonuc["reliability_score"],
            sonuc["injury_risk_score"],
            sonuc["data_completeness"],
            sonuc["level_text"],
            sonuc["recommendation"],
            sonuc["missing_data_notes_text"]
        )
    )


# ============================================================
# VERİ ÇEKME
# ============================================================

def kaleci_stats_getir(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "goalkeeper_stats"):
        return {}

    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT
            season,
            competition,
            appearances,
            starts,
            minutes_played,
            goals_against,
            saves,
            save_percentage,
            clean_sheets,
            penalties_faced,
            penalties_saved,
            crosses_stopped,
            sweeper_actions,
            pass_accuracy,
            long_pass_accuracy,
            psxg,
            psxg_minus_goals_allowed,
            source
        FROM goalkeeper_stats
        WHERE """ + " AND ".join(where_parts) + """
        ORDER BY minutes_played DESC NULLS LAST
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))

    row = cursor.fetchone()

    if row is None:
        return {}

    minutes = safe_float(row[4])
    appearances = safe_float(row[2])

    clean_sheet_ratio = 0

    if appearances > 0:
        clean_sheet_ratio = safe_float(row[8]) / appearances

    penalties_faced = safe_float(row[9])
    penalties_saved = safe_float(row[10])

    penalty_save_ratio = 0

    if penalties_faced > 0:
        penalty_save_ratio = penalties_saved / penalties_faced

    save_percentage = safe_float(row[7])

    # Bazı kaynaklar 0.75 gibi, bazıları 75 gibi verebilir.
    if save_percentage > 0 and save_percentage <= 1:
        save_percentage = save_percentage * 100

    pass_accuracy = safe_float(row[13])
    long_pass_accuracy = safe_float(row[14])

    if pass_accuracy > 0 and pass_accuracy <= 1:
        pass_accuracy = pass_accuracy * 100

    if long_pass_accuracy > 0 and long_pass_accuracy <= 1:
        long_pass_accuracy = long_pass_accuracy * 100

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": minutes,
        "goals_against": safe_float(row[5]),
        "saves": safe_float(row[6]),
        "save_percentage": save_percentage,
        "clean_sheets": safe_float(row[8]),
        "penalties_faced": penalties_faced,
        "penalties_saved": penalties_saved,
        "crosses_stopped": safe_float(row[11]),
        "sweeper_actions": safe_float(row[12]),
        "pass_accuracy": pass_accuracy,
        "long_pass_accuracy": long_pass_accuracy,
        "psxg": safe_float(row[15]),
        "psxg_minus_goals_allowed": safe_float(row[16]),
        "source": safe_text(row[17], ""),

        "goals_against_90": per90(row[5], minutes),
        "saves_90": per90(row[6], minutes),
        "crosses_stopped_90": per90(row[11], minutes),
        "sweeper_actions_90": per90(row[12], minutes),
        "clean_sheet_ratio": clean_sheet_ratio,
        "penalty_save_ratio": penalty_save_ratio
    }


def genel_player_stats_getir(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "player_stats"):
        return {}

    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT
            season,
            competition,
            appearances,
            starts,
            minutes_played,
            pass_accuracy
        FROM player_stats
        WHERE """ + " AND ".join(where_parts) + """
        ORDER BY minutes_played DESC NULLS LAST
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))

    row = cursor.fetchone()

    if row is None:
        return {}

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": safe_float(row[4]),
        "pass_accuracy": safe_float(row[5])
    }


def sakatlik_risk_skoru_getir(player_name):
    try:
        from injury_risk_engine import oyuncu_sakatlik_risk_analizi_getir

        sonuc = oyuncu_sakatlik_risk_analizi_getir(
            player_name,
            save_to_db=False
        )

        if not sonuc.get("found", False):
            return {
                "available": False,
                "injury_risk_score": 0,
                "injury_risk_level": "Veri yok",
                "note": "Sakatlık verisi alınamadı."
            }

        return {
            "available": sonuc.get("injury_count", 0) > 0,
            "injury_risk_score": safe_float(sonuc.get("risk_score")),
            "injury_risk_level": safe_text(sonuc.get("risk_level")),
            "note": safe_text(sonuc.get("transfer_impact"))
        }

    except Exception as e:
        return {
            "available": False,
            "injury_risk_score": 0,
            "injury_risk_level": "Veri yok",
            "note": "Sakatlık motoru çalıştırılamadı: " + repr(e)
        }


# ============================================================
# SKORLAMA
# ============================================================

def dakika_skoru_hesapla(minutes):
    minutes = safe_float(minutes)

    if minutes >= 3000:
        return 100

    if minutes >= 2500:
        return 92

    if minutes >= 1800:
        return 80

    if minutes >= 1200:
        return 65

    if minutes >= 700:
        return 50

    if minutes >= 300:
        return 30

    if minutes > 0:
        return 15

    return 0


def save_percentage_score(save_percentage):
    save_percentage = safe_float(save_percentage)

    # 82+ çok elit kabul edildi.
    return clamp(save_percentage / 82 * 100, 0, 100)


def goals_against_score(goals_against_90):
    ga90 = safe_float(goals_against_90)

    # 0.5 çok iyi, 2.5 kötü.
    score = 100 - ((ga90 - 0.5) / 2.0 * 100)

    return clamp(score, 0, 100)


def psxg_score(psxg_minus_goals_allowed):
    value = safe_float(psxg_minus_goals_allowed)

    # -8 kötü, +8 çok iyi olacak şekilde normalize.
    score = ((value + 8) / 16) * 100

    return clamp(score, 0, 100)


def clean_sheet_score(clean_sheet_ratio):
    ratio = safe_float(clean_sheet_ratio)

    return clamp(ratio / 0.45 * 100, 0, 100)


def penalty_score(penalty_save_ratio, penalties_faced):
    penalties_faced = safe_float(penalties_faced)

    if penalties_faced <= 0:
        return None

    ratio = safe_float(penalty_save_ratio)

    return clamp(ratio / 0.35 * 100, 0, 100)


def pass_score(pass_accuracy):
    value = safe_float(pass_accuracy)

    return clamp(value / 85 * 100, 0, 100)


def long_pass_score(long_pass_accuracy):
    value = safe_float(long_pass_accuracy)

    return clamp(value / 70 * 100, 0, 100)


def crosses_score(crosses_stopped_90):
    value = safe_float(crosses_stopped_90)

    return clamp(value / 1.2 * 100, 0, 100)


def sweeper_score(sweeper_actions_90):
    value = safe_float(sweeper_actions_90)

    return clamp(value / 1.8 * 100, 0, 100)


def injury_inverse_score(injury_risk_score, injury_available):
    if not injury_available:
        return 55

    return clamp(100 - safe_float(injury_risk_score), 0, 100)


def skor_seviyesi_getir(score):
    score = safe_float(score)

    if score >= 85:
        return "Elit kaleci profili"

    if score >= 75:
        return "Çok güçlü kaleci profili"

    if score >= 65:
        return "Güçlü / güvenilir kaleci profili"

    if score >= 55:
        return "Orta-iyi kaleci profili"

    if score >= 45:
        return "Sınırlı / izlenmesi gereken kaleci profili"

    return "Zayıf veya veri yetersiz kaleci profili"


def kaleci_tipi_yorumu_getir(data):
    sweeper = safe_float(data.get("sweeper_actions_90"))
    long_pass = safe_float(data.get("long_pass_accuracy"))
    pass_acc = safe_float(data.get("pass_accuracy"))
    crosses = safe_float(data.get("crosses_stopped_90"))

    yorumlar = []

    if sweeper >= 1.2:
        yorumlar.append("Önde oynamaya yatkın sweeper keeper sinyali var.")
    else:
        yorumlar.append("Sweeper keeper aksiyonu sınırlı veya veri eksik.")

    if pass_acc >= 75 or long_pass >= 55:
        yorumlar.append("Ayakla oyun kurma tarafında kullanılabilir profil gösteriyor.")
    else:
        yorumlar.append("Pas dağıtımı tarafı sınırlı veya veri eksik.")

    if crosses >= 0.8:
        yorumlar.append("Ceza sahası ve orta kontrolünde aktif profil.")
    else:
        yorumlar.append("Ceza sahası hakimiyeti verisi sınırlı veya düşük.")

    return "\n".join(["- " + item for item in yorumlar])


def eksik_veri_notlari_olustur(gk_data, injury_info):
    notes = []

    if len(gk_data) == 0:
        notes.append("goalkeeper_stats verisi yok.")

    if safe_float(gk_data.get("minutes_played")) <= 0:
        notes.append("Kaleci dakika verisi yok.")

    if safe_float(gk_data.get("save_percentage")) <= 0:
        notes.append("Kurtarış yüzdesi verisi yok.")

    if safe_float(gk_data.get("goals_against")) <= 0:
        notes.append("Yenen gol verisi yok veya 0 görünüyor.")

    if gk_data.get("psxg_minus_goals_allowed") is None:
        notes.append("PSxG - yenen gol farkı verisi yok.")

    if safe_float(gk_data.get("pass_accuracy")) <= 0:
        notes.append("Pas isabeti verisi yok.")

    if safe_float(gk_data.get("long_pass_accuracy")) <= 0:
        notes.append("Uzun pas isabeti verisi yok.")

    if safe_float(gk_data.get("crosses_stopped")) <= 0:
        notes.append("Ceza sahası / orta durdurma verisi yok.")

    if safe_float(gk_data.get("sweeper_actions")) <= 0:
        notes.append("Sweeper keeper aksiyon verisi yok.")

    if not injury_info.get("available"):
        notes.append("Sakatlık geçmişi verisi yok.")

    if len(notes) == 0:
        notes.append("Kaleci analizi için kritik eksik veri görünmüyor.")

    return notes


def data_completeness_hesapla(gk_data, injury_info):
    checks = []

    checks.append(len(gk_data) > 0)
    checks.append(safe_float(gk_data.get("minutes_played")) > 0)
    checks.append(safe_float(gk_data.get("save_percentage")) > 0)
    checks.append(safe_float(gk_data.get("goals_against")) >= 0 and len(gk_data) > 0)
    checks.append(gk_data.get("psxg_minus_goals_allowed") is not None)
    checks.append(safe_float(gk_data.get("pass_accuracy")) > 0)
    checks.append(safe_float(gk_data.get("long_pass_accuracy")) > 0)
    checks.append(safe_float(gk_data.get("crosses_stopped")) > 0)
    checks.append(safe_float(gk_data.get("sweeper_actions")) > 0)
    checks.append(injury_info.get("available"))

    total = len(checks)
    positive = len([item for item in checks if item])

    if total <= 0:
        return 0

    return positive / total * 100


def kaleci_final_karar_getir(score, data_completeness, position_group, has_gk_data):
    if not has_gk_data:
        return "Kaleci özel verisi yok. Sağlıklı kaleci kararı verilemez."

    if position_group != "goalkeeper":
        return "Oyuncunun pozisyonu kaleci görünmüyor. Kaleci analizi dikkatli yorumlanmalı."

    if data_completeness < 50:
        return "Veri eksikliği yüksek. Kaleci hakkında kesin karar verilmemeli."

    if score >= 80:
        return "Transfer listesine alınabilecek çok güçlü kaleci profili."

    if score >= 70:
        return "Güçlü kaleci adayı. Takım ihtiyacına göre detaylı izlenebilir."

    if score >= 60:
        return "İzlenebilir kaleci profili. Alternatiflerle karşılaştırılmalı."

    if score >= 50:
        return "Yedek / rotasyon profili olabilir ama ana hedef için zayıf kalabilir."

    return "Kaleci profili zayıf veya veri güveni düşük."


# ============================================================
# ANA ANALİZ
# ============================================================

def kaleci_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        oyuncu = oyuncu_bul(cursor, player_name)

        if oyuncu is None:
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "Oyuncu veritabanında bulunamadı.",
                "player_name": player_name
            }

        position_result = oyuncu_pozisyon_siniflandir(
            oyuncu["full_name"],
            season,
            competition,
            update_table=False
        )

        position_group = safe_text(
            position_result.get("position_group"),
            "unknown"
        )

        gk_data = kaleci_stats_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        general_stats = genel_player_stats_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        injury_info = sakatlik_risk_skoru_getir(
            oyuncu["full_name"]
        )

        has_gk_data = len(gk_data) > 0

        final_season = safe_text(gk_data.get("season"), safe_text(general_stats.get("season"), safe_text(season, "Bilinmiyor")))
        final_competition = safe_text(gk_data.get("competition"), safe_text(general_stats.get("competition"), safe_text(competition, "Bilinmiyor")))

        minutes = safe_float(gk_data.get("minutes_played"))

        if minutes <= 0:
            minutes = safe_float(general_stats.get("minutes_played"))

        save_score = save_percentage_score(
            gk_data.get("save_percentage")
        )

        ga_score = goals_against_score(
            gk_data.get("goals_against_90")
        )

        psxg_s = psxg_score(
            gk_data.get("psxg_minus_goals_allowed")
        )

        clean_s = clean_sheet_score(
            gk_data.get("clean_sheet_ratio")
        )

        penalty_s = penalty_score(
            gk_data.get("penalty_save_ratio"),
            gk_data.get("penalties_faced")
        )

        pass_s = pass_score(
            gk_data.get("pass_accuracy")
        )

        long_pass_s = long_pass_score(
            gk_data.get("long_pass_accuracy")
        )

        cross_s = crosses_score(
            gk_data.get("crosses_stopped_90")
        )

        sweep_s = sweeper_score(
            gk_data.get("sweeper_actions_90")
        )

        minute_s = dakika_skoru_hesapla(
            minutes
        )

        injury_s = injury_inverse_score(
            injury_info.get("injury_risk_score"),
            injury_info.get("available")
        )

        shot_stopping_score = (
            save_score * 0.55
            + psxg_s * 0.35
            + (penalty_s if penalty_s is not None else 50) * 0.10
        )

        goal_prevention_score = (
            ga_score * 0.55
            + clean_s * 0.30
            + psxg_s * 0.15
        )

        distribution_score = (
            pass_s * 0.55
            + long_pass_s * 0.45
        )

        box_control_score = (
            cross_s * 0.70
            + clean_s * 0.30
        )

        sweeper_role_score = sweep_s

        reliability_score = (
            minute_s * 0.60
            + injury_s * 0.40
        )

        data_completeness = data_completeness_hesapla(
            gk_data,
            injury_info
        )

        goalkeeper_score = (
            shot_stopping_score * 0.32
            + goal_prevention_score * 0.22
            + distribution_score * 0.14
            + box_control_score * 0.12
            + sweeper_role_score * 0.08
            + reliability_score * 0.12
        )

        if not has_gk_data:
            goalkeeper_score = goalkeeper_score * 0.35

        goalkeeper_score = clamp(goalkeeper_score, 0, 100)

        missing_notes = eksik_veri_notlari_olustur(
            gk_data,
            injury_info
        )

        level_text = skor_seviyesi_getir(
            goalkeeper_score
        )

        recommendation = kaleci_final_karar_getir(
            goalkeeper_score,
            data_completeness,
            position_group,
            has_gk_data
        )

        sonuc = {
            "found": True,
            "player_id": oyuncu["id"],
            "full_name": oyuncu["full_name"],
            "season": final_season,
            "competition": final_competition,

            "position_group": position_group,
            "position_confidence": safe_float(position_result.get("confidence")),
            "position_method": safe_text(position_result.get("method")),

            "has_gk_data": has_gk_data,
            "gk_data": gk_data,
            "general_stats": general_stats,
            "injury_info": injury_info,

            "save_score": clamp(save_score),
            "ga_score": clamp(ga_score),
            "psxg_score": clamp(psxg_s),
            "clean_sheet_score": clamp(clean_s),
            "penalty_score": None if penalty_s is None else clamp(penalty_s),
            "pass_score": clamp(pass_s),
            "long_pass_score": clamp(long_pass_s),
            "cross_score": clamp(cross_s),
            "sweeper_score_raw": clamp(sweep_s),
            "minutes_score": clamp(minute_s),
            "injury_inverse_score": clamp(injury_s),

            "shot_stopping_score": clamp(shot_stopping_score),
            "goal_prevention_score": clamp(goal_prevention_score),
            "distribution_score": clamp(distribution_score),
            "box_control_score": clamp(box_control_score),
            "sweeper_score": clamp(sweeper_role_score),
            "reliability_score": clamp(reliability_score),
            "injury_risk_score": safe_float(injury_info.get("injury_risk_score")),

            "goalkeeper_score": goalkeeper_score,
            "data_completeness": data_completeness,
            "level_text": level_text,
            "recommendation": recommendation,
            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            kaleci_analiz_kaydet(
                cursor,
                sonuc
            )

            conn.commit()

        cursor.close()
        conn.close()

        return sonuc

    except Exception as e:
        try:
            conn.rollback()
        except:
            pass

        try:
            conn.close()
        except:
            pass

        return {
            "found": False,
            "message": "Kaleci analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def kaleci_analiz_raporu_olustur(player_name, season=None, competition=None):
    sonuc = kaleci_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI KALECİ ANALİZ RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    gk = sonuc["gk_data"]
    injury = sonuc["injury_info"]

    rapor = f"""
========================================
      KOÇ AI KALECİ ANALİZ RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

Kaleci Özel Verisi Var mı: {evet_hayir(sonuc['has_gk_data'])}

========================================
1. GENEL KALECİ SONUCU
========================================

Kaleci Genel Skoru: %{format_number(sonuc['goalkeeper_score'])}
Seviye: {sonuc['level_text']}
Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

KOÇ AI Kararı:
{sonuc['recommendation']}

========================================
2. ANA KALECİ METRİKLERİ
========================================

Maç: {safe_text(gk.get('appearances'), 'Veri yok')}
İlk 11: {safe_text(gk.get('starts'), 'Veri yok')}
Dakika: {safe_text(gk.get('minutes_played'), 'Veri yok')}

Yenen Gol: {safe_text(gk.get('goals_against'), 'Veri yok')}
Yenen Gol / 90: {format_number(gk.get('goals_against_90'))}

Kurtarış: {safe_text(gk.get('saves'), 'Veri yok')}
Kurtarış / 90: {format_number(gk.get('saves_90'))}
Kurtarış Yüzdesi: %{format_number(gk.get('save_percentage'))}

Clean Sheet: {safe_text(gk.get('clean_sheets'), 'Veri yok')}
Clean Sheet Oranı: %{format_number(safe_float(gk.get('clean_sheet_ratio')) * 100)}

PSxG: {safe_text(gk.get('psxg'), 'Veri yok')}
PSxG - Yenen Gol: {safe_text(gk.get('psxg_minus_goals_allowed'), 'Veri yok')}

Penaltı Karşılaşma: {safe_text(gk.get('penalties_faced'), 'Veri yok')}
Penaltı Kurtarma: {safe_text(gk.get('penalties_saved'), 'Veri yok')}

========================================
3. AYAKLA OYUN VE MODERN KALECİ PROFİLİ
========================================

Pas İsabeti: %{format_number(gk.get('pass_accuracy'))}
Uzun Pas İsabeti: %{format_number(gk.get('long_pass_accuracy'))}

Durdurulan Orta: {safe_text(gk.get('crosses_stopped'), 'Veri yok')}
Durdurulan Orta / 90: {format_number(gk.get('crosses_stopped_90'))}

Sweeper Aksiyonları: {safe_text(gk.get('sweeper_actions'), 'Veri yok')}
Sweeper Aksiyonları / 90: {format_number(gk.get('sweeper_actions_90'))}

Kaleci Tipi Yorumu:
{kaleci_tipi_yorumu_getir(gk)}

========================================
4. ALT SKORLAR
========================================

Şut Durdurma Skoru: %{format_number(sonuc['shot_stopping_score'])}
Gol Önleme Skoru: %{format_number(sonuc['goal_prevention_score'])}
Pas / Dağıtım Skoru: %{format_number(sonuc['distribution_score'])}
Ceza Sahası Hakimiyeti Skoru: %{format_number(sonuc['box_control_score'])}
Sweeper Keeper Skoru: %{format_number(sonuc['sweeper_score'])}
Güvenilirlik / Süreklilik Skoru: %{format_number(sonuc['reliability_score'])}

========================================
5. SAKATLIK ETKİSİ
========================================

Sakatlık Verisi Var mı: {evet_hayir(injury.get('available'))}
Sakatlık Risk Skoru: %{format_number(injury.get('injury_risk_score'))}
Sakatlık Seviyesi: {safe_text(injury.get('injury_risk_level'))}

Sakatlık Notu:
{safe_text(injury.get('note'))}

========================================
6. EKSİK VERİ NOTLARI
========================================
"""

    for note in sonuc["missing_data_notes"]:
        rapor += f"- {note}\n"

    rapor += """

========================================
7. KOÇ AI NOTU
========================================

Kaleci analizi diğer pozisyonlardan farklıdır.
Bu motor gol/asist yerine:
- kurtarış
- gol önleme
- PSxG farkı
- clean sheet
- pas dağıtımı
- ceza sahası hakimiyeti
- sweeper keeper davranışı
- süreklilik
- sakatlık riski

başlıklarına göre karar verir.

Eğer kaleci verisi yoksa:
57 - Futbolcu veri modeli v2 CSV şablonları ve veri import

Doldurulacak dosya:
data/v2_imports/goalkeeper_stats.csv

Bu analiz goalkeeper_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU KALECİ LİSTESİ
# ============================================================

def toplu_kaleci_analiz_listesi_olustur(limit=1000, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "goalkeeper_stats"):
            cursor.close()
            conn.close()

            return """
========================================
      KOÇ AI TOPLU KALECİ ANALİZ LİSTESİ
========================================

goalkeeper_stats tablosu bulunamadı.
Önce 56. menüyü çalıştır.
"""

        where_parts = []
        params = []

        if season is not None and str(season).strip() != "":
            where_parts.append("gs.season = %s")
            params.append(season)

        if competition is not None and str(competition).strip() != "":
            where_parts.append("gs.competition = %s")
            params.append(competition)

        where_sql = ""

        if len(where_parts) > 0:
            where_sql = "WHERE " + " AND ".join(where_parts)

        sql = """
            SELECT DISTINCT
                p.full_name,
                MAX(gs.minutes_played) AS max_minutes
            FROM goalkeeper_stats gs
            JOIN players p ON p.id = gs.player_id
        """ + where_sql + """
            GROUP BY p.full_name
            ORDER BY max_minutes DESC NULLS LAST
            LIMIT %s;
        """

        params.append(limit)

        cursor.execute(sql, tuple(params))

        players = cursor.fetchall()

        cursor.close()
        conn.close()

        sonuclar = []
        hata = 0

        for row in players:
            full_name = row[0]

            sonuc = kaleci_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                sonuclar.append(
                    {
                        "full_name": sonuc["full_name"],
                        "goalkeeper_score": sonuc["goalkeeper_score"],
                        "level_text": sonuc["level_text"],
                        "data_completeness": sonuc["data_completeness"],
                        "shot_stopping_score": sonuc["shot_stopping_score"],
                        "distribution_score": sonuc["distribution_score"],
                        "sweeper_score": sonuc["sweeper_score"],
                        "recommendation": sonuc["recommendation"]
                    }
                )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["goalkeeper_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU KALECİ ANALİZ LİSTESİ
========================================

İşlenen Kaleci Sayısı: {len(players)}
Başarılı Analiz: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN İYİ KALECİ PROFİLLERİ
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"Genel: %{format_number(item['goalkeeper_score'])} | "
                f"Şut Durdurma: %{format_number(item['shot_stopping_score'])} | "
                f"Pas: %{format_number(item['distribution_score'])} | "
                f"Sweeper: %{format_number(item['sweeper_score'])} | "
                f"Veri: %{format_number(item['data_completeness'])} | "
                f"{item['level_text']}\n"
            )

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Eğer liste boşsa goalkeeper_stats tablosunda veri yok demektir.

Kaleci verisi eklemek için:
57 - Futbolcu veri modeli v2 CSV şablonları ve veri import

Doldurulacak dosya:
data/v2_imports/goalkeeper_stats.csv
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU KALECİ ANALİZ LİSTESİ
========================================

Toplu kaleci analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def kaleci_analiz_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return kaleci_analiz_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_kaleci_analiz_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu kaleci analiz raporu
2 - Toplu kaleci analiz listesi
"""