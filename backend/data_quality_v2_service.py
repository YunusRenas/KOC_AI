from psycopg2 import sql as pgsql
from db import get_connection
from position_classification_service import oyuncu_pozisyon_siniflandir


# ============================================================
# KOÇ AI - VERİ GÜVEN SKORU V2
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


def tablo_kayit_sayisi_getir(cursor, tablo_adi, player_id):
    if not tablo_var_mi(cursor, tablo_adi):
        return 0

    cursor.execute(
        pgsql.SQL("SELECT COUNT(*) FROM {} WHERE player_id = %s;").format(
            pgsql.Identifier(tablo_adi)
        ),
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return 0

    return safe_int(row[0])


# ============================================================
# ANA VERİLER
# ============================================================

def oyuncu_stats_verisi_getir(cursor, player_id, season=None, competition=None):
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

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "starts": safe_int(row[3]),
        "minutes_played": safe_float(row[4]),
        "goals": safe_float(row[5]),
        "assists": safe_float(row[6]),
        "shots": safe_float(row[7]),
        "shots_on_target": safe_float(row[8]),
        "key_passes": safe_float(row[9]),
        "successful_dribbles": safe_float(row[10]),
        "pass_accuracy": safe_float(row[11]),
        "tackles": safe_float(row[12]),
        "interceptions": safe_float(row[13]),
        "clearances": safe_float(row[14]),
        "aerial_duels_won": safe_float(row[15]),
        "xg": safe_float(row[16]),
        "xa": safe_float(row[17])
    }


def kaleci_verisi_var_mi(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "goalkeeper_stats"):
        return False

    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT COUNT(*)
        FROM goalkeeper_stats
        WHERE """ + " AND ".join(where_parts) + """;
    """

    cursor.execute(sql, tuple(params))

    row = cursor.fetchone()

    if row is None:
        return False

    return safe_int(row[0]) > 0


def disiplin_verisi_var_mi(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "player_discipline"):
        return False

    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT COUNT(*)
        FROM player_discipline
        WHERE """ + " AND ".join(where_parts) + """;
    """

    cursor.execute(sql, tuple(params))

    row = cursor.fetchone()

    if row is None:
        return False

    return safe_int(row[0]) > 0


# ============================================================
# SKOR HESAPLAMA
# ============================================================

def dakika_guven_skoru_hesapla(minutes):
    minutes = safe_float(minutes)

    if minutes >= 2500:
        return 100, "Çok yüksek"

    if minutes >= 1800:
        return 90, "Yüksek"

    if minutes >= 1200:
        return 75, "İyi"

    if minutes >= 700:
        return 60, "Orta"

    if minutes >= 300:
        return 40, "Düşük"

    if minutes > 0:
        return 20, "Çok düşük"

    return 0, "Dakika verisi yok"


def temel_istatistik_guven_skoru_hesapla(stats, position_group):
    if len(stats) == 0:
        return {
            "score": 0,
            "attacking_data_available": False,
            "defensive_data_available": False,
            "note": "player_stats verisi bulunamadı."
        }

    score = 25

    minutes = safe_float(stats.get("minutes_played"))

    if minutes > 0:
        score += 15

    attacking_data_available = False
    defensive_data_available = False

    attacking_sum = (
        safe_float(stats.get("goals"))
        + safe_float(stats.get("assists"))
        + safe_float(stats.get("shots"))
        + safe_float(stats.get("shots_on_target"))
        + safe_float(stats.get("key_passes"))
        + safe_float(stats.get("successful_dribbles"))
        + safe_float(stats.get("xg"))
        + safe_float(stats.get("xa"))
    )

    defensive_sum = (
        safe_float(stats.get("tackles"))
        + safe_float(stats.get("interceptions"))
        + safe_float(stats.get("clearances"))
        + safe_float(stats.get("aerial_duels_won"))
    )

    if attacking_sum > 0:
        attacking_data_available = True
        score += 25

    if defensive_sum > 0:
        defensive_data_available = True
        score += 25

    if safe_float(stats.get("pass_accuracy")) > 0:
        score += 10

    if position_group in ["winger", "striker", "attacking_midfielder"]:
        if not attacking_data_available:
            score -= 20

    if position_group in ["center_back", "full_back", "defensive_midfielder", "central_midfielder"]:
        if not defensive_data_available:
            score -= 20

    score = clamp(score, 0, 100)

    note = "Temel istatistik verisi mevcut."

    if not attacking_data_available and not defensive_data_available:
        note = "Temel istatistik var ama hücum/savunma metrikleri zayıf veya boş görünüyor."

    return {
        "score": score,
        "attacking_data_available": attacking_data_available,
        "defensive_data_available": defensive_data_available,
        "note": note
    }


def v2_veri_kapsam_skoru_hesapla(
    injury_available,
    contract_available,
    market_available,
    physical_available,
    discipline_available,
    scout_available,
    goalkeeper_available,
    position_group
):
    score = 0
    max_score = 0

    max_score += 20
    if injury_available:
        score += 20

    max_score += 15
    if contract_available:
        score += 15

    max_score += 15
    if market_available:
        score += 15

    max_score += 15
    if physical_available:
        score += 15

    max_score += 10
    if discipline_available:
        score += 10

    max_score += 10
    if scout_available:
        score += 10

    if position_group == "goalkeeper":
        max_score += 15
        if goalkeeper_available:
            score += 15

    if max_score <= 0:
        return 0

    return clamp(score / max_score * 100, 0, 100)


def genel_veri_guven_skoru_hesapla(
    minutes_score,
    position_confidence,
    base_stats_score,
    v2_scope_score,
    goalkeeper_available,
    position_group
):
    if position_group == "goalkeeper":
        score = (
            minutes_score * 0.20
            + position_confidence * 0.15
            + base_stats_score * 0.10
            + v2_scope_score * 0.30
        )

        if goalkeeper_available:
            score += 25
        else:
            score -= 20

        return clamp(score, 0, 100)

    score = (
        minutes_score * 0.30
        + position_confidence * 0.25
        + base_stats_score * 0.30
        + v2_scope_score * 0.15
    )

    return clamp(score, 0, 100)


def veri_guven_seviyesi_getir(score):
    score = safe_float(score)

    if score >= 85:
        return "Çok yüksek veri güveni"

    if score >= 70:
        return "Yüksek veri güveni"

    if score >= 55:
        return "Orta veri güveni"

    if score >= 40:
        return "Düşük veri güveni"

    return "Çok düşük veri güveni"


def analiz_kullanilabilirlik_karari_getir(score, position_group, goalkeeper_available):
    score = safe_float(score)

    if position_group == "goalkeeper" and not goalkeeper_available:
        return "Kaleci analizi için özel kaleci verisi eksik. Analiz düşük güvenle yapılmalı."

    if score >= 70:
        return "Bu oyuncu için analiz güvenilir şekilde yapılabilir."

    if score >= 55:
        return "Bu oyuncu analiz edilebilir ama eksik veri notları dikkate alınmalı."

    if score >= 40:
        return "Analiz yapılabilir ancak karar güveni düşüktür."

    return "Bu oyuncu için veri yetersiz. Önce veri tamamlanmalı."


# ============================================================
# EKSİK VERİ NOTLARI
# ============================================================

def eksik_veri_notlari_olustur(
    stats,
    position_group,
    attacking_available,
    defensive_available,
    goalkeeper_available,
    injury_available,
    contract_available,
    market_available,
    physical_available,
    discipline_available,
    scout_available
):
    notes = []

    if len(stats) == 0:
        notes.append("player_stats verisi yok.")

    if safe_float(stats.get("minutes_played")) < 700:
        notes.append("Dakika verisi düşük. Oyuncu hakkında güvenilir karar vermek zor olabilir.")

    if position_group == "unknown":
        notes.append("Pozisyon grubu net değil. 57 ile player_positions.csv dosyasına manuel pozisyon girilmeli.")

    if position_group in ["winger", "striker", "attacking_midfielder"] and not attacking_available:
        notes.append("Hücum oyuncusu için hücum metrikleri eksik veya zayıf.")

    if position_group in ["center_back", "full_back", "defensive_midfielder", "central_midfielder"] and not defensive_available:
        notes.append("Savunma/orta saha oyuncusu için savunma metrikleri eksik veya zayıf.")

    if position_group == "goalkeeper" and not goalkeeper_available:
        notes.append("Kaleci için goalkeeper_stats verisi yok.")

    if not injury_available:
        notes.append("Sakatlık geçmişi verisi yok.")

    if not contract_available:
        notes.append("Sözleşme / maaş verisi yok.")

    if not market_available:
        notes.append("Piyasa değeri verisi yok.")

    if not physical_available:
        notes.append("Fiziksel profil verisi yok.")

    if not discipline_available:
        notes.append("Disiplin / kart verisi yok.")

    if not scout_available:
        notes.append("Scout gözlem notu yok.")

    if len(notes) == 0:
        notes.append("Kritik eksik veri görünmüyor.")

    return notes


# ============================================================
# TABLOYA KAYDETME
# ============================================================

def player_data_quality_kaydet(cursor, sonuc):
    if not tablo_var_mi(cursor, "player_data_quality"):
        return False

    cursor.execute(
        """
        INSERT INTO player_data_quality (
            player_id,
            season,
            competition,
            data_confidence_score,
            minutes_confidence,
            attacking_data_available,
            defensive_data_available,
            goalkeeper_data_available,
            injury_data_available,
            contract_data_available,
            scout_note_available,
            missing_data_notes,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (player_id, season, competition)
        DO UPDATE SET
            data_confidence_score = EXCLUDED.data_confidence_score,
            minutes_confidence = EXCLUDED.minutes_confidence,
            attacking_data_available = EXCLUDED.attacking_data_available,
            defensive_data_available = EXCLUDED.defensive_data_available,
            goalkeeper_data_available = EXCLUDED.goalkeeper_data_available,
            injury_data_available = EXCLUDED.injury_data_available,
            contract_data_available = EXCLUDED.contract_data_available,
            scout_note_available = EXCLUDED.scout_note_available,
            missing_data_notes = EXCLUDED.missing_data_notes,
            created_at = CURRENT_TIMESTAMP;
        """,
        (
            sonuc["player_id"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["data_confidence_score"],
            sonuc["minutes_confidence"],
            sonuc["attacking_data_available"],
            sonuc["defensive_data_available"],
            sonuc["goalkeeper_data_available"],
            sonuc["injury_data_available"],
            sonuc["contract_data_available"],
            sonuc["scout_note_available"],
            sonuc["missing_data_notes_text"]
        )
    )

    return True


# ============================================================
# ANA ANALİZ
# ============================================================

def oyuncu_veri_guven_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "player_data_quality"):
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "player_data_quality tablosu yok. Önce 56. menüyü çalıştır.",
                "player_name": player_name
            }

        oyuncu = oyuncu_bul(cursor, player_name)

        if oyuncu is None:
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "Oyuncu veritabanında bulunamadı.",
                "player_name": player_name
            }

        player_id = oyuncu["id"]
        full_name = oyuncu["full_name"]

        stats = oyuncu_stats_verisi_getir(
            cursor,
            player_id,
            season,
            competition
        )

        final_season = safe_text(stats.get("season"), safe_text(season, "Bilinmiyor"))
        final_competition = safe_text(stats.get("competition"), safe_text(competition, "Bilinmiyor"))

        position_result = oyuncu_pozisyon_siniflandir(
            full_name,
            season,
            competition,
            update_table=False
        )

        position_group = safe_text(position_result.get("position_group"), "unknown")
        position_confidence = safe_float(position_result.get("confidence"))

        minutes = safe_float(stats.get("minutes_played"))

        minutes_score, minutes_confidence = dakika_guven_skoru_hesapla(minutes)

        base_stats = temel_istatistik_guven_skoru_hesapla(
            stats,
            position_group
        )

        injury_available = tablo_kayit_sayisi_getir(cursor, "player_injuries", player_id) > 0
        contract_available = tablo_kayit_sayisi_getir(cursor, "player_contracts", player_id) > 0
        market_available = tablo_kayit_sayisi_getir(cursor, "player_market_values", player_id) > 0
        physical_available = tablo_kayit_sayisi_getir(cursor, "player_physical_profiles", player_id) > 0
        scout_available = tablo_kayit_sayisi_getir(cursor, "player_scout_notes", player_id) > 0

        discipline_available = disiplin_verisi_var_mi(
            cursor,
            player_id,
            final_season,
            final_competition
        )

        goalkeeper_available = kaleci_verisi_var_mi(
            cursor,
            player_id,
            final_season,
            final_competition
        )

        v2_scope_score = v2_veri_kapsam_skoru_hesapla(
            injury_available,
            contract_available,
            market_available,
            physical_available,
            discipline_available,
            scout_available,
            goalkeeper_available,
            position_group
        )

        data_confidence_score = genel_veri_guven_skoru_hesapla(
            minutes_score,
            position_confidence,
            base_stats["score"],
            v2_scope_score,
            goalkeeper_available,
            position_group
        )

        missing_notes = eksik_veri_notlari_olustur(
            stats,
            position_group,
            base_stats["attacking_data_available"],
            base_stats["defensive_data_available"],
            goalkeeper_available,
            injury_available,
            contract_available,
            market_available,
            physical_available,
            discipline_available,
            scout_available
        )

        sonuc = {
            "found": True,
            "player_id": player_id,
            "full_name": full_name,
            "season": final_season,
            "competition": final_competition,

            "position_group": position_group,
            "position_description": safe_text(position_result.get("position_description")),
            "position_confidence": position_confidence,
            "position_method": safe_text(position_result.get("method")),

            "minutes": minutes,
            "minutes_score": minutes_score,
            "minutes_confidence": minutes_confidence,

            "base_stats_score": base_stats["score"],
            "base_stats_note": base_stats["note"],

            "v2_scope_score": v2_scope_score,

            "attacking_data_available": base_stats["attacking_data_available"],
            "defensive_data_available": base_stats["defensive_data_available"],
            "goalkeeper_data_available": goalkeeper_available,
            "injury_data_available": injury_available,
            "contract_data_available": contract_available or market_available,
            "market_data_available": market_available,
            "physical_data_available": physical_available,
            "discipline_data_available": discipline_available,
            "scout_note_available": scout_available,

            "data_confidence_score": data_confidence_score,
            "data_confidence_level": veri_guven_seviyesi_getir(data_confidence_score),
            "analysis_decision": analiz_kullanilabilirlik_karari_getir(
                data_confidence_score,
                position_group,
                goalkeeper_available
            ),

            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            player_data_quality_kaydet(cursor, sonuc)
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
            "message": "Veri güven analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def oyuncu_veri_guven_raporu_olustur(player_name, season=None, competition=None):
    sonuc = oyuncu_veri_guven_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI VERİ GÜVEN SKORU V2
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    rapor = f"""
========================================
      KOÇ AI VERİ GÜVEN SKORU V2
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

========================================
1. GENEL VERİ GÜVEN SONUCU
========================================

Veri Güven Skoru: %{round(sonuc['data_confidence_score'], 2)}
Seviye: {sonuc['data_confidence_level']}

Analiz Kararı:
{sonuc['analysis_decision']}

========================================
2. POZİSYON GÜVENİ
========================================

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Açıklaması: {sonuc['position_description']}
Pozisyon Güven Skoru: %{round(sonuc['position_confidence'], 2)}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

========================================
3. DAKİKA VE TEMEL İSTATİSTİK GÜVENİ
========================================

Dakika: {int(sonuc['minutes'])}
Dakika Güven Skoru: %{round(sonuc['minutes_score'], 2)}
Dakika Güveni: {sonuc['minutes_confidence']}

Temel İstatistik Güven Skoru: %{round(sonuc['base_stats_score'], 2)}
Temel İstatistik Notu:
{sonuc['base_stats_note']}

========================================
4. VERİ KAPSAMI
========================================

Hücum Verisi Var mı: {evet_hayir(sonuc['attacking_data_available'])}
Savunma Verisi Var mı: {evet_hayir(sonuc['defensive_data_available'])}
Kaleci Verisi Var mı: {evet_hayir(sonuc['goalkeeper_data_available'])}

Sakatlık Verisi Var mı: {evet_hayir(sonuc['injury_data_available'])}
Sözleşme/Piyasa Verisi Var mı: {evet_hayir(sonuc['contract_data_available'])}
Fiziksel Profil Var mı: {evet_hayir(sonuc['physical_data_available'])}
Disiplin Verisi Var mı: {evet_hayir(sonuc['discipline_data_available'])}
Scout Notu Var mı: {evet_hayir(sonuc['scout_note_available'])}

V2 Veri Kapsam Skoru: %{round(sonuc['v2_scope_score'], 2)}

========================================
5. EKSİK VERİ NOTLARI
========================================
"""

    for note in sonuc["missing_data_notes"]:
        rapor += f"- {note}\n"

    rapor += """

========================================
6. KOÇ AI NOTU
========================================

Bu rapor, oyuncu analizlerinin ne kadar güvenilir yapılabileceğini gösterir.

Önemli:
- Veri güveni düşükse oyuncu hakkında kesin transfer kararı verilmemeli.
- Eksik veri başlıkları 57. menüdeki CSV dosyalarıyla tamamlanabilir.
- Kaleci analizi için goalkeeper_stats verisi özellikle önemlidir.
- Sakatlık, sözleşme ve piyasa değeri verileri transfer kararının risk tarafını güçlendirir.

Bu analiz player_data_quality tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU VERİ GÜVEN ANALİZİ
# ============================================================

def toplu_veri_guven_skoru_uret(limit=1000, season=None, competition=None):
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

        toplam = 0
        basarili = 0
        hata = 0

        skorlar = []

        for row in players:
            full_name = row[1]
            toplam += 1

            sonuc = oyuncu_veri_guven_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                basarili += 1

                skorlar.append(
                    {
                        "full_name": sonuc["full_name"],
                        "score": sonuc["data_confidence_score"],
                        "level": sonuc["data_confidence_level"],
                        "position_group": sonuc["position_group"]
                    }
                )
            else:
                hata += 1

        skorlar = sorted(
            skorlar,
            key=lambda x: x["score"],
            reverse=True
        )

        ortalama = 0

        if len(skorlar) > 0:
            toplam_skor = sum([item["score"] for item in skorlar])
            ortalama = toplam_skor / len(skorlar)

        rapor = f"""
========================================
      KOÇ AI TOPLU VERİ GÜVEN SKORU V2
========================================

İşlenen Oyuncu: {toplam}
Başarılı: {basarili}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

Ortalama Veri Güven Skoru: %{round(ortalama, 2)}

========================================
1. EN YÜKSEK 30 VERİ GÜVEN SKORU
========================================
"""

        for item in skorlar[:30]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"%{round(item['score'], 2)} | "
                f"{item['level']}\n"
            )

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Bu işlem player_data_quality tablosunu günceller.
Bundan sonraki scout karar motorunda bu veri güven skorları kullanılacak.

Veri güveni düşük oyuncular için:
- Pozisyon bilgisi
- Sakatlık geçmişi
- Sözleşme / piyasa değeri
- Kaleci özel verileri
- Fiziksel profil
- Scout notları

tamamlanmalıdır.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU VERİ GÜVEN SKORU V2
========================================

Toplu veri güven analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def veri_guven_sistemi_v2_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return oyuncu_veri_guven_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_veri_guven_skoru_uret(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu veri güven skoru v2
2 - Toplu veri güven skoru üret ve kaydet
"""