import os
import importlib
from datetime import datetime

from db import get_connection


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


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def backend_klasoru_getir():
    return os.path.dirname(os.path.abspath(__file__))


def outputs_klasoru_getir():
    return os.path.join(
        proje_klasoru_getir(),
        "outputs"
    )


def durum_emoji(durum):
    if durum == "OK":
        return "✅"

    if durum == "UYARI":
        return "⚠️"

    if durum == "HATA":
        return "❌"

    return "ℹ️"


def test_sonucu_olustur(kategori, ad, durum, aciklama):
    return {
        "category": kategori,
        "name": ad,
        "status": durum,
        "message": aciklama
    }


def sonuc_ekle(sonuclar, kategori, ad, durum, aciklama):
    sonuclar.append(
        test_sonucu_olustur(
            kategori,
            ad,
            durum,
            aciklama
        )
    )


# ============================================================
# DOSYA KONTROLLERİ
# ============================================================

def beklenen_dosyalar_getir():
    return [
        "db.py",
        "main.py",

        "player_search_service.py",
        "player_comparison_engine.py",
        "professional_player_report_engine.py",

        "team_analysis_service.py",
        "team_need_service.py",

        "shortlist_engine.py",
        "auto_shortlist_service.py",
        "auto_candidate_review_service.py",

        "report_export_service.py",
        "auto_review_archive_service.py",
        "player_decision_center_service.py",
        "player_decision_archive_service.py",

        "global_archive_search_service.py",
        "archive_search_open_service.py",
        "archive_dashboard_service.py",
        "archive_maintenance_service.py",
        "advanced_archive_maintenance_service.py",

        "system_health_service.py",
        "system_test_service.py"
    ]


def dosya_kontrollerini_yap():
    sonuclar = []
    backend_klasoru = backend_klasoru_getir()

    for dosya_adi in beklenen_dosyalar_getir():
        path = os.path.join(
            backend_klasoru,
            dosya_adi
        )

        if os.path.exists(path):
            sonuc_ekle(
                sonuclar,
                "Dosya",
                dosya_adi,
                "OK",
                "Dosya mevcut."
            )
        else:
            sonuc_ekle(
                sonuclar,
                "Dosya",
                dosya_adi,
                "UYARI",
                "Dosya bulunamadı. Bu özellik eklenmemiş veya dosya adı farklı olabilir."
            )

    return sonuclar


# ============================================================
# MODÜL VE FONKSİYON KONTROLLERİ
# ============================================================

def beklenen_moduller_getir():
    return [
        {
            "module": "db",
            "functions": ["get_connection"]
        },
        {
            "module": "player_search_service",
            "functions": ["oyuncu_arama_raporu_olustur"]
        },
        {
            "module": "player_comparison_engine",
            "functions": [
                "oyuncu_karsilastirma_raporu_olustur",
                "oyuncu_karsilastirma_raporunu_kaydet"
            ]
        },
        {
            "module": "team_analysis_service",
            "functions": ["takim_kadro_raporu_olustur", "takim_oyuncularini_getir"]
        },
        {
            "module": "team_need_service",
            "functions": ["takim_ihtiyac_analizi_raporu_olustur"]
        },
        {
            "module": "shortlist_engine",
            "functions": [
                "transfer_kisa_liste_raporu_olustur",
                "transfer_kisa_liste_raporunu_kaydet",
                "kisa_liste_olustur"
            ]
        },
        {
            "module": "auto_shortlist_service",
            "functions": [
                "takim_ihtiyacina_gore_kisa_liste_raporu_olustur",
                "otomatik_rol_belirle"
            ]
        },
        {
            "module": "auto_candidate_review_service",
            "functions": [
                "otomatik_aday_inceleme_raporu_olustur",
                "otomatik_aday_inceleme_raporunu_kaydet"
            ]
        },
        {
            "module": "report_export_service",
            "functions": [
                "transfer_raporunu_dosyaya_kaydet",
                "son_transfer_raporlarini_listele",
                "son_transfer_raporunu_oku"
            ]
        },
        {
            "module": "auto_review_archive_service",
            "functions": [
                "auto_review_raporlarini_listele",
                "son_auto_review_raporunu_oku"
            ]
        },
        {
            "module": "player_decision_center_service",
            "functions": ["oyuncu_karar_merkezi_raporu_olustur"]
        },
        {
            "module": "player_decision_archive_service",
            "functions": [
                "oyuncu_karar_merkezi_raporu_olustur_ve_kaydet",
                "oyuncu_karar_merkezi_raporlarini_listele"
            ]
        },
        {
            "module": "global_archive_search_service",
            "functions": [
                "arsivde_ara",
                "arsiv_arama_raporu_olustur"
            ]
        },
        {
            "module": "archive_search_open_service",
            "functions": [
                "arsivde_ara_ve_sonuclari_getir",
                "secilen_arsiv_raporunu_ac"
            ]
        },
        {
            "module": "archive_dashboard_service",
            "functions": ["arsiv_dashboard_raporu_olustur"]
        },
        {
            "module": "advanced_archive_maintenance_service",
            "functions": ["gelismis_arsiv_bakim_ve_onarim_yap"]
        },
        {
            "module": "system_health_service",
            "functions": ["sistem_saglik_raporu_olustur"]
        }
    ]


def modul_kontrollerini_yap():
    sonuclar = []

    for item in beklenen_moduller_getir():
        module_name = item["module"]
        function_names = item["functions"]

        try:
            module = importlib.import_module(module_name)

            sonuc_ekle(
                sonuclar,
                "Modül",
                module_name,
                "OK",
                "Modül başarıyla import edildi."
            )

            for function_name in function_names:
                if hasattr(module, function_name):
                    sonuc_ekle(
                        sonuclar,
                        "Fonksiyon",
                        module_name + "." + function_name,
                        "OK",
                        "Fonksiyon mevcut."
                    )
                else:
                    sonuc_ekle(
                        sonuclar,
                        "Fonksiyon",
                        module_name + "." + function_name,
                        "HATA",
                        "Fonksiyon bu modül içinde bulunamadı."
                    )

        except Exception as e:
            sonuc_ekle(
                sonuclar,
                "Modül",
                module_name,
                "HATA",
                "Modül import edilemedi: " + repr(e)
            )

    return sonuclar


# ============================================================
# VERİTABANI KONTROLLERİ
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


def tablo_satir_sayisi_getir(cursor, tablo_adi):
    cursor.execute(
        f"""
        SELECT COUNT(*)
        FROM {tablo_adi};
        """
    )

    row = cursor.fetchone()

    if row is None:
        return 0

    return safe_int(row[0], 0)


def kolon_var_mi(cursor, tablo_adi, kolon_adi):
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND table_name = %s
            AND column_name = %s
        );
        """,
        (tablo_adi, kolon_adi)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row[0])


def veritabani_kontrollerini_yap():
    sonuclar = []

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT 1;")
        row = cursor.fetchone()

        if row is not None and row[0] == 1:
            sonuc_ekle(
                sonuclar,
                "Veritabanı",
                "PostgreSQL bağlantısı",
                "OK",
                "Veritabanı bağlantısı başarılı."
            )
        else:
            sonuc_ekle(
                sonuclar,
                "Veritabanı",
                "PostgreSQL bağlantısı",
                "HATA",
                "SELECT 1 testi beklenen sonucu vermedi."
            )

        tablolar = ["players", "player_stats", "teams"]

        for tablo in tablolar:
            if tablo_var_mi(cursor, tablo):
                sayi = tablo_satir_sayisi_getir(cursor, tablo)

                sonuc_ekle(
                    sonuclar,
                    "Veritabanı Tablo",
                    tablo,
                    "OK",
                    f"Tablo mevcut. Satır sayısı: {sayi}"
                )
            else:
                sonuc_ekle(
                    sonuclar,
                    "Veritabanı Tablo",
                    tablo,
                    "UYARI",
                    "Tablo bulunamadı."
                )

        gerekli_player_stats_kolonlari = [
            "player_id",
            "season",
            "competition",
            "minutes_played",
            "goals",
            "assists",
            "xg",
            "xa"
        ]

        if tablo_var_mi(cursor, "player_stats"):
            for kolon in gerekli_player_stats_kolonlari:
                if kolon_var_mi(cursor, "player_stats", kolon):
                    sonuc_ekle(
                        sonuclar,
                        "Veritabanı Kolon",
                        "player_stats." + kolon,
                        "OK",
                        "Kolon mevcut."
                    )
                else:
                    sonuc_ekle(
                        sonuclar,
                        "Veritabanı Kolon",
                        "player_stats." + kolon,
                        "HATA",
                        "Kolon bulunamadı."
                    )

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM player_stats
                WHERE COALESCE(xg, 0) > 0
                OR COALESCE(xa, 0) > 0;
                """
            )

            xg_xa_count = safe_int(cursor.fetchone()[0], 0)

            if xg_xa_count > 0:
                sonuc_ekle(
                    sonuclar,
                    "Veri Kalitesi",
                    "xG/xA kayıtları",
                    "OK",
                    f"xG/xA içeren kayıt sayısı: {xg_xa_count}"
                )
            else:
                sonuc_ekle(
                    sonuclar,
                    "Veri Kalitesi",
                    "xG/xA kayıtları",
                    "UYARI",
                    "xG/xA içeren kayıt bulunamadı."
                )

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM player_stats
                WHERE season = '2024/2025'
                AND competition = 'EPL';
                """
            )

            epl_count = safe_int(cursor.fetchone()[0], 0)

            if epl_count > 0:
                sonuc_ekle(
                    sonuclar,
                    "Veri Kalitesi",
                    "2024/2025 EPL kayıtları",
                    "OK",
                    f"2024/2025 EPL kayıt sayısı: {epl_count}"
                )
            else:
                sonuc_ekle(
                    sonuclar,
                    "Veri Kalitesi",
                    "2024/2025 EPL kayıtları",
                    "UYARI",
                    "2024/2025 EPL kaydı bulunamadı."
                )

            cursor.execute(
                """
                SELECT p.full_name, ps.goals, ps.assists, ps.xg, ps.xa
                FROM players p
                JOIN player_stats ps ON ps.player_id = p.id
                WHERE LOWER(p.full_name) LIKE LOWER('%salah%')
                ORDER BY ps.minutes_played DESC
                LIMIT 1;
                """
            )

            salah = cursor.fetchone()

            if salah is not None:
                sonuc_ekle(
                    sonuclar,
                    "Veri Örneği",
                    "Salah kontrolü",
                    "OK",
                    f"Örnek oyuncu bulundu: {salah[0]} | Gol: {salah[1]} | Asist: {salah[2]} | xG: {salah[3]} | xA: {salah[4]}"
                )
            else:
                sonuc_ekle(
                    sonuclar,
                    "Veri Örneği",
                    "Salah kontrolü",
                    "UYARI",
                    "Salah verisi bulunamadı."
                )

        cursor.close()
        conn.close()

    except Exception as e:
        sonuc_ekle(
            sonuclar,
            "Veritabanı",
            "Genel veritabanı testi",
            "HATA",
            "Veritabanı testi sırasında hata oluştu: " + repr(e)
        )

    return sonuclar


# ============================================================
# OUTPUT VE ARŞİV KONTROLLERİ
# ============================================================

def beklenen_output_klasorleri_getir():
    outputs = outputs_klasoru_getir()

    return [
        {
            "name": "transfer_reports",
            "path": os.path.join(outputs, "transfer_reports")
        },
        {
            "name": "player_comparisons",
            "path": os.path.join(outputs, "player_comparisons")
        },
        {
            "name": "shortlists",
            "path": os.path.join(outputs, "shortlists")
        },
        {
            "name": "auto_candidate_reviews",
            "path": os.path.join(outputs, "auto_candidate_reviews")
        },
        {
            "name": "player_decision_reports",
            "path": os.path.join(outputs, "player_decision_reports")
        },
        {
            "name": "system_tests",
            "path": os.path.join(outputs, "system_tests")
        }
    ]


def klasor_yazma_testi_yap(klasor):
    try:
        os.makedirs(klasor, exist_ok=True)

        test_path = os.path.join(
            klasor,
            "write_test.txt"
        )

        with open(test_path, "w", encoding="utf-8") as dosya:
            dosya.write("KOÇ AI sistem yazma testi\n")

        if os.path.exists(test_path):
            os.remove(test_path)
            return True

        return False

    except:
        return False


def output_kontrollerini_yap():
    sonuclar = []

    outputs = outputs_klasoru_getir()

    if os.path.exists(outputs):
        sonuc_ekle(
            sonuclar,
            "Output",
            "outputs klasörü",
            "OK",
            "outputs klasörü mevcut."
        )
    else:
        try:
            os.makedirs(outputs, exist_ok=True)

            sonuc_ekle(
                sonuclar,
                "Output",
                "outputs klasörü",
                "OK",
                "outputs klasörü yoktu, oluşturuldu."
            )
        except Exception as e:
            sonuc_ekle(
                sonuclar,
                "Output",
                "outputs klasörü",
                "HATA",
                "outputs klasörü oluşturulamadı: " + repr(e)
            )

    for item in beklenen_output_klasorleri_getir():
        klasor = item["path"]

        if os.path.exists(klasor):
            sonuc_ekle(
                sonuclar,
                "Output Klasörü",
                item["name"],
                "OK",
                "Klasör mevcut."
            )
        else:
            try:
                os.makedirs(klasor, exist_ok=True)

                sonuc_ekle(
                    sonuclar,
                    "Output Klasörü",
                    item["name"],
                    "OK",
                    "Klasör yoktu, oluşturuldu."
                )
            except Exception as e:
                sonuc_ekle(
                    sonuclar,
                    "Output Klasörü",
                    item["name"],
                    "HATA",
                    "Klasör oluşturulamadı: " + repr(e)
                )
                continue

        if klasor_yazma_testi_yap(klasor):
            sonuc_ekle(
                sonuclar,
                "Yazma Testi",
                item["name"],
                "OK",
                "Klasöre yazma/silme testi başarılı."
            )
        else:
            sonuc_ekle(
                sonuclar,
                "Yazma Testi",
                item["name"],
                "HATA",
                "Klasöre yazma/silme testi başarısız."
            )

    return sonuclar


# ============================================================
# RAPOR OLUŞTURMA
# ============================================================

def sonuc_sayilarini_hesapla(sonuclar):
    sayilar = {
        "OK": 0,
        "UYARI": 0,
        "HATA": 0,
        "BILGI": 0,
        "TOPLAM": len(sonuclar)
    }

    for sonuc in sonuclar:
        durum = sonuc.get("status", "BILGI")

        if durum in sayilar:
            sayilar[durum] += 1
        else:
            sayilar["BILGI"] += 1

    return sayilar


def genel_yorum_olustur(sayilar):
    if sayilar["HATA"] == 0 and sayilar["UYARI"] == 0:
        return """
Sistem genel olarak sağlıklı görünüyor.
Ana modüller, veritabanı ve arşiv klasörleri çalışır durumda.
"""

    if sayilar["HATA"] == 0 and sayilar["UYARI"] > 0:
        return """
Sistem çalışabilir durumda görünüyor ancak bazı uyarılar var.
Uyarılar genelde eksik dosya, eksik veri veya henüz üretilmemiş rapor klasörlerinden kaynaklanabilir.
"""

    return """
Sistemde hata görüldü.
Özellikle HATA satırlarını kontrol et.
Eksik modül, bozuk import veya veritabanı bağlantı problemi olabilir.
"""


def kategoriye_gore_grupla(sonuclar):
    gruplar = {}

    for sonuc in sonuclar:
        kategori = sonuc.get("category", "Diğer")

        if kategori not in gruplar:
            gruplar[kategori] = []

        gruplar[kategori].append(sonuc)

    return gruplar


def sistem_genel_test_raporu_olustur():
    tum_sonuclar = []

    tum_sonuclar.extend(dosya_kontrollerini_yap())
    tum_sonuclar.extend(modul_kontrollerini_yap())
    tum_sonuclar.extend(veritabani_kontrollerini_yap())
    tum_sonuclar.extend(output_kontrollerini_yap())

    sayilar = sonuc_sayilarini_hesapla(tum_sonuclar)
    gruplar = kategoriye_gore_grupla(tum_sonuclar)

    rapor = f"""
========================================
      KOÇ AI SİSTEM GENEL TEST RAPORU
========================================

Test Tarihi: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

Backend Klasörü:
{backend_klasoru_getir()}

Proje Klasörü:
{proje_klasoru_getir()}

Outputs Klasörü:
{outputs_klasoru_getir()}

========================================
1. GENEL ÖZET
========================================

Toplam Test: {sayilar['TOPLAM']}
Başarılı: {sayilar['OK']}
Uyarı: {sayilar['UYARI']}
Hata: {sayilar['HATA']}
Bilgi: {sayilar['BILGI']}

========================================
2. DETAYLI TEST SONUÇLARI
========================================
"""

    for kategori, sonuclar in gruplar.items():
        rapor += f"""
----------------------------------------
{kategori}
----------------------------------------
"""

        for sonuc in sonuclar:
            rapor += (
                f"{durum_emoji(sonuc['status'])} "
                f"{sonuc['name']} | "
                f"{sonuc['status']} | "
                f"{sonuc['message']}\n"
            )

    rapor += f"""

========================================
3. KOÇ AI GENEL YORUM
========================================

{genel_yorum_olustur(sayilar)}

========================================
4. SONRAKİ ADIM ÖNERİSİ
========================================

Eğer HATA varsa:
- Önce eksik dosya veya import hatasını düzelt.
- Sonra tekrar 54 çalıştır.

Eğer sadece UYARI varsa:
- Sistem büyük ihtimalle çalışır.
- Eksik rapor klasörleri rapor üretince oluşabilir.
- Veri uyarısı varsa 35 ve 37 ile oyuncu/takım verisini kontrol et.

Arşiv tarafını ayrıca kontrol etmek için:
52 - Arşiv kontrol paneli

Tüm indexleri onarmak için:
53 - Gelişmiş arşiv bakım ve tüm indexleri onar
"""

    return rapor