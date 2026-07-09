import json
import uuid
from datetime import date, datetime
from decimal import Decimal

from db import get_connection

from final_player_report_engine import final_futbolcu_profili_getir
from scout_decision_engine import scout_karar_analizi_getir
from dashboard_data_service import (
    en_iyi_transfer_adaylari_getir,
    riskli_adaylar_getir,
    veri_eksigi_olan_oyuncular_getir
)


# ============================================================
# KOÇ AI - AI KOÇ SOHBET MOTORU
# ============================================================
# Amaç:
# - Kullanıcı doğal dille soru sorar
# - Sistem niyeti anlar
# - Gerekli analiz motorunu çalıştırır
# - Modern uygulama için JSON cevap üretir
# - Sohbet loglarını veritabanına kaydeder
# ============================================================


def json_safe(value):
    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): json_safe(val)
            for key, val in value.items()
        }

    if isinstance(value, list):
        return [
            json_safe(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return [
            json_safe(item)
            for item in value
        ]

    return value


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

        return int(float(value))
    except:
        return default


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
    except:
        return 0


def metin_kucult(value):
    return safe_text(value, "").lower()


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


def ai_koc_log_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS ai_coach_chat_logs (
            id SERIAL PRIMARY KEY,
            session_id VARCHAR(100),
            user_message TEXT,
            detected_intent VARCHAR(100),
            player_name VARCHAR(255),
            season VARCHAR(20),
            competition VARCHAR(100),
            answer_text TEXT,
            response_json JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_ai_coach_chat_logs_session
        ON ai_coach_chat_logs(session_id);
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_ai_coach_chat_logs_created_at
        ON ai_coach_chat_logs(created_at);
        """
    )


def ai_koc_log_kaydet(session_id, user_message, intent, player_name, season, competition, answer_text, response):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        ai_koc_log_tablosu_olustur(cursor)

        response_json_text = json.dumps(
            json_safe(response),
            ensure_ascii=False
        )

        cursor.execute(
            """
            INSERT INTO ai_coach_chat_logs (
                session_id,
                user_message,
                detected_intent,
                player_name,
                season,
                competition,
                answer_text,
                response_json,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP);
            """,
            (
                session_id,
                user_message,
                intent,
                player_name,
                season,
                competition,
                answer_text,
                response_json_text
            )
        )

        conn.commit()
        cursor.close()
        conn.close()

        return True

    except:
        try:
            conn.rollback()
        except:
            pass

        try:
            conn.close()
        except:
            pass

        return False


# ============================================================
# OYUNCU BULMA
# ============================================================

def oyuncu_bul(cursor, player_name):
    if player_name is None or str(player_name).strip() == "":
        return None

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
        ORDER BY LENGTH(full_name) ASC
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


def mesajdan_oyuncu_bul(user_message, explicit_player_name=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if explicit_player_name is not None and str(explicit_player_name).strip() != "":
            oyuncu = oyuncu_bul(
                cursor,
                explicit_player_name
            )

            cursor.close()
            conn.close()

            return oyuncu

        message_lower = metin_kucult(user_message)

        if not tablo_var_mi(cursor, "players"):
            cursor.close()
            conn.close()
            return None

        cursor.execute(
            """
            SELECT id, full_name
            FROM players
            ORDER BY LENGTH(full_name) DESC;
            """
        )

        rows = cursor.fetchall()

        # Önce tam isim arıyoruz.
        for row in rows:
            full_name = safe_text(row[1])
            full_lower = full_name.lower()

            if full_lower in message_lower:
                cursor.close()
                conn.close()

                return {
                    "id": row[0],
                    "full_name": full_name
                }

        # Sonra soyad / önemli parça arıyoruz.
        for row in rows:
            full_name = safe_text(row[1])
            parts = full_name.split()

            for part in parts:
                part_clean = part.strip().lower()

                if len(part_clean) >= 4 and part_clean in message_lower:
                    cursor.close()
                    conn.close()

                    return {
                        "id": row[0],
                        "full_name": full_name
                    }

        cursor.close()
        conn.close()

        return None

    except:
        try:
            conn.close()
        except:
            pass

        return None


def oyuncu_arama_sonuclari_getir(query, limit=8):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "players"):
            cursor.close()
            conn.close()
            return []

        cursor.execute(
            """
            SELECT id, full_name
            FROM players
            WHERE LOWER(full_name) LIKE LOWER(%s)
            ORDER BY full_name ASC
            LIMIT %s;
            """,
            ("%" + query + "%", limit)
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        players = []

        for row in rows:
            players.append(
                {
                    "id": row[0],
                    "name": row[1]
                }
            )

        return players

    except:
        try:
            conn.close()
        except:
            pass

        return []


# ============================================================
# NİYET TESPİTİ
# ============================================================

def pozisyon_kelimesi_bul(user_message):
    msg = metin_kucult(user_message)

    mapping = [
        {
            "keywords": ["kaleci", "goalkeeper"],
            "position_group": "goalkeeper"
        },
        {
            "keywords": ["stoper", "center back", "centre back", "cb"],
            "position_group": "center_back"
        },
        {
            "keywords": ["bek", "sağ bek", "sol bek", "full back", "fullback", "fb"],
            "position_group": "full_back"
        },
        {
            "keywords": ["ön libero", "on libero", "6 numara", "defansif orta saha", "dm"],
            "position_group": "defensive_midfielder"
        },
        {
            "keywords": ["8 numara", "merkez orta saha", "central midfielder", "cm"],
            "position_group": "central_midfielder"
        },
        {
            "keywords": ["10 numara", "ofansif orta saha", "attacking midfielder", "am"],
            "position_group": "attacking_midfielder"
        },
        {
            "keywords": ["kanat", "winger", "sağ kanat", "sol kanat"],
            "position_group": "winger"
        },
        {
            "keywords": ["forvet", "santrafor", "striker", "golcü"],
            "position_group": "striker"
        }
    ]

    for item in mapping:
        for keyword in item["keywords"]:
            if keyword in msg:
                return item["position_group"]

    return None


def niyet_tespit_et(user_message):
    msg = metin_kucult(user_message)

    if msg.strip() in ["yardım", "help", "ne yapabilirsin", "neler yapabilirsin"]:
        return "help"

    if "ara" in msg or "bul" in msg:
        if "oyuncu" in msg:
            return "player_search"

    if "risk" in msg or "sakatlık" in msg or "sakatlik" in msg or "maliyet" in msg or "finans" in msg:
        return "risk_analysis"

    if "neden" in msg or "niye" in msg or "düşük" in msg or "dusuk" in msg or "yüksek" in msg or "yuksek" in msg:
        return "explain_score"

    if "en iyi" in msg or "aday" in msg or "öner" in msg or "oner" in msg or "listele" in msg:
        position_group = pozisyon_kelimesi_bul(user_message)

        if position_group is not None:
            return "position_candidates"

        return "top_candidates"

    if "alınır mı" in msg or "alinir mi" in msg or "alınmalı mı" in msg or "alinmali mi" in msg:
        return "player_decision"

    if "transfer" in msg or "scout" in msg or "karar" in msg:
        return "player_decision"

    if "final rapor" in msg or "rapor" in msg or "analiz" in msg:
        return "player_final_report"

    position_group = pozisyon_kelimesi_bul(user_message)

    if position_group is not None:
        return "position_candidates"

    return "general_question"


# ============================================================
# CEVAP OLUŞTURUCULAR
# ============================================================

def oyuncu_yok_cevabi(user_message, season, competition):
    return {
        "ok": True,
        "intent": "missing_player",
        "answer": (
            "Hangi oyuncuyu analiz edeceğimi net bulamadım. "
            "Oyuncu adını daha açık yazarsan final scout raporunu çıkarabilirim. "
            "Örnek: 'Mohamed Salah alınır mı?'"
        ),
        "data": {
            "season": season,
            "competition": competition,
            "possible_players": oyuncu_arama_sonuclari_getir(user_message, limit=5)
        },
        "suggested_actions": [
            "Oyuncu adını tam yaz",
            "Örnek: Salah alınır mı?",
            "Örnek: Haaland risk analizi"
        ]
    }


def oyuncu_karar_cevabi(player_name, season, competition, save_analysis=False):
    sonuc = final_futbolcu_profili_getir(
        player_name,
        season,
        competition,
        save_to_db=save_analysis
    )

    if not sonuc.get("found", False):
        return {
            "ok": False,
            "intent": "player_decision",
            "answer": safe_text(sonuc.get("message"), "Oyuncu için final rapor üretilemedi."),
            "data": sonuc,
            "suggested_actions": [
                "Oyuncu adını kontrol et",
                "Önce /players/search endpointi ile oyuncuyu ara"
            ]
        }

    answer = f"""
{sonuc['full_name']} için KOÇ AI kararı: {sonuc['decision_label']}.

Final Scout Skoru: %{format_number(sonuc['final_scout_score'])}
Pozisyon: {sonuc['position_group']}
Öncelik: {sonuc['priority_level']}
Rol Skoru: %{format_number(sonuc['role_score'])}
Veri Güveni: %{format_number(sonuc['data_confidence_score'])}
Toplam Risk: %{format_number(sonuc['total_risk_score'])}

Kısa yorum:
{sonuc['recommendation']}
""".strip()

    return {
        "ok": True,
        "intent": "player_decision",
        "answer": answer,
        "data": json_safe(
            {
                "player": sonuc["full_name"],
                "position_group": sonuc["position_group"],
                "decision_label": sonuc["decision_label"],
                "priority_level": sonuc["priority_level"],
                "final_scout_score": sonuc["final_scout_score"],
                "role_score": sonuc["role_score"],
                "data_confidence_score": sonuc["data_confidence_score"],
                "total_risk_score": sonuc["total_risk_score"],
                "frontend_summary": sonuc.get("frontend_summary", {})
            }
        ),
        "suggested_actions": [
            "Bu oyuncunun risklerini açıkla",
            "Final skoru neden böyle?",
            "Bu oyuncuya alternatif bul"
        ]
    }


def risk_cevabi(player_name, season, competition, save_analysis=False):
    sonuc = final_futbolcu_profili_getir(
        player_name,
        season,
        competition,
        save_to_db=save_analysis
    )

    if not sonuc.get("found", False):
        return {
            "ok": False,
            "intent": "risk_analysis",
            "answer": safe_text(sonuc.get("message"), "Risk analizi üretilemedi."),
            "data": sonuc,
            "suggested_actions": []
        }

    answer = f"""
{sonuc['full_name']} için risk özeti:

Toplam Risk Skoru: %{format_number(sonuc['total_risk_score'])}
Sakatlık Risk Skoru: %{format_number(sonuc['injury_risk_score'])}
Sakatlık Seviyesi: {sonuc['injury_risk_level']}
Finansal Risk Skoru: %{format_number(sonuc['financial_risk_score'])}
Finansal Değer Skoru: %{format_number(sonuc['value_score'])}
Maliyet Seviyesi: {sonuc['cost_level']}

Yorum:
Bu oyuncuda karar verirken en çok toplam risk, veri güveni ve maliyet katmanına bakılmalı.
""".strip()

    if safe_float(sonuc["total_risk_score"]) >= 65:
        answer += "\n\nKOÇ AI uyarısı: Risk seviyesi yüksek. Transfer kararı acele verilmemeli."

    return {
        "ok": True,
        "intent": "risk_analysis",
        "answer": answer,
        "data": json_safe(
            {
                "player": sonuc["full_name"],
                "total_risk_score": sonuc["total_risk_score"],
                "injury_risk_score": sonuc["injury_risk_score"],
                "financial_risk_score": sonuc["financial_risk_score"],
                "value_score": sonuc["value_score"],
                "missing_data_notes": sonuc.get("missing_data_notes", [])
            }
        ),
        "suggested_actions": [
            "Eksik verileri göster",
            "Bu oyuncu alınır mı?",
            "Alternatif aday göster"
        ]
    }


def skor_aciklama_cevabi(player_name, season, competition, save_analysis=False):
    sonuc = final_futbolcu_profili_getir(
        player_name,
        season,
        competition,
        save_to_db=save_analysis
    )

    if not sonuc.get("found", False):
        return {
            "ok": False,
            "intent": "explain_score",
            "answer": safe_text(sonuc.get("message"), "Skor açıklaması üretilemedi."),
            "data": sonuc,
            "suggested_actions": []
        }

    detail = sonuc.get("detail", {})
    detail_scores = detail.get("scores", {})

    strongest = None
    weakest = None

    for key, value in detail_scores.items():
        value = safe_float(value)

        if strongest is None or value > strongest["value"]:
            strongest = {
                "name": key,
                "value": value
            }

        if weakest is None or value < weakest["value"]:
            weakest = {
                "name": key,
                "value": value
            }

    answer = f"""
{sonuc['full_name']} final skor açıklaması:

Final Scout Skoru: %{format_number(sonuc['final_scout_score'])}

Bu skor şu ana katmanlardan oluşuyor:
- Rol skoru: %{format_number(sonuc['role_score'])}
- Veri güven skoru: %{format_number(sonuc['data_confidence_score'])}
- Toplam risk skoru: %{format_number(sonuc['total_risk_score'])}
- Finansal değer skoru: %{format_number(sonuc['value_score'])}

Pozisyon motoru: {detail.get('engine_type')}
Pozisyon seviye yorumu: {detail.get('level_text')}
""".strip()

    if strongest is not None:
        answer += f"\n\nEn güçlü alt alan: {strongest['name']} (%{format_number(strongest['value'])})"

    if weakest is not None:
        answer += f"\nEn zayıf alt alan: {weakest['name']} (%{format_number(weakest['value'])})"

    missing_notes = sonuc.get("missing_data_notes", [])

    if len(missing_notes) > 0:
        answer += "\n\nEksik/veri uyarıları:"
        for note in missing_notes[:5]:
            answer += "\n- " + safe_text(note)

    return {
        "ok": True,
        "intent": "explain_score",
        "answer": answer,
        "data": json_safe(
            {
                "player": sonuc["full_name"],
                "scores": {
                    "final_scout_score": sonuc["final_scout_score"],
                    "role_score": sonuc["role_score"],
                    "data_confidence_score": sonuc["data_confidence_score"],
                    "total_risk_score": sonuc["total_risk_score"],
                    "value_score": sonuc["value_score"]
                },
                "detail_scores": detail_scores,
                "strongest": strongest,
                "weakest": weakest,
                "missing_data_notes": missing_notes
            }
        ),
        "suggested_actions": [
            "Bu oyuncunun risklerini açıkla",
            "Alternatiflerle karşılaştır",
            "Final raporu getir"
        ]
    }


def top_adaylar_cevabi(season, competition):
    sonuc = en_iyi_transfer_adaylari_getir(
        limit=10,
        season=season,
        competition=competition
    )

    candidates = sonuc.get("candidates", [])

    if len(candidates) == 0:
        return {
            "ok": True,
            "intent": "top_candidates",
            "answer": (
                "Henüz dashboard için kayıtlı final rapor görünmüyor. "
                "Önce birkaç oyuncuyu final rapor endpointinde save=true ile kaydetmelisin."
            ),
            "data": sonuc,
            "suggested_actions": [
                "Mohamed Salah final raporunu save=true ile oluştur",
                "Haaland final raporunu save=true ile oluştur",
                "Sonra tekrar en iyi adayları sor"
            ]
        }

    answer = "En iyi transfer adayları:\n"

    for index, item in enumerate(candidates[:10], start=1):
        answer += (
            f"\n{index}. {item['player_name']} | "
            f"{item['position_group']} | "
            f"Final: %{format_number(item['final_scout_score'])} | "
            f"Risk: %{format_number(item['total_risk_score'])} | "
            f"Karar: {item['decision_label']}"
        )

    return {
        "ok": True,
        "intent": "top_candidates",
        "answer": answer,
        "data": json_safe(sonuc),
        "suggested_actions": [
            "Riskli adayları göster",
            "Veri eksiği olanları göster",
            "Pozisyona göre aday öner"
        ]
    }


def pozisyon_adaylari_cevabi(position_group, season, competition, limit=10):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "final_player_reports"):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "intent": "position_candidates",
                "answer": "final_player_reports tablosu henüz oluşmamış. Önce final raporları save=true ile kaydetmelisin.",
                "data": {
                    "position_group": position_group,
                    "candidates": []
                },
                "suggested_actions": [
                    "Önce birkaç final rapor oluştur",
                    "Sonra tekrar pozisyona göre aday iste"
                ]
            }

        cursor.execute(
            """
            SELECT
                player_name,
                season,
                competition,
                position_group,
                final_scout_score,
                role_score,
                data_confidence_score,
                total_risk_score,
                decision_label,
                priority_level,
                created_at
            FROM final_player_reports
            WHERE position_group = %s
            AND season = %s
            AND competition = %s
            ORDER BY final_scout_score DESC, total_risk_score ASC
            LIMIT %s;
            """,
            (
                position_group,
                season,
                competition,
                limit
            )
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        candidates = []

        for row in rows:
            candidates.append(
                {
                    "player_name": row[0],
                    "season": row[1],
                    "competition": row[2],
                    "position_group": row[3],
                    "final_scout_score": safe_float(row[4]),
                    "role_score": safe_float(row[5]),
                    "data_confidence_score": safe_float(row[6]),
                    "total_risk_score": safe_float(row[7]),
                    "decision_label": row[8],
                    "priority_level": row[9],
                    "created_at": row[10]
                }
            )

        if len(candidates) == 0:
            return {
                "ok": True,
                "intent": "position_candidates",
                "answer": (
                    f"{position_group} pozisyonu için kayıtlı final rapor bulunamadı. "
                    "Önce bu pozisyondaki oyuncular için final raporları save=true ile kaydetmelisin."
                ),
                "data": {
                    "position_group": position_group,
                    "candidates": []
                },
                "suggested_actions": [
                    "Oyuncu final raporu oluştur",
                    "Dashboard top candidates endpointini çalıştır"
                ]
            }

        answer = f"{position_group} için en iyi adaylar:\n"

        for index, item in enumerate(candidates, start=1):
            answer += (
                f"\n{index}. {item['player_name']} | "
                f"Final: %{format_number(item['final_scout_score'])} | "
                f"Rol: %{format_number(item['role_score'])} | "
                f"Risk: %{format_number(item['total_risk_score'])} | "
                f"Karar: {item['decision_label']}"
            )

        return {
            "ok": True,
            "intent": "position_candidates",
            "answer": answer,
            "data": json_safe(
                {
                    "position_group": position_group,
                    "candidates": candidates
                }
            ),
            "suggested_actions": [
                "Bu listedeki ilk oyuncuyu analiz et",
                "Riskli adayları göster",
                "Veri eksiği olanları göster"
            ]
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "intent": "position_candidates",
            "answer": "Pozisyon adayları alınırken hata oluştu: " + repr(e),
            "data": {},
            "suggested_actions": []
        }


def riskli_adaylar_cevabi(season, competition):
    sonuc = riskli_adaylar_getir(
        limit=10,
        season=season,
        competition=competition
    )

    players = sonuc.get("players", [])

    if len(players) == 0:
        return {
            "ok": True,
            "intent": "risky_candidates",
            "answer": "Kayıtlı final raporlar içinde yüksek riskli aday bulunamadı veya henüz rapor kaydı yok.",
            "data": sonuc,
            "suggested_actions": [
                "Önce final raporları save=true ile kaydet",
                "Sonra tekrar riskli adayları sor"
            ]
        }

    answer = "Riskli adaylar:\n"

    for index, item in enumerate(players[:10], start=1):
        answer += (
            f"\n{index}. {item['player_name']} | "
            f"{item['position_group']} | "
            f"Risk: %{format_number(item['total_risk_score'])} | "
            f"Sakatlık: %{format_number(item['injury_risk_score'])} | "
            f"Finansal: %{format_number(item['financial_risk_score'])}"
        )

    return {
        "ok": True,
        "intent": "risky_candidates",
        "answer": answer,
        "data": json_safe(sonuc),
        "suggested_actions": [
            "En iyi adayları göster",
            "Veri eksiği olanları göster"
        ]
    }


def veri_eksigi_cevabi(season, competition):
    sonuc = veri_eksigi_olan_oyuncular_getir(
        limit=10,
        season=season,
        competition=competition
    )

    players = sonuc.get("players", [])

    if len(players) == 0:
        return {
            "ok": True,
            "intent": "missing_data",
            "answer": "Veri güven skoru düşük kayıtlı oyuncu bulunamadı veya henüz final rapor kaydı yok.",
            "data": sonuc,
            "suggested_actions": [
                "Önce final raporları save=true ile kaydet",
                "Sonra tekrar veri eksiği olanları sor"
            ]
        }

    answer = "Veri eksiği olan oyuncular:\n"

    for index, item in enumerate(players[:10], start=1):
        answer += (
            f"\n{index}. {item['player_name']} | "
            f"{item['position_group']} | "
            f"Veri Güveni: %{format_number(item['data_confidence_score'])} | "
            f"Final: %{format_number(item['final_scout_score'])}"
        )

    return {
        "ok": True,
        "intent": "missing_data",
        "answer": answer,
        "data": json_safe(sonuc),
        "suggested_actions": [
            "Bu oyunculardan biri için final rapor oluştur",
            "Eksik veri notlarını incele"
        ]
    }


def oyuncu_arama_cevabi(user_message):
    kelime = user_message.replace("oyuncu", "").replace("ara", "").replace("bul", "").strip()

    if kelime == "":
        kelime = user_message

    players = oyuncu_arama_sonuclari_getir(
        kelime,
        limit=10
    )

    if len(players) == 0:
        return {
            "ok": True,
            "intent": "player_search",
            "answer": "Bu arama için oyuncu bulunamadı.",
            "data": {
                "query": kelime,
                "players": []
            },
            "suggested_actions": [
                "Oyuncu adını daha net yaz",
                "Soyad ile ara"
            ]
        }

    answer = "Bulduğum oyuncular:\n"

    for index, item in enumerate(players, start=1):
        answer += f"\n{index}. {item['name']}"

    return {
        "ok": True,
        "intent": "player_search",
        "answer": answer,
        "data": {
            "query": kelime,
            "players": players
        },
        "suggested_actions": [
            "Bu oyunculardan birini analiz et",
            "Örnek: Salah alınır mı?"
        ]
    }


def yardim_cevabi():
    answer = """
Ben KOÇ AI sohbet motoruyum. Şu anda şunları yapabilirim:

- Oyuncu hakkında final scout kararı verebilirim.
- Oyuncunun risklerini açıklayabilirim.
- Final skorun neden yüksek/düşük olduğunu anlatabilirim.
- En iyi kayıtlı transfer adaylarını listeleyebilirim.
- Pozisyona göre aday listeleyebilirim.
- Veri eksiği olan oyuncuları gösterebilirim.

Örnek sorular:
- Salah alınır mı?
- Haaland'ın riski ne?
- Final skoru neden düşük?
- En iyi forvet adaylarını göster.
- Kanat oyuncusu öner.
- Veri eksiği olan oyuncular kim?
""".strip()

    return {
        "ok": True,
        "intent": "help",
        "answer": answer,
        "data": {},
        "suggested_actions": [
            "Salah alınır mı?",
            "En iyi adayları göster",
            "Riskli adayları göster"
        ]
    }


# ============================================================
# ANA SOHBET FONKSİYONU
# ============================================================

def ai_koc_sohbet_et(
    user_message,
    session_id=None,
    player_name=None,
    season="2024/2025",
    competition="EPL",
    save_analysis=False,
    save_log=True
):
    if session_id is None or str(session_id).strip() == "":
        session_id = str(uuid.uuid4())

    user_message = safe_text(user_message, "")

    if user_message == "":
        response = {
            "ok": False,
            "session_id": session_id,
            "intent": "empty_message",
            "answer": "Boş mesaj gönderildi.",
            "data": {},
            "suggested_actions": [
                "Salah alınır mı?",
                "En iyi adayları göster"
            ]
        }

        return response

    intent = niyet_tespit_et(user_message)

    detected_player = mesajdan_oyuncu_bul(
        user_message,
        explicit_player_name=player_name
    )

    detected_player_name = None

    if detected_player is not None:
        detected_player_name = detected_player["full_name"]

    msg_lower = metin_kucult(user_message)

    # Özel dashboard niyetleri
    if "riskli aday" in msg_lower or "riskli oyuncu" in msg_lower:
        intent = "risky_candidates"

    if "veri eksiği" in msg_lower or "veri eksigi" in msg_lower or "eksik veri" in msg_lower:
        intent = "missing_data"

    # ------------------------------------------------------------
    # Cevap yönlendirme
    # ------------------------------------------------------------
    if intent == "help":
        response = yardim_cevabi()

    elif intent == "player_search":
        response = oyuncu_arama_cevabi(user_message)

    elif intent == "top_candidates":
        response = top_adaylar_cevabi(
            season,
            competition
        )

    elif intent == "position_candidates":
        position_group = pozisyon_kelimesi_bul(user_message)

        if position_group is None:
            response = top_adaylar_cevabi(
                season,
                competition
            )
        else:
            response = pozisyon_adaylari_cevabi(
                position_group,
                season,
                competition,
                limit=10
            )

    elif intent == "risky_candidates":
        response = riskli_adaylar_cevabi(
            season,
            competition
        )

    elif intent == "missing_data":
        response = veri_eksigi_cevabi(
            season,
            competition
        )

    elif intent == "risk_analysis":
        if detected_player_name is None:
            response = oyuncu_yok_cevabi(
                user_message,
                season,
                competition
            )
        else:
            response = risk_cevabi(
                detected_player_name,
                season,
                competition,
                save_analysis=save_analysis
            )

    elif intent == "explain_score":
        if detected_player_name is None:
            response = oyuncu_yok_cevabi(
                user_message,
                season,
                competition
            )
        else:
            response = skor_aciklama_cevabi(
                detected_player_name,
                season,
                competition,
                save_analysis=save_analysis
            )

    elif intent in ["player_decision", "player_final_report"]:
        if detected_player_name is None:
            response = oyuncu_yok_cevabi(
                user_message,
                season,
                competition
            )
        else:
            response = oyuncu_karar_cevabi(
                detected_player_name,
                season,
                competition,
                save_analysis=save_analysis
            )

    else:
        if detected_player_name is not None:
            response = oyuncu_karar_cevabi(
                detected_player_name,
                season,
                competition,
                save_analysis=save_analysis
            )
        else:
            response = yardim_cevabi()
            response["intent"] = "general_question"

    response["session_id"] = session_id
    response["detected_player_name"] = detected_player_name
    response["season"] = season
    response["competition"] = competition

    if save_log:
        ai_koc_log_kaydet(
            session_id,
            user_message,
            response.get("intent", intent),
            detected_player_name,
            season,
            competition,
            response.get("answer", ""),
            response
        )

    return json_safe(response)


# ============================================================
# ÖRNEK SORULAR
# ============================================================

def ai_koc_ornek_sorular_getir():
    return {
        "ok": True,
        "examples": [
            "Salah alınır mı?",
            "Mohamed Salah final raporu çıkar.",
            "Haaland'ın riski ne?",
            "Final skoru neden düşük?",
            "En iyi transfer adaylarını göster.",
            "Riskli adayları göster.",
            "Veri eksiği olan oyuncular kim?",
            "Forvet oyuncusu öner.",
            "Kanat oyuncusu öner.",
            "Stoper adaylarını göster.",
            "Kaleci adaylarını göster."
        ]
    }


# ============================================================
# MAIN MENÜ İÇİN BASİT SİSTEM
# ============================================================

def ai_koc_sohbet_sistemi_calistir(
    islem,
    user_message=None,
    player_name=None,
    season="2024/2025",
    competition="EPL"
):
    islem = safe_text(islem, "")

    if islem == "1":
        sonuc = ai_koc_sohbet_et(
            user_message=user_message,
            player_name=player_name,
            season=season,
            competition=competition,
            save_analysis=False,
            save_log=True
        )

        return sonuc.get("answer", "Cevap üretilemedi.")

    if islem == "2":
        examples = ai_koc_ornek_sorular_getir()

        text = """
========================================
      KOÇ AI ÖRNEK SOHBET SORULARI
========================================
"""

        for item in examples["examples"]:
            text += "- " + item + "\n"

        return text

    return """
Geçersiz seçim.

1 - AI Koç'a soru sor
2 - Örnek soruları göster
"""