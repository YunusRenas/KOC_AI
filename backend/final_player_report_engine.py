import json
from datetime import datetime

from db import get_connection

from scout_decision_engine import scout_karar_analizi_getir
from goalkeeper_analysis_engine import kaleci_analizi_getir
from defender_analysis_engine import defans_analizi_getir
from midfielder_analysis_engine import orta_saha_analizi_getir
from attacker_analysis_engine import hucum_analizi_getir


# ============================================================
# KOÇ AI - FINAL FUTBOLCU RAPOR MOTORU
# ============================================================
# Amaç:
# - Oyuncu için tek final profil raporu üretmek
# - Frontend / dashboard / AI chat için JSON uyumlu veri hazırlamak
# - Sonucu veritabanına kaydetmek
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


def final_rapor_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS final_player_reports (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            player_name VARCHAR(255),
            season VARCHAR(20),
            competition VARCHAR(100),
            position_group VARCHAR(50),
            selected_engine VARCHAR(100),
            final_scout_score NUMERIC(6, 2),
            role_score NUMERIC(6, 2),
            data_confidence_score NUMERIC(6, 2),
            total_risk_score NUMERIC(6, 2),
            injury_risk_score NUMERIC(6, 2),
            financial_risk_score NUMERIC(6, 2),
            value_score NUMERIC(6, 2),
            decision_label VARCHAR(100),
            priority_level VARCHAR(100),
            report_text TEXT,
            frontend_summary_json JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_final_player_reports_player_id
        ON final_player_reports(player_id);
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_final_player_reports_decision
        ON final_player_reports(decision_label);
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_final_player_reports_position
        ON final_player_reports(position_group);
        """
    )


def final_rapor_kaydet(cursor, sonuc, report_text):
    final_rapor_tablosu_olustur(cursor)

    frontend_json_text = json.dumps(
        sonuc["frontend_summary"],
        ensure_ascii=False
    )

    cursor.execute(
        """
        INSERT INTO final_player_reports (
            player_id,
            player_name,
            season,
            competition,
            position_group,
            selected_engine,
            final_scout_score,
            role_score,
            data_confidence_score,
            total_risk_score,
            injury_risk_score,
            financial_risk_score,
            value_score,
            decision_label,
            priority_level,
            report_text,
            frontend_summary_json,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP);
        """,
        (
            sonuc["player_id"],
            sonuc["full_name"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["position_group"],
            sonuc["selected_engine"],
            sonuc["final_scout_score"],
            sonuc["role_score"],
            sonuc["data_confidence_score"],
            sonuc["total_risk_score"],
            sonuc["injury_risk_score"],
            sonuc["financial_risk_score"],
            sonuc["value_score"],
            sonuc["decision_label"],
            sonuc["priority_level"],
            report_text,
            frontend_json_text
        )
    )


# ============================================================
# DETAY MOTOR ÖZETİ
# ============================================================

def pozisyon_detay_analizi_getir(player_name, position_group, season=None, competition=None):
    if position_group == "goalkeeper":
        sonuc = kaleci_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        return {
            "engine_type": "goalkeeper",
            "main_score": safe_float(sonuc.get("goalkeeper_score")),
            "level_text": safe_text(sonuc.get("level_text")),
            "recommendation": safe_text(sonuc.get("recommendation")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "scores": {
                "shot_stopping": safe_float(sonuc.get("shot_stopping_score")),
                "goal_prevention": safe_float(sonuc.get("goal_prevention_score")),
                "distribution": safe_float(sonuc.get("distribution_score")),
                "box_control": safe_float(sonuc.get("box_control_score")),
                "sweeper": safe_float(sonuc.get("sweeper_score")),
                "reliability": safe_float(sonuc.get("reliability_score"))
            },
            "missing_notes": sonuc.get("missing_data_notes", [])
        }

    if position_group in ["center_back", "full_back"]:
        sonuc = defans_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        return {
            "engine_type": "defender",
            "main_score": safe_float(sonuc.get("defender_score")),
            "level_text": safe_text(sonuc.get("level_text")),
            "recommendation": safe_text(sonuc.get("recommendation")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "scores": {
                "defensive_action": safe_float(sonuc.get("defensive_action_score")),
                "duel": safe_float(sonuc.get("duel_score")),
                "positioning": safe_float(sonuc.get("positioning_score")),
                "build_up": safe_float(sonuc.get("build_up_score")),
                "attacking_support": safe_float(sonuc.get("attacking_support_score")),
                "reliability": safe_float(sonuc.get("reliability_score"))
            },
            "missing_notes": sonuc.get("missing_data_notes", [])
        }

    if position_group in ["defensive_midfielder", "central_midfielder", "attacking_midfielder"]:
        sonuc = orta_saha_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        return {
            "engine_type": "midfielder",
            "main_score": safe_float(sonuc.get("midfielder_score")),
            "level_text": safe_text(sonuc.get("level_text")),
            "recommendation": safe_text(sonuc.get("recommendation")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "scores": {
                "ball_winning": safe_float(sonuc.get("ball_winning_score")),
                "passing_control": safe_float(sonuc.get("passing_control_score")),
                "creativity": safe_float(sonuc.get("creativity_score")),
                "progression": safe_float(sonuc.get("progression_score")),
                "attacking_output": safe_float(sonuc.get("attacking_output_score")),
                "defensive_balance": safe_float(sonuc.get("defensive_balance_score")),
                "reliability": safe_float(sonuc.get("reliability_score"))
            },
            "missing_notes": sonuc.get("missing_data_notes", [])
        }

    if position_group in ["winger", "striker"]:
        sonuc = hucum_analizi_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        return {
            "engine_type": "attacker",
            "main_score": safe_float(sonuc.get("attacker_score")),
            "level_text": safe_text(sonuc.get("level_text")),
            "recommendation": safe_text(sonuc.get("recommendation")),
            "data_completeness": safe_float(sonuc.get("data_completeness")),
            "scores": {
                "finishing": safe_float(sonuc.get("finishing_score")),
                "shot_quality": safe_float(sonuc.get("shot_quality_score")),
                "chance_creation": safe_float(sonuc.get("chance_creation_score")),
                "dribbling": safe_float(sonuc.get("dribbling_score")),
                "link_play": safe_float(sonuc.get("link_play_score")),
                "physical_threat": safe_float(sonuc.get("physical_threat_score")),
                "reliability": safe_float(sonuc.get("reliability_score"))
            },
            "missing_notes": sonuc.get("missing_data_notes", [])
        }

    return {
        "engine_type": "unknown",
        "main_score": 0,
        "level_text": "Pozisyon bilinmediği için detay motoru seçilemedi.",
        "recommendation": "Önce pozisyon verisi tamamlanmalı.",
        "data_completeness": 0,
        "scores": {},
        "missing_notes": ["Pozisyon grubu bilinmiyor."]
    }


# ============================================================
# UI / FRONTEND İÇİN VERİ HAZIRLAMA
# ============================================================

def skor_rengi_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "green"

    if score >= 65:
        return "blue"

    if score >= 50:
        return "yellow"

    if score >= 35:
        return "orange"

    return "red"


def risk_rengi_getir(score):
    score = safe_float(score)

    if score >= 75:
        return "red"

    if score >= 55:
        return "orange"

    if score >= 35:
        return "yellow"

    return "green"


def frontend_summary_olustur(scout, detail):
    final_score = safe_float(scout.get("final_scout_score"))
    role_score = safe_float(scout.get("role_score"))
    data_confidence = safe_float(scout.get("data_confidence_score"))
    total_risk = safe_float(scout.get("total_risk_score"))
    injury_risk = safe_float(scout.get("injury_risk_score"))
    financial_risk = safe_float(scout.get("financial_risk_score"))
    value_score = safe_float(scout.get("value_score"))

    return {
        "player": {
            "id": scout.get("player_id"),
            "name": scout.get("full_name"),
            "season": scout.get("season"),
            "competition": scout.get("competition"),
            "position_group": scout.get("position_group"),
            "position_confidence": safe_float(scout.get("position_confidence")),
            "position_method": scout.get("position_method")
        },
        "decision": {
            "label": scout.get("decision_label"),
            "priority": scout.get("priority_level"),
            "recommendation": scout.get("recommendation")
        },
        "scores": {
            "final_scout_score": final_score,
            "role_score": role_score,
            "data_confidence_score": data_confidence,
            "total_risk_score": total_risk,
            "injury_risk_score": injury_risk,
            "financial_risk_score": financial_risk,
            "value_score": value_score
        },
        "score_cards": [
            {
                "title": "Final Scout Skoru",
                "value": final_score,
                "color": skor_rengi_getir(final_score)
            },
            {
                "title": "Rol Skoru",
                "value": role_score,
                "color": skor_rengi_getir(role_score)
            },
            {
                "title": "Veri Güveni",
                "value": data_confidence,
                "color": skor_rengi_getir(data_confidence)
            },
            {
                "title": "Toplam Risk",
                "value": total_risk,
                "color": risk_rengi_getir(total_risk)
            }
        ],
        "risk_cards": [
            {
                "title": "Sakatlık Riski",
                "value": injury_risk,
                "color": risk_rengi_getir(injury_risk),
                "available": scout.get("injury_available")
            },
            {
                "title": "Finansal Risk",
                "value": financial_risk,
                "color": risk_rengi_getir(financial_risk),
                "available": scout.get("financial_available")
            }
        ],
        "selected_engine": scout.get("selected_engine"),
        "detail_engine": {
            "type": detail.get("engine_type"),
            "main_score": detail.get("main_score"),
            "level_text": detail.get("level_text"),
            "recommendation": detail.get("recommendation"),
            "data_completeness": detail.get("data_completeness"),
            "scores": detail.get("scores")
        },
        "missing_data_notes": scout.get("missing_data_notes", []),
        "created_at": datetime.now().isoformat()
    }


# ============================================================
# FINAL PROFİL VERİSİ
# ============================================================

def final_futbolcu_profili_getir(player_name, season=None, competition=None, save_to_db=True):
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

        scout = scout_karar_analizi_getir(
            oyuncu["full_name"],
            season,
            competition,
            save_to_db=True
        )

        if not scout.get("found", False):
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": safe_text(scout.get("message")),
                "player_name": player_name
            }

        detail = pozisyon_detay_analizi_getir(
            oyuncu["full_name"],
            scout.get("position_group"),
            season,
            competition
        )

        frontend_summary = frontend_summary_olustur(
            scout,
            detail
        )

        sonuc = {
            "found": True,
            "player_id": oyuncu["id"],
            "full_name": oyuncu["full_name"],
            "season": safe_text(scout.get("season")),
            "competition": safe_text(scout.get("competition")),

            "position_group": safe_text(scout.get("position_group")),
            "position_confidence": safe_float(scout.get("position_confidence")),
            "position_method": safe_text(scout.get("position_method")),

            "selected_engine": safe_text(scout.get("selected_engine")),

            "final_scout_score": safe_float(scout.get("final_scout_score")),
            "role_score": safe_float(scout.get("role_score")),
            "data_confidence_score": safe_float(scout.get("data_confidence_score")),
            "data_confidence_level": safe_text(scout.get("data_confidence_level")),
            "total_risk_score": safe_float(scout.get("total_risk_score")),
            "injury_risk_score": safe_float(scout.get("injury_risk_score")),
            "injury_risk_level": safe_text(scout.get("injury_risk_level")),
            "financial_risk_score": safe_float(scout.get("financial_risk_score")),
            "value_score": safe_float(scout.get("value_score")),
            "cost_level": safe_text(scout.get("cost_level")),

            "decision_label": safe_text(scout.get("decision_label")),
            "priority_level": safe_text(scout.get("priority_level")),
            "recommendation": safe_text(scout.get("recommendation")),

            "injury_available": scout.get("injury_available"),
            "financial_available": scout.get("financial_available"),

            "detail": detail,
            "missing_data_notes": scout.get("missing_data_notes", []),
            "frontend_summary": frontend_summary
        }

        report_text = final_futbolcu_rapor_metni_olustur(sonuc)

        if save_to_db:
            final_rapor_kaydet(
                cursor,
                sonuc,
                report_text
            )

            conn.commit()

        cursor.close()
        conn.close()

        sonuc["report_text"] = report_text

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
            "message": "Final futbolcu profili oluşturulurken hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR METNİ
# ============================================================

def skor_satiri(title, value):
    return f"{title}: %{format_number(value)}"


def detay_skorlari_metni_olustur(detail):
    scores = detail.get("scores", {})

    if len(scores) == 0:
        return "Detay skor bulunamadı.\n"

    text = ""

    for key, value in scores.items():
        text += f"- {key}: %{format_number(value)}\n"

    return text


def frontend_ozet_metni_olustur(frontend_summary):
    text = ""

    for card in frontend_summary.get("score_cards", []):
        text += (
            f"- {card['title']}: "
            f"%{format_number(card['value'])} "
            f"({card['color']})\n"
        )

    return text


def final_futbolcu_rapor_metni_olustur(sonuc):
    detail = sonuc["detail"]

    rapor = f"""
========================================
      KOÇ AI FINAL FUTBOLCU RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Veri: {sonuc['season']} - {sonuc['competition']}

Pozisyon Grubu: {sonuc['position_group']}
Pozisyon Güven Skoru: %{format_number(sonuc['position_confidence'])}
Pozisyon Belirleme Yöntemi: {sonuc['position_method']}

Seçilen Analiz Motoru:
{sonuc['selected_engine']}

========================================
1. FINAL KARAR
========================================

Final Scout Skoru: %{format_number(sonuc['final_scout_score'])}
Karar: {sonuc['decision_label']}
Öncelik Seviyesi: {sonuc['priority_level']}

KOÇ AI Final Tavsiye:
{sonuc['recommendation']}

========================================
2. MODERN UYGULAMA KART ÖZETİ
========================================

{frontend_ozet_metni_olustur(sonuc['frontend_summary'])}

========================================
3. ANA SKORLAR
========================================

{skor_satiri('Pozisyon / Rol Skoru', sonuc['role_score'])}
{skor_satiri('Veri Güven Skoru', sonuc['data_confidence_score'])}
Veri Güven Seviyesi: {sonuc['data_confidence_level']}

{skor_satiri('Toplam Risk Skoru', sonuc['total_risk_score'])}
{skor_satiri('Sakatlık Risk Skoru', sonuc['injury_risk_score'])}
Sakatlık Seviyesi: {sonuc['injury_risk_level']}

{skor_satiri('Finansal Risk Skoru', sonuc['financial_risk_score'])}
{skor_satiri('Finansal Değer Skoru', sonuc['value_score'])}
Maliyet Seviyesi: {sonuc['cost_level']}

Sakatlık Verisi Var mı: {evet_hayir(sonuc['injury_available'])}
Finansal Veri Var mı: {evet_hayir(sonuc['financial_available'])}

========================================
4. POZİSYONA ÖZEL DETAY MOTORU
========================================

Detay Motor Tipi: {detail.get('engine_type')}
Detay Ana Skor: %{format_number(detail.get('main_score'))}
Detay Seviye: {detail.get('level_text')}
Detay Veri Tamamlanma: %{format_number(detail.get('data_completeness'))}

Detay Motor Tavsiyesi:
{detail.get('recommendation')}

Alt Skorlar:
{detay_skorlari_metni_olustur(detail)}

========================================
5. FRONTEND / DASHBOARD JSON MANTIĞI
========================================

Bu rapor aynı zamanda modern uygulamada şu kartlara dönüştürülebilir:

- Oyuncu profil kartı
- Final scout skoru kartı
- Pozisyon rol skoru kartı
- Veri güven kartı
- Risk kartları
- Pozisyon alt skor grafikleri
- Eksik veri uyarıları
- AI Koç tavsiye kutusu

========================================
6. EKSİK VERİ NOTLARI
========================================
"""

    for note in sonuc["missing_data_notes"]:
        rapor += f"- {note}\n"

    rapor += """

========================================
7. KOÇ AI SONUÇ
========================================

Bu final rapor; kaleci, defans, orta saha ve hücum motorlarını
tek merkezde birleştiren modern futbolcu profil çıktısıdır.

Bu yapı ileride API tarafında direkt JSON olarak frontend'e verilebilir.

Örnek API fikri:
GET /api/player/final-report?name=Mohamed%20Salah&season=2024/2025&competition=EPL

Bu analiz final_player_reports tablosuna kaydedildi.
"""

    return rapor


def final_futbolcu_raporu_olustur(player_name, season=None, competition=None):
    sonuc = final_futbolcu_profili_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI FINAL FUTBOLCU RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    return sonuc["report_text"]


# ============================================================
# TOPLU FINAL LİSTE
# ============================================================

def toplu_final_futbolcu_rapor_listesi_olustur(limit=1000, season=None, competition=None):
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

            sonuc = final_futbolcu_profili_getir(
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
      KOÇ AI TOPLU FINAL FUTBOLCU RAPOR LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Başarılı Final Rapor: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN YÜKSEK FINAL PROFİLLER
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

Bu liste modern uygulamadaki ana dashboard için temel olabilir.

Dashboard kartları:
- En iyi transfer adayları
- En yüksek final scout skoru
- Riskli adaylar
- Veri eksiği olan adaylar
- Pozisyona göre aday dağılımı

Bu işlem final_player_reports tablosuna kayıt ekler.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU FINAL FUTBOLCU RAPOR LİSTESİ
========================================

Toplu final rapor sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def final_futbolcu_rapor_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return final_futbolcu_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_final_futbolcu_rapor_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu final futbolcu raporu
2 - Toplu final futbolcu rapor listesi
"""