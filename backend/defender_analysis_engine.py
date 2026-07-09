from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - DEFANS OYUNCUSU ANALİZ MOTORU
# ============================================================
# Kapsam:
# - Stoper
# - Bek / kanat bek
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

def defans_analiz_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS defender_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            position_group VARCHAR(50),
            defender_score NUMERIC(6, 2),
            defensive_action_score NUMERIC(6, 2),
            duel_score NUMERIC(6, 2),
            positioning_score NUMERIC(6, 2),
            build_up_score NUMERIC(6, 2),
            attacking_support_score NUMERIC(6, 2),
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
        CREATE INDEX IF NOT EXISTS idx_defender_assessments_player_id
        ON defender_assessments(player_id);
        """
    )


def defans_analiz_kaydet(cursor, sonuc):
    defans_analiz_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO defender_assessments (
            player_id,
            season,
            competition,
            position_group,
            defender_score,
            defensive_action_score,
            duel_score,
            positioning_score,
            build_up_score,
            attacking_support_score,
            reliability_score,
            risk_score,
            data_completeness,
            level_text,
            recommendation,
            missing_data_notes,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """,
        (
            sonuc["player_id"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["position_group"],
            sonuc["defender_score"],
            sonuc["defensive_action_score"],
            sonuc["duel_score"],
            sonuc["positioning_score"],
            sonuc["build_up_score"],
            sonuc["attacking_support_score"],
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

def defans_stats_getir(cursor, player_id, season=None, competition=None):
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
            key_passes,
            successful_dribbles,
            pass_accuracy,
            tackles,
            interceptions,
            clearances,
            aerial_duels_won,
            xa
        FROM player_stats
        WHERE """ + " AND ".join(where_parts) + """
        ORDER BY minutes_played DESC NULLS LAST
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))
    row = cursor.fetchone()

    if row is None:
        return {}

    minutes = safe_float(row[4])

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": minutes,
        "goals": safe_float(row[5]),
        "assists": safe_float(row[6]),
        "key_passes": safe_float(row[7]),
        "successful_dribbles": safe_float(row[8]),
        "pass_accuracy": safe_float(row[9]),
        "tackles": safe_float(row[10]),
        "interceptions": safe_float(row[11]),
        "clearances": safe_float(row[12]),
        "aerial_duels_won": safe_float(row[13]),
        "xa": safe_float(row[14]),

        "goals_90": per90(row[5], minutes),
        "assists_90": per90(row[6], minutes),
        "key_passes_90": per90(row[7], minutes),
        "successful_dribbles_90": per90(row[8], minutes),
        "tackles_90": per90(row[10], minutes),
        "interceptions_90": per90(row[11], minutes),
        "clearances_90": per90(row[12], minutes),
        "aerial_duels_won_90": per90(row[13], minutes),
        "xa_90": per90(row[14], minutes)
    }


def fiziksel_profil_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_physical_profiles"):
        return {}

    cursor.execute(
        """
        SELECT
            height_cm,
            weight_kg,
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
        "height_cm": safe_float(row[0]),
        "weight_kg": safe_float(row[1]),
        "speed_score": safe_float(row[2]),
        "stamina_score": safe_float(row[3]),
        "strength_score": safe_float(row[4]),
        "agility_score": safe_float(row[5]),
        "jumping_score": safe_float(row[6])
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


def tackles_score(value):
    return clamp(safe_float(value) / 3.5 * 100, 0, 100)


def interceptions_score(value):
    return clamp(safe_float(value) / 2.5 * 100, 0, 100)


def clearances_score(value):
    return clamp(safe_float(value) / 5.0 * 100, 0, 100)


def aerial_score(value):
    return clamp(safe_float(value) / 4.0 * 100, 0, 100)


def pass_score(value):
    return clamp(safe_float(value) / 90 * 100, 0, 100)


def key_pass_score(value):
    return clamp(safe_float(value) / 2.0 * 100, 0, 100)


def dribble_score(value):
    return clamp(safe_float(value) / 2.5 * 100, 0, 100)


def xa_score(value):
    return clamp(safe_float(value) / 0.30 * 100, 0, 100)


def physical_score(value):
    value = safe_float(value)

    if value <= 0:
        return None

    return clamp(value, 0, 100)


def inverse_risk_score(risk, available):
    if not available:
        return 55

    return clamp(100 - safe_float(risk), 0, 100)


def seviye_getir(score, position_group):
    score = safe_float(score)

    if position_group == "center_back":
        if score >= 85:
            return "Elit stoper profili"
        if score >= 75:
            return "Çok güçlü stoper profili"
        if score >= 65:
            return "Güçlü / güvenilir stoper profili"
        if score >= 55:
            return "İzlenebilir stoper profili"
        return "Zayıf veya veri yetersiz stoper profili"

    if position_group == "full_back":
        if score >= 85:
            return "Elit bek profili"
        if score >= 75:
            return "Çok güçlü bek profili"
        if score >= 65:
            return "Güçlü / modern bek profili"
        if score >= 55:
            return "İzlenebilir bek profili"
        return "Zayıf veya veri yetersiz bek profili"

    if score >= 75:
        return "Güçlü defans profili"

    if score >= 60:
        return "İzlenebilir defans profili"

    return "Defans analizi için zayıf veya veri yetersiz profil"


def defans_karari_getir(score, data_completeness, position_group):
    if position_group not in ["center_back", "full_back"]:
        return "Oyuncunun pozisyonu stoper veya bek görünmüyor. Defans analizi dikkatli yorumlanmalı."

    if data_completeness < 50:
        return "Veri eksikliği yüksek. Defans oyuncusu hakkında kesin karar verilmemeli."

    if score >= 80:
        return "Transfer listesine alınabilecek güçlü defans profili."

    if score >= 70:
        return "Güçlü aday. Takım ihtiyacına göre detaylı izlenebilir."

    if score >= 60:
        return "İzlenebilir defans adayı. Alternatiflerle karşılaştırılmalı."

    if score >= 50:
        return "Rotasyon / gelişim profili olabilir."

    return "Defans profili zayıf veya veri güveni düşük."


def defans_tipi_yorumu(position_group, stats, physical):
    yorumlar = []

    if position_group == "center_back":
        if safe_float(stats.get("aerial_duels_won_90")) >= 2.5:
            yorumlar.append("Hava topu tarafında güçlü stoper sinyali var.")
        else:
            yorumlar.append("Hava topu verisi sınırlı veya düşük.")

        if safe_float(stats.get("clearances_90")) >= 3.5:
            yorumlar.append("Ceza sahası savunması ve uzaklaştırma katkısı iyi.")
        else:
            yorumlar.append("Clearance verisi düşük veya eksik.")

        if safe_float(stats.get("pass_accuracy")) >= 85:
            yorumlar.append("Geriden oyun kurma için pas güvenliği iyi görünüyor.")
        else:
            yorumlar.append("Pasla oyun kurma verisi sınırlı veya düşük.")

    elif position_group == "full_back":
        if safe_float(stats.get("tackles_90")) >= 2.2:
            yorumlar.append("Bire bir savunma katkısı iyi görünüyor.")
        else:
            yorumlar.append("Tackle verisi düşük veya eksik.")

        if safe_float(stats.get("xa_90")) >= 0.12 or safe_float(stats.get("key_passes_90")) >= 1.0:
            yorumlar.append("Hücum destek ve yaratıcı pas katkısı var.")
        else:
            yorumlar.append("Hücum destek verisi sınırlı.")

        if safe_float(physical.get("speed_score")) >= 70 or safe_float(physical.get("stamina_score")) >= 70:
            yorumlar.append("Fiziksel olarak çizgi rolüne uygun sinyal var.")
        else:
            yorumlar.append("Hız/stamina verisi yok veya sınırlı.")

    else:
        yorumlar.append("Oyuncu net olarak stoper/bek sınıfında görünmüyor.")

    return "\n".join(["- " + item for item in yorumlar])


def eksik_veri_notlari_olustur(stats, physical, injury, discipline, position_group):
    notes = []

    if len(stats) == 0:
        notes.append("player_stats verisi yok.")

    if safe_float(stats.get("minutes_played")) <= 0:
        notes.append("Dakika verisi yok.")

    if safe_float(stats.get("tackles")) <= 0:
        notes.append("Tackle verisi yok veya 0.")

    if safe_float(stats.get("interceptions")) <= 0:
        notes.append("Interception verisi yok veya 0.")

    if position_group == "center_back":
        if safe_float(stats.get("clearances")) <= 0:
            notes.append("Stoper için clearance verisi yok veya 0.")

        if safe_float(stats.get("aerial_duels_won")) <= 0:
            notes.append("Stoper için hava topu verisi yok veya 0.")

    if position_group == "full_back":
        if safe_float(stats.get("xa")) <= 0:
            notes.append("Bek için xA verisi yok veya 0.")

        if safe_float(stats.get("key_passes")) <= 0:
            notes.append("Bek için key pass verisi yok veya 0.")

    if safe_float(stats.get("pass_accuracy")) <= 0:
        notes.append("Pas isabeti verisi yok.")

    if len(physical) == 0:
        notes.append("Fiziksel profil verisi yok.")

    if not injury.get("available"):
        notes.append("Sakatlık geçmişi verisi yok.")

    if not discipline.get("available"):
        notes.append("Disiplin / kart verisi yok.")

    if position_group not in ["center_back", "full_back"]:
        notes.append("Oyuncu pozisyonu stoper veya bek değil. Defans analizi düşük güvenle yorumlanmalı.")

    if len(notes) == 0:
        notes.append("Defans analizi için kritik eksik veri görünmüyor.")

    return notes


def data_completeness_hesapla(stats, physical, injury, discipline, position_group):
    checks = []

    checks.append(len(stats) > 0)
    checks.append(safe_float(stats.get("minutes_played")) > 0)
    checks.append(safe_float(stats.get("tackles")) > 0)
    checks.append(safe_float(stats.get("interceptions")) > 0)
    checks.append(safe_float(stats.get("pass_accuracy")) > 0)

    if position_group == "center_back":
        checks.append(safe_float(stats.get("clearances")) > 0)
        checks.append(safe_float(stats.get("aerial_duels_won")) > 0)

    if position_group == "full_back":
        checks.append(safe_float(stats.get("xa")) > 0)
        checks.append(safe_float(stats.get("key_passes")) > 0)
        checks.append(safe_float(stats.get("successful_dribbles")) > 0)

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

def defans_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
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

        stats = defans_stats_getir(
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

        t_score = tackles_score(stats.get("tackles_90"))
        i_score = interceptions_score(stats.get("interceptions_90"))
        c_score = clearances_score(stats.get("clearances_90"))
        a_score = aerial_score(stats.get("aerial_duels_won_90"))
        p_score = pass_score(stats.get("pass_accuracy"))
        k_score = key_pass_score(stats.get("key_passes_90"))
        d_score = dribble_score(stats.get("successful_dribbles_90"))
        x_score = xa_score(stats.get("xa_90"))
        m_score = dakika_skoru(stats.get("minutes_played"))

        speed_s = physical_score(physical.get("speed_score"))
        stamina_s = physical_score(physical.get("stamina_score"))
        strength_s = physical_score(physical.get("strength_score"))
        jumping_s = physical_score(physical.get("jumping_score"))

        if speed_s is None:
            speed_s = 55

        if stamina_s is None:
            stamina_s = 55

        if strength_s is None:
            strength_s = 55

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

        if position_group == "center_back":
            defensive_action_score = (
                c_score * 0.35
                + i_score * 0.30
                + t_score * 0.20
                + p_score * 0.15
            )

            duel_score = (
                a_score * 0.45
                + strength_s * 0.25
                + jumping_s * 0.20
                + t_score * 0.10
            )

            positioning_score = (
                i_score * 0.45
                + c_score * 0.35
                + m_score * 0.20
            )

            build_up_score = (
                p_score * 0.75
                + k_score * 0.25
            )

            attacking_support_score = (
                k_score * 0.40
                + x_score * 0.30
                + a_score * 0.30
            )

            reliability_score = (
                m_score * 0.50
                + injury_inverse * 0.30
                + discipline_inverse * 0.20
            )

            risk_score = 100 - (
                injury_inverse * 0.55
                + discipline_inverse * 0.45
            )

            defender_score = (
                defensive_action_score * 0.28
                + duel_score * 0.22
                + positioning_score * 0.20
                + build_up_score * 0.12
                + reliability_score * 0.18
            )

        elif position_group == "full_back":
            defensive_action_score = (
                t_score * 0.40
                + i_score * 0.30
                + p_score * 0.15
                + m_score * 0.15
            )

            duel_score = (
                t_score * 0.35
                + speed_s * 0.25
                + stamina_s * 0.25
                + strength_s * 0.15
            )

            positioning_score = (
                i_score * 0.45
                + t_score * 0.25
                + m_score * 0.30
            )

            build_up_score = (
                p_score * 0.55
                + k_score * 0.25
                + d_score * 0.20
            )

            attacking_support_score = (
                x_score * 0.35
                + k_score * 0.30
                + d_score * 0.20
                + p_score * 0.15
            )

            reliability_score = (
                m_score * 0.40
                + stamina_s * 0.25
                + injury_inverse * 0.25
                + discipline_inverse * 0.10
            )

            risk_score = 100 - (
                injury_inverse * 0.60
                + discipline_inverse * 0.40
            )

            defender_score = (
                defensive_action_score * 0.25
                + attacking_support_score * 0.22
                + duel_score * 0.16
                + positioning_score * 0.17
                + build_up_score * 0.10
                + reliability_score * 0.10
            )

        else:
            defensive_action_score = (
                t_score * 0.30
                + i_score * 0.30
                + c_score * 0.20
                + p_score * 0.20
            )

            duel_score = (
                a_score * 0.30
                + t_score * 0.25
                + strength_s * 0.25
                + speed_s * 0.20
            )

            positioning_score = (
                i_score * 0.50
                + c_score * 0.25
                + m_score * 0.25
            )

            build_up_score = (
                p_score * 0.65
                + k_score * 0.35
            )

            attacking_support_score = (
                x_score * 0.35
                + k_score * 0.35
                + d_score * 0.30
            )

            reliability_score = (
                m_score * 0.45
                + injury_inverse * 0.35
                + discipline_inverse * 0.20
            )

            risk_score = 100 - (
                injury_inverse * 0.55
                + discipline_inverse * 0.45
            )

            defender_score = (
                defensive_action_score * 0.30
                + duel_score * 0.18
                + positioning_score * 0.20
                + build_up_score * 0.12
                + reliability_score * 0.20
            )

            defender_score = defender_score * 0.75

        defender_score = clamp(defender_score)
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

        level_text = seviye_getir(
            defender_score,
            position_group
        )

        recommendation = defans_karari_getir(
            defender_score,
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

            "tackle_score": clamp(t_score),
            "interception_score": clamp(i_score),
            "clearance_score": clamp(c_score),
            "aerial_score": clamp(a_score),
            "pass_score": clamp(p_score),
            "key_pass_score": clamp(k_score),
            "dribble_score": clamp(d_score),
            "xa_score": clamp(x_score),
            "minutes_score": clamp(m_score),

            "defensive_action_score": clamp(defensive_action_score),
            "duel_score": clamp(duel_score),
            "positioning_score": clamp(positioning_score),
            "build_up_score": clamp(build_up_score),
            "attacking_support_score": clamp(attacking_support_score),
            "reliability_score": clamp(reliability_score),
            "risk_score": risk_score,

            "defender_score": defender_score,
            "data_completeness": data_completeness,
            "level_text": level_text,
            "recommendation": recommendation,

            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            defans_analiz_kaydet(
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
            "message": "Defans analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def defans_analiz_raporu_olustur(player_name, season=None, competition=None):
    sonuc = defans_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI DEFANS OYUNCUSU ANALİZ RAPORU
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
      KOÇ AI DEFANS OYUNCUSU ANALİZ RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

========================================
1. GENEL DEFANS SONUCU
========================================

Defans Genel Skoru: %{format_number(sonuc['defender_score'])}
Seviye: {sonuc['level_text']}
Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

KOÇ AI Kararı:
{sonuc['recommendation']}

========================================
2. TEMEL DEFANS METRİKLERİ
========================================

Maç: {safe_text(stats.get('appearances'), 'Veri yok')}
İlk 11: {safe_text(stats.get('starts'), 'Veri yok')}
Dakika: {safe_text(stats.get('minutes_played'), 'Veri yok')}

Tackle: {safe_text(stats.get('tackles'), 'Veri yok')}
Tackle / 90: {format_number(stats.get('tackles_90'))}

Interception: {safe_text(stats.get('interceptions'), 'Veri yok')}
Interception / 90: {format_number(stats.get('interceptions_90'))}

Clearance: {safe_text(stats.get('clearances'), 'Veri yok')}
Clearance / 90: {format_number(stats.get('clearances_90'))}

Hava Topu Kazanma: {safe_text(stats.get('aerial_duels_won'), 'Veri yok')}
Hava Topu / 90: {format_number(stats.get('aerial_duels_won_90'))}

Pas İsabeti: %{format_number(stats.get('pass_accuracy'))}

========================================
3. BEK / MODERN DEFANS HÜCUM KATKISI
========================================

Asist: {safe_text(stats.get('assists'), 'Veri yok')}
xA: {format_number(stats.get('xa'))}
xA / 90: {format_number(stats.get('xa_90'))}

Key Pass: {safe_text(stats.get('key_passes'), 'Veri yok')}
Key Pass / 90: {format_number(stats.get('key_passes_90'))}

Başarılı Dribbling: {safe_text(stats.get('successful_dribbles'), 'Veri yok')}
Dribbling / 90: {format_number(stats.get('successful_dribbles_90'))}

========================================
4. ALT SKORLAR
========================================

Defans Aksiyon Skoru: %{format_number(sonuc['defensive_action_score'])}
Duel / İkili Mücadele Skoru: %{format_number(sonuc['duel_score'])}
Pozisyon Alma Skoru: %{format_number(sonuc['positioning_score'])}
Geriden Oyun Kurma Skoru: %{format_number(sonuc['build_up_score'])}
Hücum Destek Skoru: %{format_number(sonuc['attacking_support_score'])}
Güvenilirlik / Süreklilik Skoru: %{format_number(sonuc['reliability_score'])}
Risk Skoru: %{format_number(sonuc['risk_score'])}

========================================
5. FİZİKSEL PROFİL
========================================

Fiziksel Profil Var mı: {evet_hayir(len(physical) > 0)}
Boy: {safe_text(physical.get('height_cm'), 'Veri yok')}
Kilo: {safe_text(physical.get('weight_kg'), 'Veri yok')}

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
7. DEFANS TİPİ YORUMU
========================================

{defans_tipi_yorumu(sonuc['position_group'], stats, physical)}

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

Bu motor defans oyuncusunu gol/asist üzerinden değil;
savunma aksiyonu, hava topu, pasla oyun kurma, pozisyon alma,
süreklilik, fiziksel profil, sakatlık ve disiplin riski üzerinden değerlendirir.

Stoper için:
- clearance
- aerial duels
- interceptions
- pass accuracy

Bek için:
- tackles
- interceptions
- xA
- key pass
- dribbling
- speed/stamina

daha kritik kabul edilir.

Bu analiz defender_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU DEFANS LİSTESİ
# ============================================================

def toplu_defans_analiz_listesi_olustur(limit=1000, season=None, competition=None):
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

            sonuc = defans_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                if sonuc.get("position_group") in ["center_back", "full_back"]:
                    sonuclar.append(
                        {
                            "full_name": sonuc["full_name"],
                            "position_group": sonuc["position_group"],
                            "defender_score": sonuc["defender_score"],
                            "defensive_action_score": sonuc["defensive_action_score"],
                            "duel_score": sonuc["duel_score"],
                            "attacking_support_score": sonuc["attacking_support_score"],
                            "risk_score": sonuc["risk_score"],
                            "data_completeness": sonuc["data_completeness"],
                            "level_text": sonuc["level_text"]
                        }
                    )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["defender_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU DEFANS ANALİZ LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Defans Olarak Sınıflanan Oyuncu: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN İYİ DEFANS PROFİLLERİ
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Genel: %{format_number(item['defender_score'])} | "
                f"Defans: %{format_number(item['defensive_action_score'])} | "
                f"Duel: %{format_number(item['duel_score'])} | "
                f"Hücum Destek: %{format_number(item['attacking_support_score'])} | "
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
- Defans verileri player_stats içinde tackle/interception/clearance/aerial_duels_won alanlarından gelir.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU DEFANS ANALİZ LİSTESİ
========================================

Toplu defans analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def defans_analiz_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return defans_analiz_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_defans_analiz_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu defans analiz raporu
2 - Toplu defans analiz listesi
"""