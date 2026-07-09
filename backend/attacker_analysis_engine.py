from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - HÜCUM OYUNCUSU ANALİZ MOTORU V2
# ============================================================
# Kapsam:
# - winger  → kanat
# - striker → forvet / santrafor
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
# ANALİZ SONUÇ TABLOSU
# ============================================================

def hucum_analiz_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS attacker_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            position_group VARCHAR(50),
            attacker_score NUMERIC(6, 2),
            finishing_score NUMERIC(6, 2),
            shot_quality_score NUMERIC(6, 2),
            chance_creation_score NUMERIC(6, 2),
            dribbling_score NUMERIC(6, 2),
            link_play_score NUMERIC(6, 2),
            physical_threat_score NUMERIC(6, 2),
            reliability_score NUMERIC(6, 2),
            risk_score NUMERIC(6, 2),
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
        CREATE INDEX IF NOT EXISTS idx_attacker_assessments_player_id
        ON attacker_assessments(player_id);
        """
    )


def hucum_analiz_kaydet(cursor, sonuc):
    hucum_analiz_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO attacker_assessments (
            player_id,
            season,
            competition,
            position_group,
            attacker_score,
            finishing_score,
            shot_quality_score,
            chance_creation_score,
            dribbling_score,
            link_play_score,
            physical_threat_score,
            reliability_score,
            risk_score,
            data_completeness,
            level_text,
            recommendation,
            missing_data_notes,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """,
        (
            sonuc["player_id"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["position_group"],
            sonuc["attacker_score"],
            sonuc["finishing_score"],
            sonuc["shot_quality_score"],
            sonuc["chance_creation_score"],
            sonuc["dribbling_score"],
            sonuc["link_play_score"],
            sonuc["physical_threat_score"],
            sonuc["reliability_score"],
            sonuc["risk_score"],
            sonuc["data_completeness"],
            sonuc["level_text"],
            sonuc["recommendation"],
            sonuc["missing_data_notes_text"]
        )
    )


# ============================================================
# VERİ ÇEKME
# ============================================================

def hucum_stats_getir(cursor, player_id, season=None, competition=None):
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
            goals,
            assists,
            shots,
            shots_on_target,
            key_passes,
            successful_dribbles,
            pass_accuracy,
            tackles,
            interceptions,
            aerial_duels_won,
            xg,
            xa
        FROM player_stats
        WHERE """ + " AND ".join(where_parts) + """
        ORDER BY
            CASE
                WHEN COALESCE(xg, 0) > 0 OR COALESCE(xa, 0) > 0 THEN 0
                ELSE 1
            END,
            minutes_played DESC NULLS LAST
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))
    row = cursor.fetchone()

    if row is None:
        return {}

    minutes = safe_float(row[4])

    goals = safe_float(row[5])
    assists = safe_float(row[6])
    shots = safe_float(row[7])
    shots_on_target = safe_float(row[8])
    xg = safe_float(row[15])
    xa = safe_float(row[16])

    shot_accuracy = 0

    if shots > 0:
        shot_accuracy = shots_on_target / shots * 100

    goal_minus_xg = goals - xg
    assist_minus_xa = assists - xa

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": minutes,

        "goals": goals,
        "assists": assists,
        "shots": shots,
        "shots_on_target": shots_on_target,
        "key_passes": safe_float(row[9]),
        "successful_dribbles": safe_float(row[10]),
        "pass_accuracy": safe_float(row[11]),
        "tackles": safe_float(row[12]),
        "interceptions": safe_float(row[13]),
        "aerial_duels_won": safe_float(row[14]),
        "xg": xg,
        "xa": xa,

        "goals_90": per90(goals, minutes),
        "assists_90": per90(assists, minutes),
        "shots_90": per90(shots, minutes),
        "shots_on_target_90": per90(shots_on_target, minutes),
        "key_passes_90": per90(row[9], minutes),
        "successful_dribbles_90": per90(row[10], minutes),
        "tackles_90": per90(row[12], minutes),
        "interceptions_90": per90(row[13], minutes),
        "aerial_duels_won_90": per90(row[14], minutes),
        "xg_90": per90(xg, minutes),
        "xa_90": per90(xa, minutes),

        "shot_accuracy": shot_accuracy,
        "goal_minus_xg": goal_minus_xg,
        "assist_minus_xa": assist_minus_xa,
        "goal_contribution": goals + assists,
        "goal_contribution_90": per90(goals + assists, minutes),
        "xg_xa": xg + xa,
        "xg_xa_90": per90(xg + xa, minutes)
    }


def fiziksel_profil_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_physical_profiles"):
        return {}

    cursor.execute(
        """
        SELECT
            speed_score,
            stamina_score,
            strength_score,
            agility_score,
            jumping_score
        FROM player_physical_profiles
        WHERE player_id = %s
        LIMIT 1;
        """,
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return {}

    return {
        "speed_score": safe_float(row[0]),
        "stamina_score": safe_float(row[1]),
        "strength_score": safe_float(row[2]),
        "agility_score": safe_float(row[3]),
        "jumping_score": safe_float(row[4])
    }


def disiplin_riski_getir(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "player_discipline"):
        return {
            "available": False,
            "discipline_risk_score": 0,
            "note": "Disiplin verisi yok."
        }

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
            yellow_cards,
            red_cards,
            fouls_committed,
            suspensions
        FROM player_discipline
        WHERE """ + " AND ".join(where_parts) + """
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))
    row = cursor.fetchone()

    if row is None:
        return {
            "available": False,
            "discipline_risk_score": 0,
            "note": "Disiplin verisi yok."
        }

    yellow = safe_float(row[0])
    red = safe_float(row[1])
    fouls = safe_float(row[2])
    suspensions = safe_float(row[3])

    risk = yellow * 3 + red * 18 + fouls * 0.35 + suspensions * 12
    risk = clamp(risk, 0, 100)

    return {
        "available": True,
        "yellow_cards": yellow,
        "red_cards": red,
        "fouls_committed": fouls,
        "suspensions": suspensions,
        "discipline_risk_score": risk,
        "note": "Disiplin verisi bulundu."
    }


def sakatlik_riski_getir(player_name):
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
                "risk_level": "Veri yok",
                "note": "Sakatlık verisi alınamadı."
            }

        return {
            "available": sonuc.get("injury_count", 0) > 0,
            "injury_risk_score": safe_float(sonuc.get("risk_score")),
            "risk_level": safe_text(sonuc.get("risk_level")),
            "note": safe_text(sonuc.get("transfer_impact"))
        }

    except Exception as e:
        return {
            "available": False,
            "injury_risk_score": 0,
            "risk_level": "Veri yok",
            "note": "Sakatlık motoru çalıştırılamadı: " + repr(e)
        }


def finansal_risk_getir(player_name, season=None, competition=None):
    try:
        from financial_value_engine import oyuncu_maliyet_deger_analizi_getir

        sonuc = oyuncu_maliyet_deger_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        if not sonuc.get("found", False):
            return {
                "available": False,
                "financial_risk_score": 0,
                "value_score": 0,
                "note": "Finansal veri alınamadı."
            }

        return {
            "available": sonuc.get("cost_data_available", False),
            "financial_risk_score": safe_float(sonuc.get("financial_risk_score")),
            "value_score": safe_float(sonuc.get("value_score")),
            "note": safe_text(sonuc.get("recommendation"))
        }

    except Exception as e:
        return {
            "available": False,
            "financial_risk_score": 0,
            "value_score": 0,
            "note": "Finansal motor çalıştırılamadı: " + repr(e)
        }


# ============================================================
# SKORLAMA
# ============================================================

def dakika_skoru(minutes):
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


def goal_score(value):
    return clamp(safe_float(value) / 0.65 * 100, 0, 100)


def xg_score(value):
    return clamp(safe_float(value) / 0.65 * 100, 0, 100)


def assist_score(value):
    return clamp(safe_float(value) / 0.40 * 100, 0, 100)


def xa_score(value):
    return clamp(safe_float(value) / 0.40 * 100, 0, 100)


def shot_score(value):
    return clamp(safe_float(value) / 4.0 * 100, 0, 100)


def shot_on_target_score(value):
    return clamp(safe_float(value) / 1.8 * 100, 0, 100)


def shot_accuracy_score(value):
    return clamp(safe_float(value) / 55 * 100, 0, 100)


def key_pass_score(value):
    return clamp(safe_float(value) / 2.5 * 100, 0, 100)


def dribble_score(value):
    return clamp(safe_float(value) / 3.5 * 100, 0, 100)


def pass_score(value):
    return clamp(safe_float(value) / 88 * 100, 0, 100)


def aerial_score(value):
    return clamp(safe_float(value) / 3.5 * 100, 0, 100)


def goal_minus_xg_score(value):
    value = safe_float(value)

    # -8 kötü, +8 çok iyi.
    score = ((value + 8) / 16) * 100

    return clamp(score, 0, 100)


def assist_minus_xa_score(value):
    value = safe_float(value)

    # -6 kötü, +6 çok iyi.
    score = ((value + 6) / 12) * 100

    return clamp(score, 0, 100)


def physical_score(value):
    value = safe_float(value)

    if value <= 0:
        return None

    return clamp(value, 0, 100)


def inverse_risk_score(risk, available):
    if not available:
        return 55

    return clamp(100 - safe_float(risk), 0, 100)


def hucum_seviye_getir(score, position_group):
    score = safe_float(score)

    if position_group == "winger":
        if score >= 85:
            return "Elit kanat profili"
        if score >= 75:
            return "Çok güçlü kanat profili"
        if score >= 65:
            return "Güçlü / üretken kanat profili"
        if score >= 55:
            return "İzlenebilir kanat profili"
        return "Zayıf veya veri yetersiz kanat profili"

    if position_group == "striker":
        if score >= 85:
            return "Elit forvet profili"
        if score >= 75:
            return "Çok güçlü forvet profili"
        if score >= 65:
            return "Güçlü / gol tehdidi yüksek forvet profili"
        if score >= 55:
            return "İzlenebilir forvet profili"
        return "Zayıf veya veri yetersiz forvet profili"

    if score >= 75:
        return "Güçlü hücum profili"

    if score >= 60:
        return "İzlenebilir hücum profili"

    return "Hücum analizi için zayıf veya veri yetersiz profil"


def hucum_karari_getir(score, data_completeness, position_group):
    if position_group not in ["winger", "striker"]:
        return "Oyuncunun pozisyonu kanat veya forvet görünmüyor. Hücum analizi dikkatli yorumlanmalı."

    if data_completeness < 50:
        return "Veri eksikliği yüksek. Hücum oyuncusu hakkında kesin karar verilmemeli."

    if score >= 82:
        return "Transfer listesine alınabilecek çok güçlü hücum profili."

    if score >= 72:
        return "Güçlü hücum adayı. Takım ihtiyacına göre detaylı izlenebilir."

    if score >= 62:
        return "İzlenebilir hücum adayı. Alternatiflerle karşılaştırılmalı."

    if score >= 52:
        return "Rotasyon / gelişim profili olabilir."

    return "Hücum profili zayıf veya veri güveni düşük."


def hucum_tipi_yorumu(position_group, stats, physical):
    yorumlar = []

    if position_group == "winger":
        if safe_float(stats.get("successful_dribbles_90")) >= 2.0:
            yorumlar.append("Adam eksiltme ve bire bir tehdit tarafında güçlü sinyal var.")
        else:
            yorumlar.append("Dribbling / bire bir tehdit verisi sınırlı veya düşük.")

        if safe_float(stats.get("xa_90")) >= 0.18 or safe_float(stats.get("key_passes_90")) >= 1.5:
            yorumlar.append("Yaratıcı pas ve asist hazırlama katkısı iyi görünüyor.")
        else:
            yorumlar.append("Yaratıcılık verisi sınırlı.")

        if safe_float(stats.get("goals_90")) >= 0.35 or safe_float(stats.get("xg_90")) >= 0.35:
            yorumlar.append("Kanattan gol tehdidi oluşturabiliyor.")
        else:
            yorumlar.append("Gol tehdidi tarafı izlenmeli.")

    elif position_group == "striker":
        if safe_float(stats.get("xg_90")) >= 0.45:
            yorumlar.append("Ceza sahası içinde pozisyona girme sinyali güçlü.")
        else:
            yorumlar.append("xG üretimi sınırlı veya veri eksik.")

        if safe_float(stats.get("goals_90")) >= 0.45:
            yorumlar.append("Gol üretimi forvet rolü için güçlü görünüyor.")
        else:
            yorumlar.append("Gol üretimi izlenmeli.")

        if safe_float(stats.get("shots_on_target_90")) >= 1.2:
            yorumlar.append("İsabetli şut üretimi iyi seviyede.")
        else:
            yorumlar.append("İsabetli şut üretimi düşük veya veri eksik.")

        if safe_float(stats.get("aerial_duels_won_90")) >= 1.5:
            yorumlar.append("Hava topu ve hedef santrafor katkısı verebilir.")
        else:
            yorumlar.append("Hava topu / hedef oyuncu sinyali sınırlı.")

    else:
        yorumlar.append("Oyuncu net olarak kanat veya forvet sınıfında görünmüyor.")

    if safe_float(physical.get("speed_score")) >= 75:
        yorumlar.append("Hız verisi hücum rolü için olumlu.")
    elif len(physical) == 0:
        yorumlar.append("Fiziksel profil verisi olmadığı için hız/patlayıcılık yorumu düşük güvenli.")

    return "\n".join(["- " + item for item in yorumlar])


def eksik_veri_notlari_olustur(stats, physical, injury, discipline, financial, position_group):
    notes = []

    if len(stats) == 0:
        notes.append("player_stats verisi yok.")

    if safe_float(stats.get("minutes_played")) <= 0:
        notes.append("Dakika verisi yok.")

    if safe_float(stats.get("goals")) <= 0:
        notes.append("Gol verisi yok veya 0.")

    if safe_float(stats.get("xg")) <= 0:
        notes.append("xG verisi yok veya 0.")

    if safe_float(stats.get("shots")) <= 0:
        notes.append("Şut verisi yok veya 0.")

    if safe_float(stats.get("shots_on_target")) <= 0:
        notes.append("İsabetli şut verisi yok veya 0.")

    if position_group == "winger":
        if safe_float(stats.get("successful_dribbles")) <= 0:
            notes.append("Kanat için dribbling verisi yok veya 0.")

        if safe_float(stats.get("key_passes")) <= 0:
            notes.append("Kanat için key pass verisi yok veya 0.")

        if safe_float(stats.get("xa")) <= 0:
            notes.append("Kanat için xA verisi yok veya 0.")

    if position_group == "striker":
        if safe_float(stats.get("aerial_duels_won")) <= 0:
            notes.append("Forvet için hava topu verisi yok veya 0.")

    if len(physical) == 0:
        notes.append("Fiziksel profil verisi yok.")

    if not injury.get("available"):
        notes.append("Sakatlık geçmişi verisi yok.")

    if not discipline.get("available"):
        notes.append("Disiplin / kart verisi yok.")

    if not financial.get("available"):
        notes.append("Finansal maliyet verisi yok.")

    if position_group not in ["winger", "striker"]:
        notes.append("Oyuncu pozisyonu kanat veya forvet değil. Hücum analizi düşük güvenle yorumlanmalı.")

    if len(notes) == 0:
        notes.append("Hücum analizi için kritik eksik veri görünmüyor.")

    return notes


def data_completeness_hesapla(stats, physical, injury, discipline, financial, position_group):
    checks = []

    checks.append(len(stats) > 0)
    checks.append(safe_float(stats.get("minutes_played")) > 0)
    checks.append(safe_float(stats.get("goals")) > 0)
    checks.append(safe_float(stats.get("xg")) > 0)
    checks.append(safe_float(stats.get("shots")) > 0)
    checks.append(safe_float(stats.get("shots_on_target")) > 0)

    if position_group == "winger":
        checks.append(safe_float(stats.get("successful_dribbles")) > 0)
        checks.append(safe_float(stats.get("key_passes")) > 0)
        checks.append(safe_float(stats.get("xa")) > 0)

    if position_group == "striker":
        checks.append(safe_float(stats.get("aerial_duels_won")) > 0)

    checks.append(len(physical) > 0)
    checks.append(injury.get("available"))
    checks.append(discipline.get("available"))
    checks.append(financial.get("available"))

    total = len(checks)
    positive = len([item for item in checks if item])

    if total <= 0:
        return 0

    return positive / total * 100


# ============================================================
# ANA ANALİZ
# ============================================================

def hucum_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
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

        stats = hucum_stats_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        physical = fiziksel_profil_getir(
            cursor,
            oyuncu["id"]
        )

        discipline = disiplin_riski_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        injury = sakatlik_riski_getir(
            oyuncu["full_name"]
        )

        financial = finansal_risk_getir(
            oyuncu["full_name"],
            season,
            competition
        )

        final_season = safe_text(stats.get("season"), safe_text(season, "Bilinmiyor"))
        final_competition = safe_text(stats.get("competition"), safe_text(competition, "Bilinmiyor"))

        goal_s = goal_score(stats.get("goals_90"))
        xg_s = xg_score(stats.get("xg_90"))
        assist_s = assist_score(stats.get("assists_90"))
        xa_s = xa_score(stats.get("xa_90"))
        shot_s = shot_score(stats.get("shots_90"))
        shot_target_s = shot_on_target_score(stats.get("shots_on_target_90"))
        shot_acc_s = shot_accuracy_score(stats.get("shot_accuracy"))
        key_s = key_pass_score(stats.get("key_passes_90"))
        dribble_s = dribble_score(stats.get("successful_dribbles_90"))
        pass_s = pass_score(stats.get("pass_accuracy"))
        aerial_s = aerial_score(stats.get("aerial_duels_won_90"))
        g_minus_xg_s = goal_minus_xg_score(stats.get("goal_minus_xg"))
        a_minus_xa_s = assist_minus_xa_score(stats.get("assist_minus_xa"))
        minute_s = dakika_skoru(stats.get("minutes_played"))

        speed_s = physical_score(physical.get("speed_score"))
        stamina_s = physical_score(physical.get("stamina_score"))
        strength_s = physical_score(physical.get("strength_score"))
        agility_s = physical_score(physical.get("agility_score"))
        jumping_s = physical_score(physical.get("jumping_score"))

        if speed_s is None:
            speed_s = 55

        if stamina_s is None:
            stamina_s = 55

        if strength_s is None:
            strength_s = 55

        if agility_s is None:
            agility_s = 55

        if jumping_s is None:
            jumping_s = 55

        injury_inverse = inverse_risk_score(
            injury.get("injury_risk_score"),
            injury.get("available")
        )

        discipline_inverse = inverse_risk_score(
            discipline.get("discipline_risk_score"),
            discipline.get("available")
        )

        financial_inverse = inverse_risk_score(
            financial.get("financial_risk_score"),
            financial.get("available")
        )

        # --------------------------------------------------------
        # KANAT
        # --------------------------------------------------------
        if position_group == "winger":
            finishing_score = (
                goal_s * 0.40
                + xg_s * 0.30
                + shot_target_s * 0.20
                + g_minus_xg_s * 0.10
            )

            shot_quality_score = (
                shot_target_s * 0.45
                + shot_acc_s * 0.30
                + xg_s * 0.25
            )

            chance_creation_score = (
                xa_s * 0.35
                + key_s * 0.30
                + assist_s * 0.25
                + a_minus_xa_s * 0.10
            )

            dribbling_score_final = (
                dribble_s * 0.50
                + speed_s * 0.25
                + agility_s * 0.25
            )

            link_play_score = (
                pass_s * 0.35
                + key_s * 0.35
                + assist_s * 0.30
            )

            physical_threat_score = (
                speed_s * 0.35
                + agility_s * 0.30
                + stamina_s * 0.20
                + strength_s * 0.15
            )

            reliability_score = (
                minute_s * 0.40
                + injury_inverse * 0.30
                + stamina_s * 0.20
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.45
                + discipline_inverse * 0.20
                + financial_inverse * 0.35
            )

            attacker_score = (
                finishing_score * 0.22
                + chance_creation_score * 0.24
                + dribbling_score_final * 0.20
                + shot_quality_score * 0.12
                + link_play_score * 0.10
                + physical_threat_score * 0.07
                + reliability_score * 0.05
            )

        # --------------------------------------------------------
        # FORVET / SANTRAFOR
        # --------------------------------------------------------
        elif position_group == "striker":
            finishing_score = (
                goal_s * 0.42
                + xg_s * 0.32
                + shot_target_s * 0.16
                + g_minus_xg_s * 0.10
            )

            shot_quality_score = (
                xg_s * 0.35
                + shot_target_s * 0.35
                + shot_acc_s * 0.20
                + shot_s * 0.10
            )

            chance_creation_score = (
                assist_s * 0.35
                + xa_s * 0.35
                + key_s * 0.20
                + a_minus_xa_s * 0.10
            )

            dribbling_score_final = (
                dribble_s * 0.45
                + strength_s * 0.20
                + agility_s * 0.20
                + speed_s * 0.15
            )

            link_play_score = (
                pass_s * 0.30
                + key_s * 0.25
                + assist_s * 0.25
                + strength_s * 0.20
            )

            physical_threat_score = (
                aerial_s * 0.30
                + strength_s * 0.25
                + jumping_s * 0.20
                + speed_s * 0.15
                + stamina_s * 0.10
            )

            reliability_score = (
                minute_s * 0.45
                + injury_inverse * 0.30
                + stamina_s * 0.15
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.45
                + discipline_inverse * 0.20
                + financial_inverse * 0.35
            )

            attacker_score = (
                finishing_score * 0.34
                + shot_quality_score * 0.18
                + physical_threat_score * 0.14
                + link_play_score * 0.12
                + chance_creation_score * 0.10
                + reliability_score * 0.12
            )

        # --------------------------------------------------------
        # HÜCUM DIŞI OYUNCU
        # --------------------------------------------------------
        else:
            finishing_score = (
                goal_s * 0.35
                + xg_s * 0.30
                + shot_target_s * 0.20
                + g_minus_xg_s * 0.15
            )

            shot_quality_score = (
                shot_target_s * 0.40
                + shot_acc_s * 0.30
                + xg_s * 0.30
            )

            chance_creation_score = (
                xa_s * 0.35
                + key_s * 0.30
                + assist_s * 0.25
                + a_minus_xa_s * 0.10
            )

            dribbling_score_final = (
                dribble_s * 0.45
                + speed_s * 0.25
                + agility_s * 0.30
            )

            link_play_score = (
                pass_s * 0.40
                + key_s * 0.35
                + assist_s * 0.25
            )

            physical_threat_score = (
                speed_s * 0.25
                + strength_s * 0.20
                + jumping_s * 0.20
                + agility_s * 0.20
                + stamina_s * 0.15
            )

            reliability_score = (
                minute_s * 0.40
                + injury_inverse * 0.30
                + stamina_s * 0.20
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.45
                + discipline_inverse * 0.20
                + financial_inverse * 0.35
            )

            attacker_score = (
                finishing_score * 0.25
                + chance_creation_score * 0.20
                + dribbling_score_final * 0.17
                + shot_quality_score * 0.13
                + link_play_score * 0.10
                + physical_threat_score * 0.08
                + reliability_score * 0.07
            )

            attacker_score = attacker_score * 0.75

        attacker_score = clamp(attacker_score)
        risk_score = clamp(risk_score)

        data_completeness = data_completeness_hesapla(
            stats,
            physical,
            injury,
            discipline,
            financial,
            position_group
        )

        missing_notes = eksik_veri_notlari_olustur(
            stats,
            physical,
            injury,
            discipline,
            financial,
            position_group
        )

        level_text = hucum_seviye_getir(
            attacker_score,
            position_group
        )

        recommendation = hucum_karari_getir(
            attacker_score,
            data_completeness,
            position_group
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

            "stats": stats,
            "physical": physical,
            "injury": injury,
            "discipline": discipline,
            "financial": financial,

            "goal_score": clamp(goal_s),
            "xg_score": clamp(xg_s),
            "assist_score": clamp(assist_s),
            "xa_score": clamp(xa_s),
            "shot_score": clamp(shot_s),
            "shot_on_target_score": clamp(shot_target_s),
            "shot_accuracy_score": clamp(shot_acc_s),
            "key_pass_score": clamp(key_s),
            "dribble_score_raw": clamp(dribble_s),
            "pass_score": clamp(pass_s),
            "aerial_score": clamp(aerial_s),
            "minutes_score": clamp(minute_s),

            "finishing_score": clamp(finishing_score),
            "shot_quality_score": clamp(shot_quality_score),
            "chance_creation_score": clamp(chance_creation_score),
            "dribbling_score": clamp(dribbling_score_final),
            "link_play_score": clamp(link_play_score),
            "physical_threat_score": clamp(physical_threat_score),
            "reliability_score": clamp(reliability_score),
            "risk_score": risk_score,

            "attacker_score": attacker_score,
            "data_completeness": data_completeness,
            "level_text": level_text,
            "recommendation": recommendation,

            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            hucum_analiz_kaydet(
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
            "message": "Hücum analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def hucum_analiz_raporu_olustur(player_name, season=None, competition=None):
    sonuc = hucum_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI HÜCUM OYUNCUSU ANALİZ RAPORU V2
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    stats = sonuc["stats"]
    physical = sonuc["physical"]
    injury = sonuc["injury"]
    discipline = sonuc["discipline"]
    financial = sonuc["financial"]

    rapor = f"""
========================================
      KOÇ AI HÜCUM OYUNCUSU ANALİZ RAPORU V2
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

========================================
1. GENEL HÜCUM SONUCU
========================================

Hücum Genel Skoru: %{format_number(sonuc['attacker_score'])}
Seviye: {sonuc['level_text']}
Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

KOÇ AI Kararı:
{sonuc['recommendation']}

========================================
2. TEMEL HÜCUM METRİKLERİ
========================================

Maç: {safe_text(stats.get('appearances'), 'Veri yok')}
İlk 11: {safe_text(stats.get('starts'), 'Veri yok')}
Dakika: {safe_text(stats.get('minutes_played'), 'Veri yok')}

Gol: {safe_text(stats.get('goals'), 'Veri yok')}
Asist: {safe_text(stats.get('assists'), 'Veri yok')}
Gol Katkısı / 90: {format_number(stats.get('goal_contribution_90'))}

xG: {format_number(stats.get('xg'))}
xA: {format_number(stats.get('xa'))}
xG / 90: {format_number(stats.get('xg_90'))}
xA / 90: {format_number(stats.get('xa_90'))}

Gol - xG: {format_number(stats.get('goal_minus_xg'))}
Asist - xA: {format_number(stats.get('assist_minus_xa'))}

========================================
3. ŞUT VE ÜRETİM
========================================

Şut: {safe_text(stats.get('shots'), 'Veri yok')}
Şut / 90: {format_number(stats.get('shots_90'))}

İsabetli Şut: {safe_text(stats.get('shots_on_target'), 'Veri yok')}
İsabetli Şut / 90: {format_number(stats.get('shots_on_target_90'))}

Şut İsabet Oranı: %{format_number(stats.get('shot_accuracy'))}

Key Pass: {safe_text(stats.get('key_passes'), 'Veri yok')}
Key Pass / 90: {format_number(stats.get('key_passes_90'))}

Başarılı Dribbling: {safe_text(stats.get('successful_dribbles'), 'Veri yok')}
Dribbling / 90: {format_number(stats.get('successful_dribbles_90'))}

Hava Topu Kazanma / 90: {format_number(stats.get('aerial_duels_won_90'))}
Pas İsabeti: %{format_number(stats.get('pass_accuracy'))}

========================================
4. ALT SKORLAR
========================================

Bitiricilik Skoru: %{format_number(sonuc['finishing_score'])}
Şut Kalitesi Skoru: %{format_number(sonuc['shot_quality_score'])}
Şans Üretme Skoru: %{format_number(sonuc['chance_creation_score'])}
Dribbling / Bire Bir Skoru: %{format_number(sonuc['dribbling_score'])}
Bağlantı Oyunu Skoru: %{format_number(sonuc['link_play_score'])}
Fiziksel Tehdit Skoru: %{format_number(sonuc['physical_threat_score'])}
Güvenilirlik / Süreklilik Skoru: %{format_number(sonuc['reliability_score'])}
Risk Skoru: %{format_number(sonuc['risk_score'])}

========================================
5. FİZİKSEL PROFİL
========================================

Fiziksel Profil Var mı: {evet_hayir(len(physical) > 0)}

Hız: {safe_text(physical.get('speed_score'), 'Veri yok')}
Stamina: {safe_text(physical.get('stamina_score'), 'Veri yok')}
Güç: {safe_text(physical.get('strength_score'), 'Veri yok')}
Çeviklik: {safe_text(physical.get('agility_score'), 'Veri yok')}
Zıplama: {safe_text(physical.get('jumping_score'), 'Veri yok')}

========================================
6. RİSK KATMANI
========================================

Sakatlık Verisi Var mı: {evet_hayir(injury.get('available'))}
Sakatlık Risk Skoru: %{format_number(injury.get('injury_risk_score'))}
Sakatlık Seviyesi: {safe_text(injury.get('risk_level'))}
Sakatlık Notu: {safe_text(injury.get('note'))}

Disiplin Verisi Var mı: {evet_hayir(discipline.get('available'))}
Disiplin Risk Skoru: %{format_number(discipline.get('discipline_risk_score'))}
Disiplin Notu: {safe_text(discipline.get('note'))}

Finansal Veri Var mı: {evet_hayir(financial.get('available'))}
Finansal Risk Skoru: %{format_number(financial.get('financial_risk_score'))}
Finansal Değer Skoru: %{format_number(financial.get('value_score'))}
Finansal Not: {safe_text(financial.get('note'))}

========================================
7. HÜCUM TİPİ YORUMU
========================================

{hucum_tipi_yorumu(sonuc['position_group'], stats, physical)}

========================================
8. EKSİK VERİ NOTLARI
========================================
"""

    for note in sonuc["missing_data_notes"]:
        rapor += f"- {note}\n"

    rapor += """

========================================
9. KOÇ AI NOTU
========================================

Bu motor hücum oyuncularını tek tip değerlendirmez.

Kanat için:
- dribbling
- xA
- key pass
- hız / çeviklik
- gol katkısı

Forvet için:
- gol
- xG
- isabetli şut
- ceza sahası tehdidi
- hava topu / fiziksel tehdit
- süreklilik

daha kritik kabul edilir.

Bu analiz attacker_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU HÜCUM LİSTESİ
# ============================================================

def toplu_hucum_analiz_listesi_olustur(limit=1000, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, full_name
            FROM players
            ORDER BY id ASC
            LIMIT %s;
            """,
            (limit,)
        )

        players = cursor.fetchall()

        cursor.close()
        conn.close()

        sonuclar = []
        hata = 0

        for row in players:
            full_name = row[1]

            sonuc = hucum_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                if sonuc.get("position_group") in ["winger", "striker"]:
                    sonuclar.append(
                        {
                            "full_name": sonuc["full_name"],
                            "position_group": sonuc["position_group"],
                            "attacker_score": sonuc["attacker_score"],
                            "finishing_score": sonuc["finishing_score"],
                            "chance_creation_score": sonuc["chance_creation_score"],
                            "dribbling_score": sonuc["dribbling_score"],
                            "shot_quality_score": sonuc["shot_quality_score"],
                            "risk_score": sonuc["risk_score"],
                            "data_completeness": sonuc["data_completeness"],
                            "level_text": sonuc["level_text"]
                        }
                    )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["attacker_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU HÜCUM ANALİZ LİSTESİ V2
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Hücumcu Olarak Sınıflanan Oyuncu: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN İYİ HÜCUM PROFİLLERİ
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Genel: %{format_number(item['attacker_score'])} | "
                f"Bitiricilik: %{format_number(item['finishing_score'])} | "
                f"Yaratıcılık: %{format_number(item['chance_creation_score'])} | "
                f"Dribbling: %{format_number(item['dribbling_score'])} | "
                f"Şut: %{format_number(item['shot_quality_score'])} | "
                f"Risk: %{format_number(item['risk_score'])} | "
                f"Veri: %{format_number(item['data_completeness'])} | "
                f"{item['level_text']}\n"
            )

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Eğer liste boş veya beklenenden azsa:
- 58 ile pozisyon sınıflandırma yapılmalı.
- 57 ile player_positions.csv dosyasına manuel pozisyon girilebilir.
- Hücum verileri player_stats içindeki gol, asist, xG, xA, şut, key pass ve dribbling alanlarından gelir.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU HÜCUM ANALİZ LİSTESİ V2
========================================

Toplu hücum analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def hucum_analiz_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return hucum_analiz_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_hucum_analiz_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu hücum analiz raporu v2
2 - Toplu hücum analiz listesi v2
"""