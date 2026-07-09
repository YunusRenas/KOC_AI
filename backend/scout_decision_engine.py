from db import get_connection

from position_classification_service import oyuncu_pozisyon_siniflandir
from data_quality_v2_service import oyuncu_veri_guven_analizi_getir
from injury_risk_engine import oyuncu_sakatlik_risk_analizi_getir
from financial_value_engine import oyuncu_maliyet_deger_analizi_getir

from goalkeeper_analysis_engine import kaleci_analizi_getir
from defender_analysis_engine import defans_analizi_getir
from midfielder_analysis_engine import orta_saha_analizi_getir
from attacker_analysis_engine import hucum_analizi_getir


# ============================================================
# KOÇ AI - GENEL SCOUT KARAR MOTORU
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
# SCOUT KARAR TABLOSU
# ============================================================

def scout_karar_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS scout_decision_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            position_group VARCHAR(50),
            selected_engine VARCHAR(100),
            role_score NUMERIC(6, 2),
            data_confidence_score NUMERIC(6, 2),
            injury_risk_score NUMERIC(6, 2),
            financial_risk_score NUMERIC(6, 2),
            value_score NUMERIC(6, 2),
            total_risk_score NUMERIC(6, 2),
            final_scout_score NUMERIC(6, 2),
            data_completeness NUMERIC(6, 2),
            decision_label VARCHAR(100),
            priority_level VARCHAR(100),
            recommendation TEXT,
            missing_data_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_scout_decision_player_id
        ON scout_decision_assessments(player_id);
        """
    )


def scout_karar_kaydet(cursor, sonuc):
    scout_karar_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO scout_decision_assessments (
            player_id,
            season,
            competition,
            position_group,
            selected_engine,
            role_score,
            data_confidence_score,
            injury_risk_score,
            financial_risk_score,
            value_score,
            total_risk_score,
            final_scout_score,
            data_completeness,
            decision_label,
            priority_level,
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
            sonuc["selected_engine"],
            sonuc["role_score"],
            sonuc["data_confidence_score"],
            sonuc["injury_risk_score"],
            sonuc["financial_risk_score"],
            sonuc["value_score"],
            sonuc["total_risk_score"],
            sonuc["final_scout_score"],
            sonuc["data_completeness"],
            sonuc["decision_label"],
            sonuc["priority_level"],
            sonuc["recommendation"],
            sonuc["missing_data_notes_text"]
        )
    )


# ============================================================
# DOĞRU MOTORU SEÇME
# ============================================================

def pozisyona_gore_motor_calistir(player_name, position_group, season=None, competition=None):
    if position_group == "goalkeeper":
        sonuc = kaleci_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        return {
            "selected_engine": "goalkeeper_analysis_engine",
            "role_score": safe_float(sonuc.get("goalkeeper_score")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "level_text": safe_text(sonuc.get("level_text")),
            "engine_recommendation": safe_text(sonuc.get("recommendation")),
            "engine_result": sonuc
        }

    if position_group in ["center_back", "full_back"]:
        sonuc = defans_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        return {
            "selected_engine": "defender_analysis_engine",
            "role_score": safe_float(sonuc.get("defender_score")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "level_text": safe_text(sonuc.get("level_text")),
            "engine_recommendation": safe_text(sonuc.get("recommendation")),
            "engine_result": sonuc
        }

    if position_group in [
        "defensive_midfielder",
        "central_midfielder",
        "attacking_midfielder"
    ]:
        sonuc = orta_saha_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        return {
            "selected_engine": "midfielder_analysis_engine",
            "role_score": safe_float(sonuc.get("midfielder_score")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "level_text": safe_text(sonuc.get("level_text")),
            "engine_recommendation": safe_text(sonuc.get("recommendation")),
            "engine_result": sonuc
        }

    if position_group in ["winger", "striker"]:
        sonuc = hucum_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        return {
            "selected_engine": "attacker_analysis_engine",
            "role_score": safe_float(sonuc.get("attacker_score")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "level_text": safe_text(sonuc.get("level_text")),
            "engine_recommendation": safe_text(sonuc.get("recommendation")),
            "engine_result": sonuc
        }

    return {
        "selected_engine": "no_position_engine",
        "role_score": 0,
        "data_completeness": 0,
        "level_text": "Pozisyon bilinmediği için özel motor seçilemedi.",
        "engine_recommendation": "Önce oyuncunun pozisyonu netleştirilmeli.",
        "engine_result": {}
    }


# ============================================================
# YARDIMCI ANALİZLER
# ============================================================

def veri_guven_skoru_getir(player_name, season=None, competition=None):
    try:
        sonuc = oyuncu_veri_guven_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        if not sonuc.get("found", False):
            return {
                "available": False,
                "data_confidence_score": 0,
                "level": "Veri yok",
                "decision": safe_text(sonuc.get("message")),
                "missing_notes": []
            }

        return {
            "available": True,
            "data_confidence_score": safe_float(sonuc.get("data_confidence_score")),
            "level": safe_text(sonuc.get("data_confidence_level")),
            "decision": safe_text(sonuc.get("analysis_decision")),
            "missing_notes": sonuc.get("missing_data_notes", [])
        }

    except Exception as e:
        return {
            "available": False,
            "data_confidence_score": 0,
            "level": "Hata",
            "decision": "Veri güven motoru çalıştırılamadı: " + repr(e),
            "missing_notes": []
        }


def sakatlik_skoru_getir(player_name):
    try:
        sonuc = oyuncu_sakatlik_risk_analizi_getir(
            player_name,
            save_to_db=True
        )

        if not sonuc.get("found", False):
            return {
                "available": False,
                "injury_risk_score": 0,
                "risk_level": "Veri yok",
                "impact": safe_text(sonuc.get("message"))
            }

        return {
            "available": sonuc.get("injury_count", 0) > 0,
            "injury_risk_score": safe_float(sonuc.get("risk_score")),
            "risk_level": safe_text(sonuc.get("risk_level")),
            "impact": safe_text(sonuc.get("transfer_impact"))
        }

    except Exception as e:
        return {
            "available": False,
            "injury_risk_score": 0,
            "risk_level": "Hata",
            "impact": "Sakatlık motoru çalıştırılamadı: " + repr(e)
        }


def finans_skoru_getir(player_name, season=None, competition=None):
    try:
        sonuc = oyuncu_maliyet_deger_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=True
        )

        if not sonuc.get("found", False):
            return {
                "available": False,
                "financial_risk_score": 0,
                "value_score": 0,
                "cost_level": "Veri yok",
                "recommendation": safe_text(sonuc.get("message"))
            }

        return {
            "available": sonuc.get("cost_data_available", False),
            "financial_risk_score": safe_float(sonuc.get("financial_risk_score")),
            "value_score": safe_float(sonuc.get("value_score")),
            "cost_level": safe_text(sonuc.get("cost_level")),
            "recommendation": safe_text(sonuc.get("recommendation"))
        }

    except Exception as e:
        return {
            "available": False,
            "financial_risk_score": 0,
            "value_score": 0,
            "cost_level": "Hata",
            "recommendation": "Finans motoru çalıştırılamadı: " + repr(e)
        }


# ============================================================
# FİNAL SKOR VE KARAR
# ============================================================

def toplam_risk_skoru_hesapla(injury_risk, financial_risk, data_confidence, injury_available, financial_available):
    injury_part = safe_float(injury_risk)

    if not injury_available:
        injury_part = 35

    financial_part = safe_float(financial_risk)

    if not financial_available:
        financial_part = 40

    data_risk = 100 - safe_float(data_confidence)

    total_risk = (
        injury_part * 0.35
        + financial_part * 0.35
        + data_risk * 0.30
    )

    return clamp(total_risk, 0, 100)


def final_scout_skoru_hesapla(role_score, data_confidence, value_score, total_risk, financial_available):
    role_score = safe_float(role_score)
    data_confidence = safe_float(data_confidence)
    total_risk = safe_float(total_risk)

    if financial_available:
        value_part = safe_float(value_score)
    else:
        value_part = 50

    final_score = (
        role_score * 0.55
        + data_confidence * 0.20
        + value_part * 0.15
        + (100 - total_risk) * 0.10
    )

    return clamp(final_score, 0, 100)


def karar_etiketi_getir(final_score, total_risk, data_confidence, position_group):
    final_score = safe_float(final_score)
    total_risk = safe_float(total_risk)
    data_confidence = safe_float(data_confidence)

    if position_group == "unknown":
        return "Veri yetersiz"

    if data_confidence < 40:
        return "Veri yetersiz"

    if total_risk >= 75:
        return "Riskli aday"

    if final_score >= 80 and total_risk <= 55 and data_confidence >= 65:
        return "Transfer listesine al"

    if final_score >= 70 and total_risk <= 65:
        return "Detaylı izle"

    if final_score >= 60:
        return "Alternatiflerle karşılaştır"

    if final_score >= 50:
        return "Geniş listede tut"

    return "Öncelikli değil"


def oncelik_seviyesi_getir(decision_label, final_score):
    final_score = safe_float(final_score)

    if decision_label == "Transfer listesine al":
        return "A öncelik"

    if decision_label == "Detaylı izle":
        return "B öncelik"

    if decision_label == "Alternatiflerle karşılaştır":
        return "C öncelik"

    if decision_label == "Geniş listede tut":
        return "D öncelik"

    if decision_label == "Riskli aday":
        return "Riskli"

    if decision_label == "Veri yetersiz":
        return "Veri tamamlanmalı"

    return "Düşük öncelik"


def final_tavsiye_olustur(
    decision_label,
    position_group,
    role_score,
    data_confidence,
    total_risk,
    injury_info,
    financial_info,
    engine_recommendation
):
    tavsiyeler = []

    tavsiyeler.append(f"Pozisyon grubu: {position_group}")
    tavsiyeler.append(f"Rol skoru: %{format_number(role_score)}")
    tavsiyeler.append(f"Veri güven skoru: %{format_number(data_confidence)}")
    tavsiyeler.append(f"Toplam risk skoru: %{format_number(total_risk)}")

    if decision_label == "Transfer listesine al":
        tavsiyeler.append("Oyuncu, mevcut verilere göre transfer kısa listesine alınabilir.")
    elif decision_label == "Detaylı izle":
        tavsiyeler.append("Oyuncu güçlü sinyal veriyor fakat son karar için ek izleme önerilir.")
    elif decision_label == "Alternatiflerle karşılaştır":
        tavsiyeler.append("Oyuncu izlenebilir ancak aynı roldeki alternatiflerle karşılaştırılmalı.")
    elif decision_label == "Geniş listede tut":
        tavsiyeler.append("Oyuncu geniş scout havuzunda tutulabilir fakat öncelikli hedef olmamalı.")
    elif decision_label == "Riskli aday":
        tavsiyeler.append("Oyuncuda risk sinyali yüksek. Transfer kararı dikkatli verilmeli.")
    elif decision_label == "Veri yetersiz":
        tavsiyeler.append("Oyuncu hakkında sağlıklı karar için veri tamamlanmalı.")
    else:
        tavsiyeler.append("Oyuncu şu aşamada öncelikli transfer adayı görünmüyor.")

    if injury_info.get("available"):
        tavsiyeler.append("Sakatlık verisi karara dahil edildi.")
    else:
        tavsiyeler.append("Sakatlık verisi eksik olduğu için sağlık riski düşük güvenle yorumlandı.")

    if financial_info.get("available"):
        tavsiyeler.append("Finansal maliyet verisi karara dahil edildi.")
    else:
        tavsiyeler.append("Finansal veri eksik olduğu için maliyet kararı düşük güvenlidir.")

    tavsiyeler.append("Pozisyon motoru yorumu: " + safe_text(engine_recommendation))

    return "\n".join(["- " + item for item in tavsiyeler])


def eksik_veri_notlari_birlestir(data_quality_info, injury_info, financial_info, engine_result):
    notes = []

    for note in data_quality_info.get("missing_notes", []):
        notes.append(note)

    engine_notes = engine_result.get("missing_data_notes", [])

    for note in engine_notes:
        notes.append(note)

    if not injury_info.get("available"):
        notes.append("Sakatlık riski için yeterli veri yok.")

    if not financial_info.get("available"):
        notes.append("Finansal maliyet / piyasa değeri verisi yok.")

    temiz = []
    for note in notes:
        note = safe_text(note, "")

        if note != "" and note not in temiz:
            temiz.append(note)

    if len(temiz) == 0:
        temiz.append("Kritik eksik veri görünmüyor.")

    return temiz


# ============================================================
# ANA KARAR MOTORU
# ============================================================

def scout_karar_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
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

        motor_sonucu = pozisyona_gore_motor_calistir(
            oyuncu["full_name"],
            position_group,
            season,
            competition
        )

        data_quality = veri_guven_skoru_getir(
            oyuncu["full_name"],
            season,
            competition
        )

        injury = sakatlik_skoru_getir(
            oyuncu["full_name"]
        )

        financial = finans_skoru_getir(
            oyuncu["full_name"],
            season,
            competition
        )

        role_score = safe_float(motor_sonucu.get("role_score"))
        data_confidence = safe_float(data_quality.get("data_confidence_score"))
        injury_risk = safe_float(injury.get("injury_risk_score"))
        financial_risk = safe_float(financial.get("financial_risk_score"))
        value_score = safe_float(financial.get("value_score"))
        data_completeness = safe_float(motor_sonucu.get("data_completeness"))

        total_risk = toplam_risk_skoru_hesapla(
            injury_risk,
            financial_risk,
            data_confidence,
            injury.get("available"),
            financial.get("available")
        )

        final_score = final_scout_skoru_hesapla(
            role_score,
            data_confidence,
            value_score,
            total_risk,
            financial.get("available")
        )

        decision_label = karar_etiketi_getir(
            final_score,
            total_risk,
            data_confidence,
            position_group
        )

        priority_level = oncelik_seviyesi_getir(
            decision_label,
            final_score
        )

        missing_notes = eksik_veri_notlari_birlestir(
            data_quality,
            injury,
            financial,
            motor_sonucu.get("engine_result", {})
        )

        recommendation = final_tavsiye_olustur(
            decision_label,
            position_group,
            role_score,
            data_confidence,
            total_risk,
            injury,
            financial,
            motor_sonucu.get("engine_recommendation")
        )

        final_season = safe_text(season, "Bilinmiyor")
        final_competition = safe_text(competition, "Bilinmiyor")

        engine_result = motor_sonucu.get("engine_result", {})

        if engine_result.get("season") is not None:
            final_season = safe_text(engine_result.get("season"))

        if engine_result.get("competition") is not None:
            final_competition = safe_text(engine_result.get("competition"))

        sonuc = {
            "found": True,
            "player_id": oyuncu["id"],
            "full_name": oyuncu["full_name"],
            "season": final_season,
            "competition": final_competition,

            "position_group": position_group,
            "position_confidence": safe_float(position_result.get("confidence")),
            "position_method": safe_text(position_result.get("method")),

            "selected_engine": safe_text(motor_sonucu.get("selected_engine")),
            "engine_level_text": safe_text(motor_sonucu.get("level_text")),
            "engine_recommendation": safe_text(motor_sonucu.get("engine_recommendation")),

            "role_score": role_score,
            "data_confidence_score": data_confidence,
            "data_confidence_level": safe_text(data_quality.get("level")),
            "injury_risk_score": injury_risk,
            "injury_risk_level": safe_text(injury.get("risk_level")),
            "financial_risk_score": financial_risk,
            "value_score": value_score,
            "cost_level": safe_text(financial.get("cost_level")),
            "total_risk_score": total_risk,
            "final_scout_score": final_score,
            "data_completeness": data_completeness,

            "decision_label": decision_label,
            "priority_level": priority_level,
            "recommendation": recommendation,

            "injury_available": injury.get("available"),
            "financial_available": financial.get("available"),

            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            scout_karar_kaydet(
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
            "message": "Genel scout karar analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def scout_karar_raporu_olustur(player_name, season=None, competition=None):
    sonuc = scout_karar_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI GENEL SCOUT KARAR RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    rapor = f"""
========================================
      KOÇ AI GENEL SCOUT KARAR RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

========================================
1. FINAL SCOUT KARARI
========================================

Final Scout Skoru: %{format_number(sonuc['final_scout_score'])}
Karar: {sonuc['decision_label']}
Öncelik Seviyesi: {sonuc['priority_level']}

KOÇ AI Final Tavsiye:
{sonuc['recommendation']}

========================================
2. POZİSYON VE MOTOR SEÇİMİ
========================================

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

Seçilen Motor:
{sonuc['selected_engine']}

Motor Seviye Yorumu:
{sonuc['engine_level_text']}

Motor Kararı:
{sonuc['engine_recommendation']}

========================================
3. ANA SKORLAR
========================================

Pozisyon/Rol Skoru: %{format_number(sonuc['role_score'])}
Veri Güven Skoru: %{format_number(sonuc['data_confidence_score'])}
Veri Güven Seviyesi: {sonuc['data_confidence_level']}

Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

Toplam Risk Skoru: %{format_number(sonuc['total_risk_score'])}

========================================
4. RİSK VE MALİYET KATMANI
========================================

Sakatlık Verisi Var mı: {evet_hayir(sonuc['injury_available'])}
Sakatlık Risk Skoru: %{format_number(sonuc['injury_risk_score'])}
Sakatlık Seviyesi: {sonuc['injury_risk_level']}

Finansal Veri Var mı: {evet_hayir(sonuc['financial_available'])}
Finansal Risk Skoru: %{format_number(sonuc['financial_risk_score'])}
Finansal Değer Skoru: %{format_number(sonuc['value_score'])}
Maliyet Seviyesi: {sonuc['cost_level']}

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

Bu motor tek başına gol/asist bakmaz.
Oyuncunun pozisyonunu bulur, doğru analiz motorunu seçer ve şu katmanları birleştirir:

- Pozisyona özel performans
- Veri güveni
- Sakatlık riski
- Finansal/maliyet riski
- Veri tamamlanma oranı

Bu analiz scout_decision_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU SCOUT KARAR LİSTESİ
# ============================================================

def toplu_scout_karar_listesi_olustur(limit=1000, season=None, competition=None):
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

            sonuc = scout_karar_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                sonuclar.append(
                    {
                        "full_name": sonuc["full_name"],
                        "position_group": sonuc["position_group"],
                        "selected_engine": sonuc["selected_engine"],
                        "final_scout_score": sonuc["final_scout_score"],
                        "role_score": sonuc["role_score"],
                        "data_confidence_score": sonuc["data_confidence_score"],
                        "total_risk_score": sonuc["total_risk_score"],
                        "decision_label": sonuc["decision_label"],
                        "priority_level": sonuc["priority_level"]
                    }
                )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["final_scout_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU SCOUT KARAR LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Başarılı Analiz: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN YÜKSEK FINAL SCOUT SKORLARI
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"{item['priority_level']} | "
                f"Final: %{format_number(item['final_scout_score'])} | "
                f"Rol: %{format_number(item['role_score'])} | "
                f"Veri: %{format_number(item['data_confidence_score'])} | "
                f"Risk: %{format_number(item['total_risk_score'])} | "
                f"Karar: {item['decision_label']}\n"
            )

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Bu liste sistemin genel transfer/scout sıralamasıdır.
Final skor yüksek ama risk yüksekse karar otomatik olarak düşebilir.

Daha sağlıklı sonuç için önce:
57 - V2 veri import
58 - Pozisyon sınıflandırma
60 - Veri güven skoru

çalıştırılabilir.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU SCOUT KARAR LİSTESİ
========================================

Toplu scout karar analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def scout_karar_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return scout_karar_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_scout_karar_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu genel scout karar raporu
2 - Toplu scout karar listesi
"""