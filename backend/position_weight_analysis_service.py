from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - POZİSYON BAZLI ANALİZ AĞIRLIK MOTORU
# ============================================================


# ============================================================
# YARDIMCI FONKSİYONLAR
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
# VERİ ÇEKME
# ============================================================

def oyuncu_genel_stats_getir(cursor, player_id, season=None, competition=None):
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
        "goals_assists": goals + assists,
        "goals_assists_90": per90(goals + assists, minutes),
        "xg_xa": xg + xa,
        "xg_xa_90": per90(xg + xa, minutes),
        "tackles_interceptions": safe_float(row[12]) + safe_float(row[13]),
        "tackles_interceptions_90": per90(safe_float(row[12]) + safe_float(row[13]), minutes)
    }


def goalkeeper_stats_getir(cursor, player_id, season=None, competition=None):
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
            psxg_minus_goals_allowed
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

    return {
        "gk_season": safe_text(row[0]),
        "gk_competition": safe_text(row[1]),
        "gk_appearances": safe_int(row[2]),
        "gk_starts": safe_int(row[3]),
        "gk_minutes_played": minutes,
        "goals_against": safe_float(row[5]),
        "saves": safe_float(row[6]),
        "save_percentage": safe_float(row[7]),
        "clean_sheets": safe_float(row[8]),
        "penalties_faced": safe_float(row[9]),
        "penalties_saved": safe_float(row[10]),
        "crosses_stopped": safe_float(row[11]),
        "sweeper_actions": safe_float(row[12]),
        "gk_pass_accuracy": safe_float(row[13]),
        "long_pass_accuracy": safe_float(row[14]),
        "psxg": safe_float(row[15]),
        "psxg_minus_goals_allowed": safe_float(row[16]),
        "goals_against_90": per90(row[5], minutes),
        "saves_90": per90(row[6], minutes),
        "clean_sheets_ratio": safe_float(row[8]) / safe_float(row[2], 1) if safe_float(row[2], 0) > 0 else 0
    }


def physical_profile_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_physical_profiles"):
        return {}

    cursor.execute(
        """
        SELECT
            height_cm,
            weight_kg,
            dominant_foot,
            speed_score,
            stamina_score,
            strength_score,
            agility_score,
            jumping_score,
            injury_resilience_score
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
        "dominant_foot": safe_text(row[2], ""),
        "speed_score": safe_float(row[3]),
        "stamina_score": safe_float(row[4]),
        "strength_score": safe_float(row[5]),
        "agility_score": safe_float(row[6]),
        "jumping_score": safe_float(row[7]),
        "injury_resilience_score": safe_float(row[8])
    }


def discipline_risk_getir(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "player_discipline"):
        return {
            "discipline_risk": 0,
            "discipline_data_available": False,
            "discipline_note": "Disiplin verisi tablosu yok."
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
            fouls_drawn,
            suspensions
        FROM player_discipline
        WHERE """ + " AND ".join(where_parts) + """
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))
    row = cursor.fetchone()

    if row is None:
        return {
            "discipline_risk": 0,
            "discipline_data_available": False,
            "discipline_note": "Disiplin verisi yok."
        }

    yellow = safe_float(row[0])
    red = safe_float(row[1])
    fouls = safe_float(row[2])
    suspensions = safe_float(row[4])

    risk = yellow * 3 + red * 18 + fouls * 0.35 + suspensions * 12
    risk = clamp(risk, 0, 100)

    return {
        "yellow_cards": yellow,
        "red_cards": red,
        "fouls_committed": fouls,
        "suspensions": suspensions,
        "discipline_risk": risk,
        "discipline_data_available": True,
        "discipline_note": "Disiplin verisi bulundu."
    }


def injury_risk_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_injuries"):
        return {
            "injury_risk": 0,
            "injury_data_available": False,
            "injury_note": "Sakatlık verisi tablosu yok."
        }

    cursor.execute(
        """
        SELECT
            COALESCE(SUM(days_missed), 0),
            COALESCE(SUM(matches_missed), 0),
            COALESCE(SUM(CASE WHEN recurrence_flag = TRUE THEN 1 ELSE 0 END), 0),
            COALESCE(SUM(
                CASE
                    WHEN LOWER(COALESCE(severity, '')) IN ('high', 'severe', 'major', 'yüksek', 'agir', 'ağır') THEN 1
                    ELSE 0
                END
            ), 0),
            COUNT(*)
        FROM player_injuries
        WHERE player_id = %s;
        """,
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return {
            "injury_risk": 0,
            "injury_data_available": False,
            "injury_note": "Sakatlık verisi yok."
        }

    days_missed = safe_float(row[0])
    matches_missed = safe_float(row[1])
    recurrence_count = safe_float(row[2])
    severe_count = safe_float(row[3])
    injury_count = safe_float(row[4])

    if injury_count <= 0:
        return {
            "injury_risk": 0,
            "injury_data_available": False,
            "injury_note": "Sakatlık kaydı yok."
        }

    risk = (
        days_missed * 0.35
        + matches_missed * 1.8
        + recurrence_count * 12
        + severe_count * 18
        + injury_count * 3
    )

    risk = clamp(risk, 0, 100)

    return {
        "injury_count": injury_count,
        "days_missed": days_missed,
        "matches_missed": matches_missed,
        "recurrence_count": recurrence_count,
        "severe_count": severe_count,
        "injury_risk": risk,
        "injury_data_available": True,
        "injury_note": "Sakatlık verisi bulundu."
    }


def position_weights_getir(cursor, position_group):
    if not tablo_var_mi(cursor, "position_analysis_weights"):
        return []

    cursor.execute(
        """
        SELECT
            metric_name,
            weight,
            description
        FROM position_analysis_weights
        WHERE position_group = %s
        ORDER BY weight DESC;
        """,
        (position_group,)
    )

    rows = cursor.fetchall()

    if len(rows) == 0 and position_group != "unknown":
        cursor.execute(
            """
            SELECT
                metric_name,
                weight,
                description
            FROM position_analysis_weights
            WHERE position_group = 'unknown'
            ORDER BY weight DESC;
            """
        )

        rows = cursor.fetchall()

    weights = []

    for row in rows:
        weights.append(
            {
                "metric_name": safe_text(row[0]),
                "weight": safe_float(row[1]),
                "description": safe_text(row[2])
            }
        )

    return weights


# ============================================================
# METRİK SKORLAMA
# ============================================================

def metric_raw_value_getir(metric_name, data):
    metric_name = safe_text(metric_name, "")

    # Genel istatistikler
    if metric_name == "minutes_played":
        return safe_float(data.get("minutes_played"))

    if metric_name == "goals":
        return safe_float(data.get("goals_90"))

    if metric_name == "assists":
        return safe_float(data.get("assists_90"))

    if metric_name == "xg":
        return safe_float(data.get("xg_90"))

    if metric_name == "xa":
        return safe_float(data.get("xa_90"))

    if metric_name == "shots_on_target":
        return safe_float(data.get("shots_on_target_90"))

    if metric_name == "key_passes":
        return safe_float(data.get("key_passes_90"))

    if metric_name == "successful_dribbles":
        return safe_float(data.get("successful_dribbles_90"))

    if metric_name == "pass_accuracy":
        if data.get("position_group") == "goalkeeper":
            return safe_float(data.get("gk_pass_accuracy", data.get("pass_accuracy")))
        return safe_float(data.get("pass_accuracy"))

    if metric_name == "tackles":
        return safe_float(data.get("tackles_90"))

    if metric_name == "interceptions":
        return safe_float(data.get("interceptions_90"))

    if metric_name == "clearances":
        return safe_float(data.get("clearances_90"))

    if metric_name == "aerial_duels_won":
        return safe_float(data.get("aerial_duels_won_90"))

    if metric_name == "goals_assists":
        return safe_float(data.get("goals_assists_90"))

    if metric_name == "xg_xa":
        return safe_float(data.get("xg_xa_90"))

    if metric_name == "tackles_interceptions":
        return safe_float(data.get("tackles_interceptions_90"))

    # Fiziksel
    if metric_name in [
        "speed_score",
        "stamina_score",
        "strength_score",
        "agility_score",
        "jumping_score",
        "injury_resilience_score"
    ]:
        return safe_float(data.get(metric_name))

    # Risk metrikleri
    if metric_name == "injury_risk":
        return safe_float(data.get("injury_risk"))

    if metric_name == "discipline_risk":
        return safe_float(data.get("discipline_risk"))

    # Kaleci
    if metric_name == "save_percentage":
        return safe_float(data.get("save_percentage"))

    if metric_name == "clean_sheets":
        return safe_float(data.get("clean_sheets_ratio"))

    if metric_name == "psxg_minus_goals_allowed":
        return safe_float(data.get("psxg_minus_goals_allowed"))

    if metric_name == "goals_against":
        return safe_float(data.get("goals_against_90"))

    if metric_name == "long_pass_accuracy":
        return safe_float(data.get("long_pass_accuracy"))

    if metric_name == "crosses_stopped":
        return safe_float(data.get("crosses_stopped"))

    if metric_name == "sweeper_actions":
        return safe_float(data.get("sweeper_actions"))

    return None


def metric_score_hesapla(metric_name, raw_value):
    """
    Her metrik 0-100 arasına normalize edilir.
    Risk metriklerinde de ham skor risk seviyesidir.
    Negatif ağırlıklar bu riski toplam skordan düşürür.
    """

    if raw_value is None:
        return None

    value = safe_float(raw_value)

    thresholds = {
        "minutes_played": 2500,

        "goals": 0.55,
        "assists": 0.35,
        "xg": 0.55,
        "xa": 0.35,
        "shots_on_target": 1.50,
        "key_passes": 2.50,
        "successful_dribbles": 3.00,

        "pass_accuracy": 90,

        "tackles": 3.50,
        "interceptions": 2.50,
        "clearances": 5.00,
        "aerial_duels_won": 4.00,

        "goals_assists": 0.80,
        "xg_xa": 0.80,
        "tackles_interceptions": 5.00,

        "speed_score": 100,
        "stamina_score": 100,
        "strength_score": 100,
        "agility_score": 100,
        "jumping_score": 100,
        "injury_resilience_score": 100,

        "injury_risk": 100,
        "discipline_risk": 100,

        "save_percentage": 85,
        "clean_sheets": 0.45,
        "psxg_minus_goals_allowed": 8,
        "goals_against": 2.50,
        "long_pass_accuracy": 75,
        "crosses_stopped": 35,
        "sweeper_actions": 45
    }

    threshold = thresholds.get(metric_name)

    if threshold is None or threshold <= 0:
        return None

    if metric_name == "goals_against":
        # Kalecide gol yeme düşük olmalı.
        # 0.50 GA/90 çok iyi, 2.50 kötü.
        score = 100 - ((value / threshold) * 100)
        return clamp(score, 0, 100)

    score = value / threshold * 100

    return clamp(score, 0, 100)


def veri_eksik_mi(metric_name, data):
    raw = metric_raw_value_getir(metric_name, data)

    if raw is None:
        return True

    # Risk verisi yoksa 0 dönüyor olabilir, bunu notlarda ayrıca belirteceğiz.
    return False


# ============================================================
# AĞIRLIKLI ANALİZ
# ============================================================

def pozisyon_bazli_agirlikli_skor_hesapla(position_group, weights, data):
    toplam_katki = 0
    toplam_agirlik = 0

    detaylar = []
    eksik_metrikler = []

    for item in weights:
        metric_name = item["metric_name"]
        weight = safe_float(item["weight"])
        description = safe_text(item["description"])

        raw_value = metric_raw_value_getir(metric_name, data)
        metric_score = metric_score_hesapla(metric_name, raw_value)

        if metric_score is None:
            eksik_metrikler.append(metric_name)

            detaylar.append(
                {
                    "metric_name": metric_name,
                    "description": description,
                    "weight": weight,
                    "raw_value": "Veri yok",
                    "metric_score": "Veri yok",
                    "contribution": 0,
                    "used": False
                }
            )

            continue

        contribution = metric_score * weight

        toplam_katki += contribution
        toplam_agirlik += abs(weight)

        detaylar.append(
            {
                "metric_name": metric_name,
                "description": description,
                "weight": weight,
                "raw_value": raw_value,
                "metric_score": metric_score,
                "contribution": contribution,
                "used": True
            }
        )

    if toplam_agirlik <= 0:
        final_score = 0
    else:
        final_score = toplam_katki / toplam_agirlik

    final_score = clamp(final_score, 0, 100)

    data_completeness = 0

    if len(weights) > 0:
        used_count = len([d for d in detaylar if d["used"]])
        data_completeness = used_count / len(weights) * 100

    return {
        "position_group": position_group,
        "final_score": final_score,
        "data_completeness": data_completeness,
        "details": detaylar,
        "missing_metrics": eksik_metrikler
    }


def skor_seviyesi_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "Elit / çok güçlü profil"

    if score >= 70:
        return "Güçlü profil"

    if score >= 60:
        return "İyi / izlenebilir profil"

    if score >= 50:
        return "Orta seviye profil"

    if score >= 40:
        return "Sınırlı profil"

    return "Zayıf veya veri yetersiz profil"


def pozisyon_yorumu_olustur(position_group, score, data_completeness):
    score = safe_float(score)
    data_completeness = safe_float(data_completeness)

    yorumlar = []

    if position_group == "goalkeeper":
        yorumlar.append("Kaleci değerlendirmesinde kurtarış, PSxG farkı, clean sheet, pas ve ceza sahası hakimiyeti dikkate alınır.")
    elif position_group == "center_back":
        yorumlar.append("Stoper değerlendirmesinde hava topu, clearance, interception, tackle ve pas güvenliği ön plandadır.")
    elif position_group == "full_back":
        yorumlar.append("Bek değerlendirmesinde savunma katkısı ile hücumdaki xA/key pass dengesi önemlidir.")
    elif position_group == "defensive_midfielder":
        yorumlar.append("Ön libero değerlendirmesinde pas arası, tackle, pas güvenliği ve disiplin riski önemlidir.")
    elif position_group == "central_midfielder":
        yorumlar.append("Merkez orta saha değerlendirmesinde pas, yaratıcılık, savunma katkısı ve süreklilik birlikte değerlendirilir.")
    elif position_group == "attacking_midfielder":
        yorumlar.append("Ofansif orta saha değerlendirmesinde key pass, xA, asist, dribbling ve skor katkısı önemlidir.")
    elif position_group == "winger":
        yorumlar.append("Kanat değerlendirmesinde gol, asist, xG, xA, dribbling ve anahtar paslar öne çıkar.")
    elif position_group == "striker":
        yorumlar.append("Forvet değerlendirmesinde gol, xG, isabetli şut, hava topu ve süreklilik ağırlıklıdır.")
    else:
        yorumlar.append("Pozisyon grubu net olmadığı için genel analiz ağırlıkları kullanılmıştır.")

    if score >= 70:
        yorumlar.append("Pozisyonuna göre güçlü sinyal veriyor.")
    elif score >= 55:
        yorumlar.append("Pozisyonuna göre izlenebilir seviyede.")
    else:
        yorumlar.append("Pozisyonuna göre skor sınırlı veya veri eksikliği yüksek.")

    if data_completeness < 50:
        yorumlar.append("Veri tamamlanma oranı düşük. Bu analiz düşük güvenle yorumlanmalıdır.")
    elif data_completeness < 75:
        yorumlar.append("Veri tamamlanma oranı orta seviyede. Eksik veri başlıkları kontrol edilmeli.")
    else:
        yorumlar.append("Veri tamamlanma oranı iyi seviyede.")

    return "\n".join(["- " + yorum for yorum in yorumlar])


# ============================================================
# ANA ANALİZ
# ============================================================

def oyuncu_pozisyon_agirlik_analizi_getir(player_name, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        oyuncu = oyuncu_bul(cursor, player_name)

        if oyuncu is None:
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "Oyuncu bulunamadı.",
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

        general_stats = oyuncu_genel_stats_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        gk_stats = goalkeeper_stats_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        physical = physical_profile_getir(
            cursor,
            oyuncu["id"]
        )

        injury = injury_risk_getir(
            cursor,
            oyuncu["id"]
        )

        discipline = discipline_risk_getir(
            cursor,
            oyuncu["id"],
            season,
            competition
        )

        weights = position_weights_getir(
            cursor,
            position_group
        )

        data = {}

        data.update(general_stats)
        data.update(gk_stats)
        data.update(physical)
        data.update(injury)
        data.update(discipline)

        data["position_group"] = position_group

        weighted_result = pozisyon_bazli_agirlikli_skor_hesapla(
            position_group,
            weights,
            data
        )

        cursor.close()
        conn.close()

        return {
            "found": True,
            "player_id": oyuncu["id"],
            "full_name": oyuncu["full_name"],
            "season": safe_text(general_stats.get("season", season), safe_text(season, "Bilinmiyor")),
            "competition": safe_text(general_stats.get("competition", competition), safe_text(competition, "Bilinmiyor")),
            "position": position_result,
            "general_stats": general_stats,
            "gk_stats": gk_stats,
            "physical": physical,
            "injury": injury,
            "discipline": discipline,
            "weights": weights,
            "weighted_result": weighted_result
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "found": False,
            "message": "Pozisyon bazlı analiz sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


def pozisyon_agirlik_analizi_raporu_olustur(player_name, season=None, competition=None):
    sonuc = oyuncu_pozisyon_agirlik_analizi_getir(
        player_name,
        season,
        competition
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI POZİSYON AĞIRLIK ANALİZİ
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    position = sonuc["position"]
    weighted = sonuc["weighted_result"]
    general_stats = sonuc["general_stats"]
    injury = sonuc["injury"]
    discipline = sonuc["discipline"]
    physical = sonuc["physical"]
    gk_stats = sonuc["gk_stats"]

    final_score = weighted["final_score"]
    data_completeness = weighted["data_completeness"]

    rapor = f"""
========================================
      KOÇ AI POZİSYON BAZLI AĞIRLIK ANALİZİ
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {safe_text(position.get('position_group'))}
Pozisyon Açıklaması: {safe_text(position.get('position_description'))}
Pozisyon Güven Skoru: %{safe_text(position.get('confidence'))}
Pozisyon Belirleme Yöntemi: {safe_text(position.get('method'))}

========================================
1. POZİSYON BAZLI GENEL SKOR
========================================

Pozisyon Ağırlıklı Skor: %{format_number(final_score)}
Seviye: {skor_seviyesi_getir(final_score)}
Veri Tamamlanma Oranı: %{format_number(data_completeness)}

========================================
2. TEMEL VERİ ÖZETİ
========================================

Dakika: {int(safe_float(general_stats.get('minutes_played')))}
Gol: {int(safe_float(general_stats.get('goals')))}
Asist: {int(safe_float(general_stats.get('assists')))}
xG: {format_number(general_stats.get('xg'))}
xA: {format_number(general_stats.get('xa'))}

Gol/90: {format_number(general_stats.get('goals_90'))}
Asist/90: {format_number(general_stats.get('assists_90'))}
xG/90: {format_number(general_stats.get('xg_90'))}
xA/90: {format_number(general_stats.get('xa_90'))}

Tackle/90: {format_number(general_stats.get('tackles_90'))}
Interception/90: {format_number(general_stats.get('interceptions_90'))}
Clearance/90: {format_number(general_stats.get('clearances_90'))}
Hava Topu/90: {format_number(general_stats.get('aerial_duels_won_90'))}
Pas İsabeti: %{format_number(general_stats.get('pass_accuracy'))}

========================================
3. V2 VERİ KATMANI
========================================

Sakatlık Verisi: {'Var' if injury.get('injury_data_available') else 'Yok'}
Sakatlık Risk Skoru: %{format_number(injury.get('injury_risk'))}
Sakatlık Notu: {safe_text(injury.get('injury_note'))}

Disiplin Verisi: {'Var' if discipline.get('discipline_data_available') else 'Yok'}
Disiplin Risk Skoru: %{format_number(discipline.get('discipline_risk'))}
Disiplin Notu: {safe_text(discipline.get('discipline_note'))}

Fiziksel Profil Verisi: {'Var' if len(physical) > 0 else 'Yok'}
Hız Skoru: {safe_text(physical.get('speed_score'), 'Veri yok')}
Stamina Skoru: {safe_text(physical.get('stamina_score'), 'Veri yok')}
Güç Skoru: {safe_text(physical.get('strength_score'), 'Veri yok')}
Çeviklik Skoru: {safe_text(physical.get('agility_score'), 'Veri yok')}

Kaleci Verisi: {'Var' if len(gk_stats) > 0 else 'Yok'}
Kurtarış Yüzdesi: {safe_text(gk_stats.get('save_percentage'), 'Veri yok')}
Clean Sheet Oranı: {safe_text(format_number(gk_stats.get('clean_sheets_ratio')), 'Veri yok')}
PSxG - Yenen Gol: {safe_text(gk_stats.get('psxg_minus_goals_allowed'), 'Veri yok')}

========================================
4. METRİK BAZLI AĞIRLIK DETAYI
========================================
"""

    for detay in weighted["details"]:
        used_text = "Kullanıldı" if detay["used"] else "Veri yok"

        raw = detay["raw_value"]
        score = detay["metric_score"]
        contribution = detay["contribution"]

        if detay["used"]:
            raw_text = format_number(raw)
            score_text = "%" + str(format_number(score))
            contribution_text = format_number(contribution)
        else:
            raw_text = "Veri yok"
            score_text = "Veri yok"
            contribution_text = "0"

        rapor += f"""
Metrik: {detay['metric_name']}
Açıklama: {detay['description']}
Ağırlık: {detay['weight']}
Ham Değer: {raw_text}
Metrik Skoru: {score_text}
Skora Katkı: {contribution_text}
Durum: {used_text}
----------------------------------------
"""

    rapor += f"""

========================================
5. EKSİK METRİKLER
========================================
"""

    if len(weighted["missing_metrics"]) == 0:
        rapor += "Eksik metrik yok veya tüm gerekli metrikler hesaplanabildi.\n"
    else:
        for metric in weighted["missing_metrics"]:
            rapor += f"- {metric}\n"

    rapor += f"""

========================================
6. KOÇ AI POZİSYON YORUMU
========================================

{pozisyon_yorumu_olustur(position.get('position_group'), final_score, data_completeness)}

========================================
7. SONRAKİ ADIM
========================================

Bu skor artık oyuncunun pozisyonuna göre yorumlanmıştır.

Sonraki motorlar:
60 - Veri güven skoru v2
61 - Sakatlık riski motoru
62 - Sözleşme ve maliyet motoru
63 - Kaleci analiz motoru
64 - Defans analiz motoru
65 - Orta saha analiz motoru
66 - Hücum analiz motoru v2
67 - Genel scout karar motoru
"""

    return rapor


# ============================================================
# AĞIRLIK LİSTELEME RAPORU
# ============================================================

def pozisyon_agirliklarini_listele_raporu_olustur(position_group="all"):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "position_analysis_weights"):
            cursor.close()
            conn.close()

            return """
position_analysis_weights tablosu bulunamadı.
Önce 56. menüyü çalıştır.
"""

        if position_group is None or str(position_group).strip() == "" or position_group == "all":
            cursor.execute(
                """
                SELECT
                    position_group,
                    metric_name,
                    weight,
                    description
                FROM position_analysis_weights
                ORDER BY position_group ASC, weight DESC;
                """
            )
        else:
            cursor.execute(
                """
                SELECT
                    position_group,
                    metric_name,
                    weight,
                    description
                FROM position_analysis_weights
                WHERE position_group = %s
                ORDER BY weight DESC;
                """,
                (position_group,)
            )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        rapor = f"""
========================================
      KOÇ AI POZİSYON AĞIRLIKLARI
========================================

Filtre: {safe_text(position_group, 'all')}
Kayıt Sayısı: {len(rows)}

========================================
AĞIRLIKLAR
========================================
"""

        aktif_grup = None

        for row in rows:
            grup = safe_text(row[0])

            if aktif_grup != grup:
                aktif_grup = grup
                rapor += f"""

--- {aktif_grup} ---
"""

            rapor += f"- {row[1]} | Ağırlık: {row[2]} | {row[3]}\n"

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
Pozisyon ağırlıkları listelenirken hata oluştu:
{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def pozisyon_agirlik_analiz_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    position_group="all"
):
    islem = safe_text(islem, "")

    if islem == "1":
        return pozisyon_agirlik_analizi_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return pozisyon_agirliklarini_listele_raporu_olustur(
            position_group
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu pozisyon bazlı ağırlık analizi
2 - Pozisyon analiz ağırlıklarını listele
"""