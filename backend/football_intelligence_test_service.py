from psycopg2 import sql as pgsql
import importlib
from datetime import datetime

from db import get_connection


# ============================================================
# KOÇ AI - BACKEND GENEL FUTBOL ZEKÂ TESTİ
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


def tablo_kayit_sayisi(cursor, tablo_adi):
    if not tablo_var_mi(cursor, tablo_adi):
        return None

    cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(tablo_adi)))
    row = cursor.fetchone()

    if row is None:
        return 0

    return safe_int(row[0])


def futbol_zeka_test_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS football_intelligence_test_runs (
            id SERIAL PRIMARY KEY,
            test_type VARCHAR(100),
            status VARCHAR(50),
            success_count INTEGER DEFAULT 0,
            warning_count INTEGER DEFAULT 0,
            error_count INTEGER DEFAULT 0,
            report_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )


def test_sonucu_kaydet(test_type, status, success_count, warning_count, error_count, report_text):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        futbol_zeka_test_tablosu_olustur(cursor)

        cursor.execute(
            """
            INSERT INTO football_intelligence_test_runs (
                test_type,
                status,
                success_count,
                warning_count,
                error_count,
                report_text,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
            """,
            (
                test_type,
                status,
                success_count,
                warning_count,
                error_count,
                report_text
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
# PYTHON MODÜL TESTLERİ
# ============================================================

def modul_fonksiyon_testi(module_name, function_names):
    sonuc = {
        "module_name": module_name,
        "module_ok": False,
        "functions": [],
        "error": ""
    }

    try:
        module = importlib.import_module(module_name)
        sonuc["module_ok"] = True

        for function_name in function_names:
            has_func = hasattr(module, function_name)

            sonuc["functions"].append(
                {
                    "function_name": function_name,
                    "ok": has_func
                }
            )

    except Exception as e:
        sonuc["module_ok"] = False
        sonuc["error"] = repr(e)

    return sonuc


def tum_modulleri_test_et():
    expected_modules = [
        {
            "module": "position_classification_service",
            "functions": [
                "pozisyon_siniflandirma_sistemi_calistir",
                "oyuncu_pozisyon_siniflandir"
            ]
        },
        {
            "module": "position_weight_analysis_service",
            "functions": [
                "pozisyon_agirlik_analiz_sistemi_calistir",
                "oyuncu_pozisyon_agirlik_analizi_getir"
            ]
        },
        {
            "module": "data_quality_v2_service",
            "functions": [
                "veri_guven_sistemi_v2_calistir",
                "oyuncu_veri_guven_analizi_getir"
            ]
        },
        {
            "module": "injury_risk_engine",
            "functions": [
                "sakatlik_risk_sistemi_calistir",
                "oyuncu_sakatlik_risk_analizi_getir"
            ]
        },
        {
            "module": "financial_value_engine",
            "functions": [
                "maliyet_deger_sistemi_calistir",
                "oyuncu_maliyet_deger_analizi_getir"
            ]
        },
        {
            "module": "goalkeeper_analysis_engine",
            "functions": [
                "kaleci_analiz_sistemi_calistir",
                "kaleci_analizi_getir"
            ]
        },
        {
            "module": "defender_analysis_engine",
            "functions": [
                "defans_analiz_sistemi_calistir",
                "defans_analizi_getir"
            ]
        },
        {
            "module": "midfielder_analysis_engine",
            "functions": [
                "orta_saha_analiz_sistemi_calistir",
                "orta_saha_analizi_getir"
            ]
        },
        {
            "module": "attacker_analysis_engine",
            "functions": [
                "hucum_analiz_sistemi_calistir",
                "hucum_analizi_getir"
            ]
        },
        {
            "module": "scout_decision_engine",
            "functions": [
                "scout_karar_sistemi_calistir",
                "scout_karar_analizi_getir"
            ]
        },
        {
            "module": "final_player_report_engine",
            "functions": [
                "final_futbolcu_rapor_sistemi_calistir",
                "final_futbolcu_profili_getir"
            ]
        }
    ]

    results = []

    for item in expected_modules:
        results.append(
            modul_fonksiyon_testi(
                item["module"],
                item["functions"]
            )
        )

    return results


# ============================================================
# VERİTABANI TESTLERİ
# ============================================================

def db_baglanti_testi():
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT version();")
        row = cursor.fetchone()

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "message": safe_text(row[0])
        }

    except Exception as e:
        return {
            "ok": False,
            "message": repr(e)
        }


def db_tablo_testleri():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        required_tables = [
            "players",
            "player_stats"
        ]

        v2_tables = [
            "player_positions",
            "player_contracts",
            "player_market_values",
            "player_injuries",
            "player_physical_profiles",
            "player_discipline",
            "goalkeeper_stats",
            "player_scout_notes",
            "position_analysis_weights",
            "player_data_quality"
        ]

        analysis_tables = [
            "player_injury_risk_assessments",
            "player_financial_assessments",
            "goalkeeper_assessments",
            "defender_assessments",
            "midfielder_assessments",
            "attacker_assessments",
            "scout_decision_assessments",
            "final_player_reports"
        ]

        results = []

        for table in required_tables:
            results.append(
                {
                    "table": table,
                    "type": "required",
                    "exists": tablo_var_mi(cursor, table),
                    "count": tablo_kayit_sayisi(cursor, table)
                }
            )

        for table in v2_tables:
            results.append(
                {
                    "table": table,
                    "type": "v2_data",
                    "exists": tablo_var_mi(cursor, table),
                    "count": tablo_kayit_sayisi(cursor, table)
                }
            )

        for table in analysis_tables:
            results.append(
                {
                    "table": table,
                    "type": "analysis_result",
                    "exists": tablo_var_mi(cursor, table),
                    "count": tablo_kayit_sayisi(cursor, table)
                }
            )

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "tables": results
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "message": repr(e),
            "tables": []
        }


def veri_hacmi_testleri():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sonuc = {
            "players_count": 0,
            "player_stats_count": 0,
            "xg_xa_rows": 0,
            "position_weight_count": 0,
            "position_rows": 0,
            "goalkeeper_rows": 0
        }

        if tablo_var_mi(cursor, "players"):
            cursor.execute("SELECT COUNT(*) FROM players;")
            sonuc["players_count"] = safe_int(cursor.fetchone()[0])

        if tablo_var_mi(cursor, "player_stats"):
            cursor.execute("SELECT COUNT(*) FROM player_stats;")
            sonuc["player_stats_count"] = safe_int(cursor.fetchone()[0])

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM player_stats
                WHERE COALESCE(xg, 0) > 0
                OR COALESCE(xa, 0) > 0;
                """
            )
            sonuc["xg_xa_rows"] = safe_int(cursor.fetchone()[0])

        if tablo_var_mi(cursor, "position_analysis_weights"):
            cursor.execute("SELECT COUNT(*) FROM position_analysis_weights;")
            sonuc["position_weight_count"] = safe_int(cursor.fetchone()[0])

        if tablo_var_mi(cursor, "player_positions"):
            cursor.execute("SELECT COUNT(*) FROM player_positions;")
            sonuc["position_rows"] = safe_int(cursor.fetchone()[0])

        if tablo_var_mi(cursor, "goalkeeper_stats"):
            cursor.execute("SELECT COUNT(*) FROM goalkeeper_stats;")
            sonuc["goalkeeper_rows"] = safe_int(cursor.fetchone()[0])

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "data": sonuc
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "message": repr(e),
            "data": {}
        }


# ============================================================
# OYUNCU TESTLERİ
# ============================================================

def oyuncu_var_mi(player_name):
    conn = get_connection()

    try:
        cursor = conn.cursor()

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

        cursor.close()
        conn.close()

        if row is None:
            return None

        return {
            "id": row[0],
            "full_name": row[1]
        }

    except:
        try:
            conn.close()
        except:
            pass

        return None


def tek_oyuncu_pipeline_testi(player_name, season=None, competition=None):
    try:
        from final_player_report_engine import final_futbolcu_profili_getir

        sonuc = final_futbolcu_profili_getir(
            player_name,
            season,
            competition,
            save_to_db=False
        )

        if not sonuc.get("found", False):
            return {
                "ok": False,
                "player_name": player_name,
                "message": safe_text(sonuc.get("message")),
                "position_group": "Bilinmiyor",
                "final_score": 0,
                "decision": "Test başarısız"
            }

        return {
            "ok": True,
            "player_name": sonuc.get("full_name"),
            "message": "Final futbolcu profili üretildi.",
            "position_group": sonuc.get("position_group"),
            "final_score": sonuc.get("final_scout_score"),
            "decision": sonuc.get("decision_label"),
            "priority": sonuc.get("priority_level"),
            "data_confidence": sonuc.get("data_confidence_score"),
            "risk": sonuc.get("total_risk_score")
        }

    except Exception as e:
        return {
            "ok": False,
            "player_name": player_name,
            "message": repr(e),
            "position_group": "Bilinmiyor",
            "final_score": 0,
            "decision": "Test hatası"
        }


def ornek_pozisyon_pipeline_testleri(season=None, competition=None):
    test_gruplari = [
        {
            "label": "Hücum",
            "candidates": [
                "Mohamed Salah",
                "Erling Haaland",
                "Bukayo Saka"
            ]
        },
        {
            "label": "Defans",
            "candidates": [
                "Virgil van Dijk",
                "Trent Alexander-Arnold",
                "William Saliba"
            ]
        },
        {
            "label": "Orta saha",
            "candidates": [
                "Rodri",
                "Martin Odegaard",
                "Martin Ødegaard",
                "Declan Rice"
            ]
        },
        {
            "label": "Kaleci",
            "candidates": [
                "Alisson",
                "Ederson",
                "David Raya"
            ]
        }
    ]

    results = []

    for grup in test_gruplari:
        bulunan_oyuncu = None

        for aday in grup["candidates"]:
            oyuncu = oyuncu_var_mi(aday)

            if oyuncu is not None:
                bulunan_oyuncu = oyuncu
                break

        if bulunan_oyuncu is None:
            results.append(
                {
                    "label": grup["label"],
                    "ok": False,
                    "player_name": "Bulunamadı",
                    "message": "Bu grup için örnek oyuncu veritabanında bulunamadı.",
                    "position_group": "Bilinmiyor",
                    "final_score": 0,
                    "decision": "Test edilemedi"
                }
            )
        else:
            test = tek_oyuncu_pipeline_testi(
                bulunan_oyuncu["full_name"],
                season,
                competition
            )

            test["label"] = grup["label"]
            results.append(test)

    return results


# ============================================================
# GENEL RAPOR
# ============================================================

def genel_durum_belirle(error_count, warning_count):
    if error_count > 0:
        return "Hatalı"

    if warning_count > 0:
        return "Uyarılı"

    return "Başarılı"


def futbol_zeka_genel_test_raporu_olustur():
    success_count = 0
    warning_count = 0
    error_count = 0

    rapor = """
========================================
      KOÇ AI BACKEND GENEL FUTBOL ZEKÂ TESTİ
========================================

Bu test backend futbol zekâ motorlarının genel durumunu kontrol eder.
"""

    # ------------------------------------------------------------
    # 1. DB bağlantısı
    # ------------------------------------------------------------
    db_test = db_baglanti_testi()

    rapor += """

========================================
1. POSTGRESQL BAĞLANTI TESTİ
========================================
"""

    if db_test["ok"]:
        success_count += 1
        rapor += f"Durum: BAŞARILI\nMesaj: {db_test['message']}\n"
    else:
        error_count += 1
        rapor += f"Durum: HATA\nMesaj: {db_test['message']}\n"

    # ------------------------------------------------------------
    # 2. Modül testleri
    # ------------------------------------------------------------
    module_results = tum_modulleri_test_et()

    rapor += """

========================================
2. PYTHON MODÜL VE FONKSİYON TESTLERİ
========================================
"""

    for item in module_results:
        if item["module_ok"]:
            rapor += f"\n[OK] {item['module_name']} import edildi.\n"
            success_count += 1

            for func in item["functions"]:
                if func["ok"]:
                    rapor += f"  - [OK] {func['function_name']}\n"
                    success_count += 1
                else:
                    rapor += f"  - [HATA] {func['function_name']} bulunamadı.\n"
                    error_count += 1
        else:
            rapor += f"\n[HATA] {item['module_name']} import edilemedi.\n"
            rapor += f"Sebep: {item['error']}\n"
            error_count += 1

    # ------------------------------------------------------------
    # 3. Tablo testleri
    # ------------------------------------------------------------
    rapor += """

========================================
3. VERİTABANI TABLO TESTLERİ
========================================
"""

    table_test = db_tablo_testleri()

    if not table_test["ok"]:
        error_count += 1
        rapor += f"Tablo testi çalışmadı: {table_test['message']}\n"
    else:
        for table in table_test["tables"]:
            exists = table["exists"]
            count = table["count"]

            if table["type"] == "required":
                if exists:
                    success_count += 1
                    rapor += f"[OK] {table['table']} | Kayıt: {count}\n"
                else:
                    error_count += 1
                    rapor += f"[HATA] {table['table']} yok. Bu tablo zorunlu.\n"

            elif table["type"] == "v2_data":
                if exists:
                    success_count += 1
                    rapor += f"[OK] {table['table']} | Kayıt: {count}\n"
                else:
                    warning_count += 1
                    rapor += f"[UYARI] {table['table']} yok. 56. menü çalıştırılmalı.\n"

            else:
                if exists:
                    success_count += 1
                    rapor += f"[OK] {table['table']} | Kayıt: {count}\n"
                else:
                    warning_count += 1
                    rapor += f"[UYARI] {table['table']} henüz yok. İlgili analiz menüsü ilk çalışınca oluşur.\n"

    # ------------------------------------------------------------
    # 4. Veri hacmi
    # ------------------------------------------------------------
    rapor += """

========================================
4. VERİ HACMİ VE ANALİZ VERİSİ TESTİ
========================================
"""

    data_test = veri_hacmi_testleri()

    if not data_test["ok"]:
        error_count += 1
        rapor += f"Veri hacmi testi çalışmadı: {data_test['message']}\n"
    else:
        data = data_test["data"]

        rapor += f"Oyuncu Sayısı: {data['players_count']}\n"
        rapor += f"player_stats Kayıt Sayısı: {data['player_stats_count']}\n"
        rapor += f"xG/xA İçeren Satır Sayısı: {data['xg_xa_rows']}\n"
        rapor += f"Pozisyon Ağırlık Sayısı: {data['position_weight_count']}\n"
        rapor += f"player_positions Kayıt Sayısı: {data['position_rows']}\n"
        rapor += f"goalkeeper_stats Kayıt Sayısı: {data['goalkeeper_rows']}\n"

        if data["players_count"] > 0:
            success_count += 1
        else:
            error_count += 1
            rapor += "[HATA] Oyuncu verisi yok.\n"

        if data["player_stats_count"] > 0:
            success_count += 1
        else:
            error_count += 1
            rapor += "[HATA] player_stats verisi yok.\n"

        if data["xg_xa_rows"] > 0:
            success_count += 1
        else:
            warning_count += 1
            rapor += "[UYARI] xG/xA verisi düşük veya yok.\n"

        if data["position_weight_count"] > 0:
            success_count += 1
        else:
            warning_count += 1
            rapor += "[UYARI] Pozisyon ağırlıkları yok. 56. menü tekrar çalıştırılmalı.\n"

    # ------------------------------------------------------------
    # 5. Örnek pipeline testleri
    # ------------------------------------------------------------
    rapor += """

========================================
5. ÖRNEK POZİSYON PIPELINE TESTLERİ
========================================
"""

    pipeline_results = ornek_pozisyon_pipeline_testleri(
        season="2024/2025",
        competition="EPL"
    )

    for item in pipeline_results:
        if item["ok"]:
            success_count += 1
            rapor += (
                f"[OK] {item['label']} | "
                f"{item['player_name']} | "
                f"{item['position_group']} | "
                f"Final: %{format_number(item['final_score'])} | "
                f"Karar: {item['decision']}\n"
            )
        else:
            warning_count += 1
            rapor += (
                f"[UYARI] {item['label']} | "
                f"{item['player_name']} | "
                f"{item['message']}\n"
            )

    status = genel_durum_belirle(error_count, warning_count)

    rapor += f"""

========================================
6. GENEL SONUÇ
========================================

Durum: {status}

Başarılı Kontrol: {success_count}
Uyarı: {warning_count}
Hata: {error_count}

Yorum:
"""

    if status == "Başarılı":
        rapor += """
Backend futbol zekâ sistemi genel olarak sağlıklı görünüyor.
Bir sonraki aşamada API hazırlığına geçilebilir.
"""
    elif status == "Uyarılı":
        rapor += """
Sistem çalışabilir durumda ama bazı veri veya tablo eksikleri var.
Bu genelde normaldir çünkü bazı analiz tabloları sadece ilgili menü ilk çalışınca oluşur.
"""
    else:
        rapor += """
Sistemde düzeltilmesi gereken kritik hata var.
Önce hata verilen modül veya tablo düzeltilmeli.
"""

    rapor += """

========================================
7. SONRAKİ ADIM ÖNERİSİ
========================================

Sistem testinden sonra mantıklı sıra:

70 - API mimarisi ve FastAPI başlangıcı
71 - Modern dashboard veri endpointleri
72 - AI Koç sohbet motoru
73 - Frontend tasarım planı
"""

    test_sonucu_kaydet(
        "genel_futbol_zeka_testi",
        status,
        success_count,
        warning_count,
        error_count,
        rapor
    )

    return rapor


# ============================================================
# TEK OYUNCU TEST RAPORU
# ============================================================

def tek_oyuncu_futbol_zeka_test_raporu_olustur(player_name, season=None, competition=None):
    test = tek_oyuncu_pipeline_testi(
        player_name,
        season,
        competition
    )

    status = "Başarılı" if test["ok"] else "Hatalı"

    rapor = f"""
========================================
      KOÇ AI TEK OYUNCU FUTBOL ZEKÂ TESTİ
========================================

Oyuncu: {player_name}
Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

Durum: {status}

========================================
TEST SONUCU
========================================

Oyuncu Adı: {safe_text(test.get('player_name'))}
Pozisyon Grubu: {safe_text(test.get('position_group'))}
Final Scout Skoru: %{format_number(test.get('final_score'))}
Karar: {safe_text(test.get('decision'))}
Öncelik: {safe_text(test.get('priority'))}
Veri Güveni: %{format_number(test.get('data_confidence'))}
Risk: %{format_number(test.get('risk'))}

Mesaj:
{safe_text(test.get('message'))}

========================================
YORUM
========================================
"""

    if test["ok"]:
        rapor += """
Bu oyuncu için uçtan uca final futbolcu profili üretilebildi.
Yani pozisyon sınıflandırma, doğru motor seçimi, scout kararı ve final rapor zinciri çalışıyor.
"""
    else:
        rapor += """
Bu oyuncu için uçtan uca test başarısız oldu.
Hata mesajına göre ilgili motor veya veri kontrol edilmeli.
"""

    test_sonucu_kaydet(
        "tek_oyuncu_futbol_zeka_testi",
        status,
        1 if test["ok"] else 0,
        0,
        0 if test["ok"] else 1,
        rapor
    )

    return rapor


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def futbol_zeka_test_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None
):
    islem = safe_text(islem, "")

    if islem == "1":
        return futbol_zeka_genel_test_raporu_olustur()

    if islem == "2":
        return tek_oyuncu_futbol_zeka_test_raporu_olustur(
            player_name,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Backend genel futbol zekâ testi
2 - Tek oyuncu uçtan uca futbol zekâ testi
"""