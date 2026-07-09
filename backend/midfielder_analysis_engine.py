from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - ORTA SAHA OYUNCUSU ANALİZ MOTORU
# ============================================================
# Kapsam:
# - defensive_midfielder  → 6 numara / ön libero
# - central_midfielder    → 8 numara / merkez orta saha
# - attacking_midfielder  → 10 numara / ofansif orta saha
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

def orta_saha_analiz_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS midfielder_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            position_group VARCHAR(50),
            midfielder_score NUMERIC(6, 2),
            ball_winning_score NUMERIC(6, 2),
            passing_control_score NUMERIC(6, 2),
            creativity_score NUMERIC(6, 2),
            progression_score NUMERIC(6, 2),
            attacking_output_score NUMERIC(6, 2),
            defensive_balance_score NUMERIC(6, 2),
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
        CREATE INDEX IF NOT EXISTS idx_midfielder_assessments_player_id
        ON midfielder_assessments(player_id);
        """
    )


def orta_saha_analiz_kaydet(cursor, sonuc):
    orta_saha_analiz_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO midfielder_assessments (
            player_id,
            season,
            competition,
            position_group,
            midfielder_score,
            ball_winning_score,
            passing_control_score,
            creativity_score,
            progression_score,
            attacking_output_score,
            defensive_balance_score,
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
            sonuc["midfielder_score"],
            sonuc["ball_winning_score"],
            sonuc["passing_control_score"],
            sonuc["creativity_score"],
            sonuc["progression_score"],
            sonuc["attacking_output_score"],
            sonuc["defensive_balance_score"],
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

def orta_saha_stats_getir(cursor, player_id, season=None, competition=None):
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
            clearances,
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
    xg = safe_float(row[16])
    xa = safe_float(row[17])

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": minutes,

        "goals": goals,
        "assists": assists,
        "shots": safe_float(row[7]),
        "shots_on_target": safe_float(row[8]),
        "key_passes": safe_float(row[9]),
        "successful_dribbles": safe_float(row[10]),
        "pass_accuracy": safe_float(row[11]),
        "tackles": safe_float(row[12]),
        "interceptions": safe_float(row[13]),
        "clearances": safe_float(row[14]),
        "aerial_duels_won": safe_float(row[15]),
        "xg": xg,
        "xa": xa,

        "goals_90": per90(goals, minutes),
        "assists_90": per90(assists, minutes),
        "shots_90": per90(row[7], minutes),
        "shots_on_target_90": per90(row[8], minutes),
        "key_passes_90": per90(row[9], minutes),
        "successful_dribbles_90": per90(row[10], minutes),
        "tackles_90": per90(row[12], minutes),
        "interceptions_90": per90(row[13], minutes),
        "clearances_90": per90(row[14], minutes),
        "aerial_duels_won_90": per90(row[15], minutes),
        "xg_90": per90(xg, minutes),
        "xa_90": per90(xa, minutes),
        "goal_contribution": goals + assists,
        "goal_contribution_90": per90(goals + assists, minutes),
        "xg_xa": xg + xa,
        "xg_xa_90": per90(xg + xa, minutes),
        "tackles_interceptions": safe_float(row[12]) + safe_float(row[13]),
        "tackles_interceptions_90": per90(safe_float(row[12]) + safe_float(row[13]), minutes)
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


def pass_score(value):
    return clamp(safe_float(value) / 90 * 100, 0, 100)


def key_pass_score(value):
    return clamp(safe_float(value) / 2.5 * 100, 0, 100)


def assist_score(value):
    return clamp(safe_float(value) / 0.35 * 100, 0, 100)


def xa_score(value):
    return clamp(safe_float(value) / 0.35 * 100, 0, 100)


def xg_score(value):
    return clamp(safe_float(value) / 0.35 * 100, 0, 100)


def goal_score(value):
    return clamp(safe_float(value) / 0.35 * 100, 0, 100)


def shot_score(value):
    return clamp(safe_float(value) / 2.5 * 100, 0, 100)


def dribble_score(value):
    return clamp(safe_float(value) / 3.0 * 100, 0, 100)


def tackle_score(value):
    return clamp(safe_float(value) / 3.5 * 100, 0, 100)


def interception_score(value):
    return clamp(safe_float(value) / 2.8 * 100, 0, 100)


def clearance_score(value):
    return clamp(safe_float(value) / 4.0 * 100, 0, 100)


def aerial_score(value):
    return clamp(safe_float(value) / 3.0 * 100, 0, 100)


def physical_score(value):
    value = safe_float(value)

    if value <= 0:
        return None

    return clamp(value, 0, 100)


def inverse_risk_score(risk, available):
    if not available:
        return 55

    return clamp(100 - safe_float(risk), 0, 100)


def orta_saha_seviye_getir(score, position_group):
    score = safe_float(score)

    if position_group == "defensive_midfielder":
        if score >= 85:
            return "Elit 6 numara / ön libero profili"
        if score >= 75:
            return "Çok güçlü 6 numara profili"
        if score >= 65:
            return "Güçlü / güvenilir ön libero profili"
        if score >= 55:
            return "İzlenebilir ön libero profili"
        return "Zayıf veya veri yetersiz ön libero profili"

    if position_group == "central_midfielder":
        if score >= 85:
            return "Elit merkez orta saha profili"
        if score >= 75:
            return "Çok güçlü 8 numara profili"
        if score >= 65:
            return "Güçlü / dengeli merkez orta saha profili"
        if score >= 55:
            return "İzlenebilir merkez orta saha profili"
        return "Zayıf veya veri yetersiz merkez orta saha profili"

    if position_group == "attacking_midfielder":
        if score >= 85:
            return "Elit 10 numara / ofansif orta saha profili"
        if score >= 75:
            return "Çok güçlü yaratıcı orta saha profili"
        if score >= 65:
            return "Güçlü / yaratıcı ofansif orta saha profili"
        if score >= 55:
            return "İzlenebilir ofansif orta saha profili"
        return "Zayıf veya veri yetersiz ofansif orta saha profili"

    if score >= 75:
        return "Güçlü orta saha profili"

    if score >= 60:
        return "İzlenebilir orta saha profili"

    return "Orta saha analizi için zayıf veya veri yetersiz profil"


def orta_saha_karari_getir(score, data_completeness, position_group):
    if position_group not in ["defensive_midfielder", "central_midfielder", "attacking_midfielder"]:
        return "Oyuncunun pozisyonu orta saha görünmüyor. Orta saha analizi dikkatli yorumlanmalı."

    if data_completeness < 50:
        return "Veri eksikliği yüksek. Orta saha oyuncusu hakkında kesin karar verilmemeli."

    if score >= 80:
        return "Transfer listesine alınabilecek güçlü orta saha profili."

    if score >= 70:
        return "Güçlü aday. Takım ihtiyacına göre detaylı izlenebilir."

    if score >= 60:
        return "İzlenebilir orta saha adayı. Alternatiflerle karşılaştırılmalı."

    if score >= 50:
        return "Rotasyon / gelişim profili olabilir."

    return "Orta saha profili zayıf veya veri güveni düşük."


def orta_saha_tipi_yorumu(position_group, stats, physical):
    yorumlar = []

    if position_group == "defensive_midfielder":
        if safe_float(stats.get("tackles_interceptions_90")) >= 4.0:
            yorumlar.append("Top kazanma ve alan kapatma tarafında güçlü sinyal var.")
        else:
            yorumlar.append("Top kazanma verisi sınırlı veya düşük.")

        if safe_float(stats.get("pass_accuracy")) >= 85:
            yorumlar.append("Pas güvenliği ön libero rolü için iyi görünüyor.")
        else:
            yorumlar.append("Pas güvenliği tarafı izlenmeli.")

        if safe_float(stats.get("clearances_90")) >= 1.5 or safe_float(stats.get("aerial_duels_won_90")) >= 1.5:
            yorumlar.append("Savunma hattına destek ve fiziksel temas sinyali var.")
        else:
            yorumlar.append("Fiziksel savunma destek verisi sınırlı.")

    elif position_group == "central_midfielder":
        if safe_float(stats.get("pass_accuracy")) >= 84:
            yorumlar.append("Merkezde pas sirkülasyonu için güvenli profil.")
        else:
            yorumlar.append("Pas kontrol tarafı izlenmeli.")

        if safe_float(stats.get("key_passes_90")) >= 1.2 or safe_float(stats.get("xa_90")) >= 0.12:
            yorumlar.append("Yaratıcı pas ve ileri bağlantı katkısı var.")
        else:
            yorumlar.append("Yaratıcılık verisi sınırlı.")

        if safe_float(stats.get("tackles_interceptions_90")) >= 3.0:
            yorumlar.append("İki yönlü orta saha sinyali var.")
        else:
            yorumlar.append("Savunma katkısı düşük veya eksik.")

    elif position_group == "attacking_midfielder":
        if safe_float(stats.get("key_passes_90")) >= 1.8 or safe_float(stats.get("xa_90")) >= 0.20:
            yorumlar.append("Yaratıcılık ve final pası üretimi güçlü görünüyor.")
        else:
            yorumlar.append("Yaratıcılık verisi sınırlı veya düşük.")

        if safe_float(stats.get("goal_contribution_90")) >= 0.45:
            yorumlar.append("Skor katkısı yüksek ofansif orta saha sinyali var.")
        else:
            yorumlar.append("Skor katkısı sınırlı.")

        if safe_float(stats.get("successful_dribbles_90")) >= 1.5:
            yorumlar.append("Dar alanda adam eksiltme sinyali var.")
        else:
            yorumlar.append("Dribbling/taşıma verisi sınırlı.")

    else:
        yorumlar.append("Oyuncu net olarak orta saha sınıfında görünmüyor.")

    if safe_float(physical.get("stamina_score")) >= 70:
        yorumlar.append("Stamina verisi rol sürekliliği için olumlu.")
    elif len(physical) == 0:
        yorumlar.append("Fiziksel profil verisi olmadığı için dayanıklılık yorumu düşük güvenli.")

    return "\n".join(["- " + item for item in yorumlar])


def eksik_veri_notlari_olustur(stats, physical, injury, discipline, position_group):
    notes = []

    if len(stats) == 0:
        notes.append("player_stats verisi yok.")

    if safe_float(stats.get("minutes_played")) <= 0:
        notes.append("Dakika verisi yok.")

    if safe_float(stats.get("pass_accuracy")) <= 0:
        notes.append("Pas isabeti verisi yok.")

    if position_group in ["defensive_midfielder", "central_midfielder"]:
        if safe_float(stats.get("tackles")) <= 0:
            notes.append("Tackle verisi yok veya 0.")

        if safe_float(stats.get("interceptions")) <= 0:
            notes.append("Interception verisi yok veya 0.")

    if position_group in ["central_midfielder", "attacking_midfielder"]:
        if safe_float(stats.get("key_passes")) <= 0:
            notes.append("Key pass verisi yok veya 0.")

        if safe_float(stats.get("xa")) <= 0:
            notes.append("xA verisi yok veya 0.")

    if position_group == "attacking_midfielder":
        if safe_float(stats.get("successful_dribbles")) <= 0:
            notes.append("Dribbling verisi yok veya 0.")

        if safe_float(stats.get("goals")) <= 0 and safe_float(stats.get("assists")) <= 0:
            notes.append("Gol/asist katkısı yok veya veri eksik.")

    if len(physical) == 0:
        notes.append("Fiziksel profil verisi yok.")

    if not injury.get("available"):
        notes.append("Sakatlık geçmişi verisi yok.")

    if not discipline.get("available"):
        notes.append("Disiplin / kart verisi yok.")

    if position_group not in ["defensive_midfielder", "central_midfielder", "attacking_midfielder"]:
        notes.append("Oyuncu pozisyonu orta saha değil. Orta saha analizi düşük güvenle yorumlanmalı.")

    if len(notes) == 0:
        notes.append("Orta saha analizi için kritik eksik veri görünmüyor.")

    return notes


def data_completeness_hesapla(stats, physical, injury, discipline, position_group):
    checks = []

    checks.append(len(stats) > 0)
    checks.append(safe_float(stats.get("minutes_played")) > 0)
    checks.append(safe_float(stats.get("pass_accuracy")) > 0)

    if position_group in ["defensive_midfielder", "central_midfielder"]:
        checks.append(safe_float(stats.get("tackles")) > 0)
        checks.append(safe_float(stats.get("interceptions")) > 0)

    if position_group in ["central_midfielder", "attacking_midfielder"]:
        checks.append(safe_float(stats.get("key_passes")) > 0)
        checks.append(safe_float(stats.get("xa")) > 0)

    if position_group == "attacking_midfielder":
        checks.append(safe_float(stats.get("successful_dribbles")) > 0)
        checks.append(safe_float(stats.get("goals")) > 0 or safe_float(stats.get("assists")) > 0)

    checks.append(len(physical) > 0)
    checks.append(injury.get("available"))
    checks.append(discipline.get("available"))

    total = len(checks)
    positive = len([item for item in checks if item])

    if total <= 0:
        return 0

    return positive / total * 100


# ============================================================
# ANA ANALİZ
# ============================================================

def orta_saha_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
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

        stats = orta_saha_stats_getir(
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

        final_season = safe_text(stats.get("season"), safe_text(season, "Bilinmiyor"))
        final_competition = safe_text(stats.get("competition"), safe_text(competition, "Bilinmiyor"))

        pass_s = pass_score(stats.get("pass_accuracy"))
        key_s = key_pass_score(stats.get("key_passes_90"))
        assist_s = assist_score(stats.get("assists_90"))
        xa_s = xa_score(stats.get("xa_90"))
        xg_s = xg_score(stats.get("xg_90"))
        goal_s = goal_score(stats.get("goals_90"))
        shot_s = shot_score(stats.get("shots_90"))
        dribble_s = dribble_score(stats.get("successful_dribbles_90"))
        tackle_s = tackle_score(stats.get("tackles_90"))
        interception_s = interception_score(stats.get("interceptions_90"))
        clearance_s = clearance_score(stats.get("clearances_90"))
        aerial_s = aerial_score(stats.get("aerial_duels_won_90"))
        minute_s = dakika_skoru(stats.get("minutes_played"))

        speed_s = physical_score(physical.get("speed_score"))
        stamina_s = physical_score(physical.get("stamina_score"))
        strength_s = physical_score(physical.get("strength_score"))
        agility_s = physical_score(physical.get("agility_score"))

        if speed_s is None:
            speed_s = 55

        if stamina_s is None:
            stamina_s = 55

        if strength_s is None:
            strength_s = 55

        if agility_s is None:
            agility_s = 55

        injury_inverse = inverse_risk_score(
            injury.get("injury_risk_score"),
            injury.get("available")
        )

        discipline_inverse = inverse_risk_score(
            discipline.get("discipline_risk_score"),
            discipline.get("available")
        )

        # --------------------------------------------------------
        # 6 NUMARA / ÖN LİBERO
        # --------------------------------------------------------
        if position_group == "defensive_midfielder":
            ball_winning_score = (
                tackle_s * 0.38
                + interception_s * 0.42
                + clearance_s * 0.10
                + strength_s * 0.10
            )

            passing_control_score = (
                pass_s * 0.75
                + key_s * 0.15
                + minute_s * 0.10
            )

            creativity_score = (
                key_s * 0.45
                + xa_s * 0.35
                + assist_s * 0.20
            )

            progression_score = (
                pass_s * 0.35
                + key_s * 0.25
                + dribble_s * 0.15
                + stamina_s * 0.25
            )

            attacking_output_score = (
                goal_s * 0.25
                + assist_s * 0.25
                + xg_s * 0.20
                + xa_s * 0.30
            )

            defensive_balance_score = (
                ball_winning_score * 0.60
                + passing_control_score * 0.25
                + discipline_inverse * 0.15
            )

            reliability_score = (
                minute_s * 0.45
                + stamina_s * 0.20
                + injury_inverse * 0.25
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.55
                + discipline_inverse * 0.45
            )

            midfielder_score = (
                ball_winning_score * 0.30
                + passing_control_score * 0.25
                + defensive_balance_score * 0.20
                + progression_score * 0.10
                + reliability_score * 0.15
            )

        # --------------------------------------------------------
        # 8 NUMARA / MERKEZ ORTA SAHA
        # --------------------------------------------------------
        elif position_group == "central_midfielder":
            ball_winning_score = (
                tackle_s * 0.30
                + interception_s * 0.35
                + stamina_s * 0.20
                + strength_s * 0.15
            )

            passing_control_score = (
                pass_s * 0.60
                + key_s * 0.20
                + minute_s * 0.20
            )

            creativity_score = (
                key_s * 0.40
                + xa_s * 0.35
                + assist_s * 0.25
            )

            progression_score = (
                pass_s * 0.30
                + key_s * 0.25
                + dribble_s * 0.20
                + stamina_s * 0.25
            )

            attacking_output_score = (
                goal_s * 0.25
                + assist_s * 0.25
                + xg_s * 0.20
                + xa_s * 0.30
            )

            defensive_balance_score = (
                ball_winning_score * 0.45
                + passing_control_score * 0.35
                + discipline_inverse * 0.20
            )

            reliability_score = (
                minute_s * 0.45
                + stamina_s * 0.25
                + injury_inverse * 0.20
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.55
                + discipline_inverse * 0.45
            )

            midfielder_score = (
                passing_control_score * 0.25
                + ball_winning_score * 0.20
                + creativity_score * 0.18
                + progression_score * 0.17
                + defensive_balance_score * 0.10
                + reliability_score * 0.10
            )

        # --------------------------------------------------------
        # 10 NUMARA / OFANSİF ORTA SAHA
        # --------------------------------------------------------
        elif position_group == "attacking_midfielder":
            ball_winning_score = (
                tackle_s * 0.25
                + interception_s * 0.25
                + stamina_s * 0.25
                + discipline_inverse * 0.25
            )

            passing_control_score = (
                pass_s * 0.45
                + key_s * 0.35
                + minute_s * 0.20
            )

            creativity_score = (
                key_s * 0.40
                + xa_s * 0.35
                + assist_s * 0.25
            )

            progression_score = (
                dribble_s * 0.35
                + key_s * 0.25
                + pass_s * 0.20
                + agility_s * 0.20
            )

            attacking_output_score = (
                goal_s * 0.25
                + assist_s * 0.25
                + xg_s * 0.20
                + xa_s * 0.20
                + shot_s * 0.10
            )

            defensive_balance_score = (
                ball_winning_score * 0.45
                + stamina_s * 0.30
                + discipline_inverse * 0.25
            )

            reliability_score = (
                minute_s * 0.40
                + injury_inverse * 0.30
                + stamina_s * 0.20
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.60
                + discipline_inverse * 0.40
            )

            midfielder_score = (
                creativity_score * 0.28
                + attacking_output_score * 0.22
                + progression_score * 0.20
                + passing_control_score * 0.15
                + reliability_score * 0.10
                + defensive_balance_score * 0.05
            )

        # --------------------------------------------------------
        # ORTA SAHA DIŞI OYUNCU
        # --------------------------------------------------------
        else:
            ball_winning_score = (
                tackle_s * 0.35
                + interception_s * 0.35
                + stamina_s * 0.15
                + strength_s * 0.15
            )

            passing_control_score = (
                pass_s * 0.65
                + key_s * 0.25
                + minute_s * 0.10
            )

            creativity_score = (
                key_s * 0.40
                + xa_s * 0.35
                + assist_s * 0.25
            )

            progression_score = (
                pass_s * 0.30
                + key_s * 0.25
                + dribble_s * 0.20
                + stamina_s * 0.25
            )

            attacking_output_score = (
                goal_s * 0.30
                + assist_s * 0.25
                + xg_s * 0.20
                + xa_s * 0.25
            )

            defensive_balance_score = (
                ball_winning_score * 0.50
                + passing_control_score * 0.30
                + discipline_inverse * 0.20
            )

            reliability_score = (
                minute_s * 0.45
                + stamina_s * 0.20
                + injury_inverse * 0.25
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.55
                + discipline_inverse * 0.45
            )

            midfielder_score = (
                ball_winning_score * 0.20
                + passing_control_score * 0.22
                + creativity_score * 0.18
                + progression_score * 0.15
                + attacking_output_score * 0.15
                + reliability_score * 0.10
            )

            midfielder_score = midfielder_score * 0.75

        midfielder_score = clamp(midfielder_score)
        risk_score = clamp(risk_score)

        data_completeness = data_completeness_hesapla(
            stats,
            physical,
            injury,
            discipline,
            position_group
        )

        missing_notes = eksik_veri_notlari_olustur(
            stats,
            physical,
            injury,
            discipline,
            position_group
        )

        level_text = orta_saha_seviye_getir(
            midfielder_score,
            position_group
        )

        recommendation = orta_saha_karari_getir(
            midfielder_score,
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

            "pass_score": clamp(pass_s),
            "key_pass_score": clamp(key_s),
            "assist_score": clamp(assist_s),
            "xa_score": clamp(xa_s),
            "xg_score": clamp(xg_s),
            "goal_score": clamp(goal_s),
            "dribble_score": clamp(dribble_s),
            "tackle_score": clamp(tackle_s),
            "interception_score": clamp(interception_s),
            "minutes_score": clamp(minute_s),

            "ball_winning_score": clamp(ball_winning_score),
            "passing_control_score": clamp(passing_control_score),
            "creativity_score": clamp(creativity_score),
            "progression_score": clamp(progression_score),
            "attacking_output_score": clamp(attacking_output_score),
            "defensive_balance_score": clamp(defensive_balance_score),
            "reliability_score": clamp(reliability_score),
            "risk_score": risk_score,

            "midfielder_score": midfielder_score,
            "data_completeness": data_completeness,
            "level_text": level_text,
            "recommendation": recommendation,

            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            orta_saha_analiz_kaydet(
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
            "message": "Orta saha analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def orta_saha_analiz_raporu_olustur(player_name, season=None, competition=None):
    sonuc = orta_saha_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI ORTA SAHA ANALİZ RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    stats = sonuc["stats"]
    physical = sonuc["physical"]
    injury = sonuc["injury"]
    discipline = sonuc["discipline"]

    rapor = f"""
========================================
      KOÇ AI ORTA SAHA ANALİZ RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

========================================
1. GENEL ORTA SAHA SONUCU
========================================

Orta Saha Genel Skoru: %{format_number(sonuc['midfielder_score'])}
Seviye: {sonuc['level_text']}
Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

KOÇ AI Kararı:
{sonuc['recommendation']}

========================================
2. TEMEL ORTA SAHA METRİKLERİ
========================================

Maç: {safe_text(stats.get('appearances'), 'Veri yok')}
İlk 11: {safe_text(stats.get('starts'), 'Veri yok')}
Dakika: {safe_text(stats.get('minutes_played'), 'Veri yok')}

Pas İsabeti: %{format_number(stats.get('pass_accuracy'))}

Tackle: {safe_text(stats.get('tackles'), 'Veri yok')}
Tackle / 90: {format_number(stats.get('tackles_90'))}

Interception: {safe_text(stats.get('interceptions'), 'Veri yok')}
Interception / 90: {format_number(stats.get('interceptions_90'))}

Tackle + Interception / 90: {format_number(stats.get('tackles_interceptions_90'))}

========================================
3. YARATICILIK VE HÜCUM KATKISI
========================================

Gol: {safe_text(stats.get('goals'), 'Veri yok')}
Asist: {safe_text(stats.get('assists'), 'Veri yok')}
Gol Katkısı / 90: {format_number(stats.get('goal_contribution_90'))}

xG: {format_number(stats.get('xg'))}
xA: {format_number(stats.get('xa'))}
xG / 90: {format_number(stats.get('xg_90'))}
xA / 90: {format_number(stats.get('xa_90'))}

Key Pass: {safe_text(stats.get('key_passes'), 'Veri yok')}
Key Pass / 90: {format_number(stats.get('key_passes_90'))}

Başarılı Dribbling: {safe_text(stats.get('successful_dribbles'), 'Veri yok')}
Dribbling / 90: {format_number(stats.get('successful_dribbles_90'))}

========================================
4. ALT SKORLAR
========================================

Top Kazanma Skoru: %{format_number(sonuc['ball_winning_score'])}
Pas Kontrol Skoru: %{format_number(sonuc['passing_control_score'])}
Yaratıcılık Skoru: %{format_number(sonuc['creativity_score'])}
İlerleme / Top Taşıma Skoru: %{format_number(sonuc['progression_score'])}
Hücum Çıktısı Skoru: %{format_number(sonuc['attacking_output_score'])}
Defansif Denge Skoru: %{format_number(sonuc['defensive_balance_score'])}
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

========================================
7. ORTA SAHA TİPİ YORUMU
========================================

{orta_saha_tipi_yorumu(sonuc['position_group'], stats, physical)}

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

Bu motor orta saha oyuncularını tek tip değerlendirmez.

6 numara için:
- top kazanma
- pas güvenliği
- pozisyon dengesi
- disiplin riski

8 numara için:
- pas kontrolü
- iki yönlü katkı
- yaratıcılık
- dayanıklılık

10 numara için:
- key pass
- xA
- asist
- dribbling
- skor katkısı

daha kritik kabul edilir.

Bu analiz midfielder_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU ORTA SAHA LİSTESİ
# ============================================================

def toplu_orta_saha_analiz_listesi_olustur(limit=1000, season=None, competition=None):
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

            sonuc = orta_saha_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                if sonuc.get("position_group") in [
                    "defensive_midfielder",
                    "central_midfielder",
                    "attacking_midfielder"
                ]:
                    sonuclar.append(
                        {
                            "full_name": sonuc["full_name"],
                            "position_group": sonuc["position_group"],
                            "midfielder_score": sonuc["midfielder_score"],
                            "ball_winning_score": sonuc["ball_winning_score"],
                            "passing_control_score": sonuc["passing_control_score"],
                            "creativity_score": sonuc["creativity_score"],
                            "attacking_output_score": sonuc["attacking_output_score"],
                            "risk_score": sonuc["risk_score"],
                            "data_completeness": sonuc["data_completeness"],
                            "level_text": sonuc["level_text"]
                        }
                    )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["midfielder_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU ORTA SAHA ANALİZ LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Orta Saha Olarak Sınıflanan Oyuncu: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN İYİ ORTA SAHA PROFİLLERİ
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Genel: %{format_number(item['midfielder_score'])} | "
                f"Top Kazanma: %{format_number(item['ball_winning_score'])} | "
                f"Pas: %{format_number(item['passing_control_score'])} | "
                f"Yaratıcılık: %{format_number(item['creativity_score'])} | "
                f"Hücum: %{format_number(item['attacking_output_score'])} | "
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
- Orta saha verileri player_stats içindeki pas, key pass, tackle, interception, xA ve dribbling alanlarından gelir.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU ORTA SAHA ANALİZ LİSTESİ
========================================

Toplu orta saha analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def orta_saha_analiz_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return orta_saha_analiz_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_orta_saha_analiz_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu orta saha analiz raporu
2 - Toplu orta saha analiz listesi
"""