from psycopg2 import sql as pgsql
import os
import csv
from db import get_connection


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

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


def outputs_klasoru_getir():
    return os.path.join(
        proje_klasoru_getir(),
        "outputs"
    )


def dosya_var_mi(path):
    try:
        return os.path.exists(path)
    except:
        return False


def klasor_var_mi(path):
    try:
        return os.path.isdir(path)
    except:
        return False


def dosya_sayisi_getir(klasor, uzanti=None):
    if not klasor_var_mi(klasor):
        return 0

    sayi = 0

    try:
        for dosya in os.listdir(klasor):
            dosya_yolu = os.path.join(klasor, dosya)

            if not os.path.isfile(dosya_yolu):
                continue

            if uzanti is None:
                sayi += 1
            else:
                if dosya.lower().endswith(uzanti.lower()):
                    sayi += 1

        return sayi

    except:
        return 0


def index_dosyasi_kontrol_et(index_path, path_column):
    """
    CSV index dosyasında txt_path gibi dosya yolu alanlarının gerçekten var olup olmadığını kontrol eder.
    """

    sonuc = {
        "exists": False,
        "row_count": 0,
        "valid_path_count": 0,
        "broken_path_count": 0,
        "empty_path_count": 0
    }

    if not dosya_var_mi(index_path):
        return sonuc

    sonuc["exists"] = True

    try:
        with open(index_path, "r", encoding="utf-8-sig", newline="") as csvfile:
            reader = csv.DictReader(csvfile)

            for row in reader:
                sonuc["row_count"] += 1

                path_value = row.get(path_column)

                if path_value is None or str(path_value).strip() == "":
                    sonuc["empty_path_count"] += 1
                    continue

                if os.path.exists(path_value):
                    sonuc["valid_path_count"] += 1
                else:
                    sonuc["broken_path_count"] += 1

    except:
        pass

    return sonuc


# ============================================================
# DATABASE KONTROLLERİ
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

    sonuc = cursor.fetchone()

    if sonuc is None:
        return False

    return bool(sonuc[0])


def tablo_satir_sayisi(cursor, tablo_adi):
    if not tablo_var_mi(cursor, tablo_adi):
        return None

    cursor.execute(
        pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(tablo_adi))
    )

    sonuc = cursor.fetchone()

    if sonuc is None:
        return 0

    return safe_int(sonuc[0])


def player_stats_xg_xa_sayisi(cursor):
    if not tablo_var_mi(cursor, "player_stats"):
        return None

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM player_stats
        WHERE COALESCE(xg, 0) > 0
        OR COALESCE(xa, 0) > 0;
        """
    )

    sonuc = cursor.fetchone()

    if sonuc is None:
        return 0

    return safe_int(sonuc[0])


def epl_2024_2025_sayisi(cursor):
    if not tablo_var_mi(cursor, "player_stats"):
        return None

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM player_stats
        WHERE season = '2024/2025'
        AND competition = 'EPL';
        """
    )

    sonuc = cursor.fetchone()

    if sonuc is None:
        return 0

    return safe_int(sonuc[0])


def ornek_oyuncu_kontrol(cursor, oyuncu_adi):
    if not tablo_var_mi(cursor, "players"):
        return None

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM players
        WHERE LOWER(full_name) LIKE LOWER(%s);
        """,
        ("%" + oyuncu_adi + "%",)
    )

    sonuc = cursor.fetchone()

    if sonuc is None:
        return 0

    return safe_int(sonuc[0])


def database_saglik_kontrolu():
    sonuc = {
        "connection_ok": False,
        "players_exists": False,
        "teams_exists": False,
        "player_stats_exists": False,
        "players_count": None,
        "teams_count": None,
        "player_stats_count": None,
        "xg_xa_count": None,
        "epl_2024_2025_count": None,
        "salah_count": None,
        "haaland_count": None,
        "error": None
    }

    try:
        conn = get_connection()
        cursor = conn.cursor()

        sonuc["connection_ok"] = True

        sonuc["players_exists"] = tablo_var_mi(cursor, "players")
        sonuc["teams_exists"] = tablo_var_mi(cursor, "teams")
        sonuc["player_stats_exists"] = tablo_var_mi(cursor, "player_stats")

        sonuc["players_count"] = tablo_satir_sayisi(cursor, "players")
        sonuc["teams_count"] = tablo_satir_sayisi(cursor, "teams")
        sonuc["player_stats_count"] = tablo_satir_sayisi(cursor, "player_stats")

        sonuc["xg_xa_count"] = player_stats_xg_xa_sayisi(cursor)
        sonuc["epl_2024_2025_count"] = epl_2024_2025_sayisi(cursor)

        sonuc["salah_count"] = ornek_oyuncu_kontrol(cursor, "Mohamed Salah")
        sonuc["haaland_count"] = ornek_oyuncu_kontrol(cursor, "Erling Haaland")

        cursor.close()
        conn.close()

        return sonuc

    except Exception as e:
        sonuc["error"] = repr(e)
        return sonuc


# ============================================================
# OUTPUT / RAPOR KONTROLLERİ
# ============================================================

def output_saglik_kontrolu():
    outputs = outputs_klasoru_getir()

    transfer_klasoru = os.path.join(outputs, "transfer_reports")
    comparison_klasoru = os.path.join(outputs, "player_comparisons")
    shortlist_klasoru = os.path.join(outputs, "shortlists")

    transfer_index = os.path.join(
        transfer_klasoru,
        "transfer_report_index.csv"
    )

    comparison_index = os.path.join(
        comparison_klasoru,
        "player_comparison_index.csv"
    )

    shortlist_index = os.path.join(
        shortlist_klasoru,
        "shortlist_report_index.csv"
    )

    return {
        "outputs_path": outputs,
        "outputs_exists": klasor_var_mi(outputs),

        "transfer_folder": transfer_klasoru,
        "transfer_folder_exists": klasor_var_mi(transfer_klasoru),
        "transfer_txt_count": dosya_sayisi_getir(transfer_klasoru, ".txt"),
        "transfer_json_count": dosya_sayisi_getir(transfer_klasoru, ".json"),
        "transfer_latest_exists": dosya_var_mi(
            os.path.join(transfer_klasoru, "latest_transfer_report.txt")
        ),
        "transfer_index": index_dosyasi_kontrol_et(
            transfer_index,
            "txt_path"
        ),

        "comparison_folder": comparison_klasoru,
        "comparison_folder_exists": klasor_var_mi(comparison_klasoru),
        "comparison_txt_count": dosya_sayisi_getir(comparison_klasoru, ".txt"),
        "comparison_json_count": dosya_sayisi_getir(comparison_klasoru, ".json"),
        "comparison_latest_exists": dosya_var_mi(
            os.path.join(comparison_klasoru, "latest_player_comparison.txt")
        ),
        "comparison_index": index_dosyasi_kontrol_et(
            comparison_index,
            "txt_path"
        ),

        "shortlist_folder": shortlist_klasoru,
        "shortlist_folder_exists": klasor_var_mi(shortlist_klasoru),
        "shortlist_txt_count": dosya_sayisi_getir(shortlist_klasoru, ".txt"),
        "shortlist_json_count": dosya_sayisi_getir(shortlist_klasoru, ".json"),
        "shortlist_latest_exists": dosya_var_mi(
            os.path.join(shortlist_klasoru, "latest_shortlist_report.txt")
        ),
        "shortlist_index": index_dosyasi_kontrol_et(
            shortlist_index,
            "txt_path"
        )
    }


# ============================================================
# RAPOR OLUŞTURMA
# ============================================================

def durum_yaz(condition):
    if condition:
        return "✅ OK"
    return "❌ SORUN"


def sayi_durum_yaz(value):
    if value is None:
        return "❌ Yok"

    if safe_int(value) > 0:
        return f"✅ {value}"

    return f"⚠️ {value}"


def index_ozeti_yaz(index_result):
    if not index_result["exists"]:
        return "❌ Index dosyası yok"

    return (
        f"Satır: {index_result['row_count']} | "
        f"Geçerli yol: {index_result['valid_path_count']} | "
        f"Bozuk yol: {index_result['broken_path_count']} | "
        f"Boş yol: {index_result['empty_path_count']}"
    )


def genel_sistem_yorumu(db, out):
    sorunlar = []

    if not db["connection_ok"]:
        sorunlar.append("Veritabanı bağlantısı başarısız.")

    if db["players_count"] is None or db["players_count"] == 0:
        sorunlar.append("Oyuncu tablosu boş veya erişilemiyor.")

    if db["player_stats_count"] is None or db["player_stats_count"] == 0:
        sorunlar.append("Oyuncu istatistikleri yok.")

    if db["xg_xa_count"] is None or db["xg_xa_count"] == 0:
        sorunlar.append("xG/xA verisi yok. Analiz kalitesi düşer.")

    if db["epl_2024_2025_count"] is None or db["epl_2024_2025_count"] == 0:
        sorunlar.append("2024/2025 EPL verisi bulunamadı.")

    if not out["outputs_exists"]:
        sorunlar.append("outputs klasörü yok.")

    if out["transfer_index"]["broken_path_count"] > 0 or out["transfer_index"]["empty_path_count"] > 0:
        sorunlar.append("Transfer rapor index dosyasında bozuk/boş yol var.")

    if out["comparison_index"]["broken_path_count"] > 0 or out["comparison_index"]["empty_path_count"] > 0:
        sorunlar.append("Oyuncu karşılaştırma index dosyasında bozuk/boş yol var.")

    if out["shortlist_index"]["broken_path_count"] > 0 or out["shortlist_index"]["empty_path_count"] > 0:
        sorunlar.append("Kısa liste index dosyasında bozuk/boş yol var.")

    if len(sorunlar) == 0:
        return """
Genel Durum: ✅ Sistem sağlıklı görünüyor.
KOÇ AI veritabanı, rapor klasörleri ve arşiv sistemi kullanılabilir durumda.
"""

    metin = """
Genel Durum: ⚠️ Kontrol edilmesi gereken noktalar var.
"""

    for sorun in sorunlar:
        metin += f"- {sorun}\n"

    return metin


def sistem_saglik_raporu_olustur():
    db = database_saglik_kontrolu()
    out = output_saglik_kontrolu()

    rapor = f"""
========================================
      KOÇ AI SİSTEM SAĞLIK KONTROLÜ
========================================

========================================
1. VERİTABANI DURUMU
========================================

Veritabanı Bağlantısı: {durum_yaz(db['connection_ok'])}

players Tablosu: {durum_yaz(db['players_exists'])}
teams Tablosu: {durum_yaz(db['teams_exists'])}
player_stats Tablosu: {durum_yaz(db['player_stats_exists'])}

Oyuncu Sayısı: {sayi_durum_yaz(db['players_count'])}
Takım Sayısı: {sayi_durum_yaz(db['teams_count'])}
İstatistik Kaydı Sayısı: {sayi_durum_yaz(db['player_stats_count'])}

xG / xA Verisi Olan Kayıt Sayısı: {sayi_durum_yaz(db['xg_xa_count'])}
2024/2025 EPL Kayıt Sayısı: {sayi_durum_yaz(db['epl_2024_2025_count'])}

Örnek Oyuncu Kontrolü:
- Mohamed Salah: {sayi_durum_yaz(db['salah_count'])}
- Erling Haaland: {sayi_durum_yaz(db['haaland_count'])}
"""

    if db["error"] is not None:
        rapor += f"""
Veritabanı Hatası:
{db['error']}
"""

    rapor += f"""

========================================
2. RAPOR KLASÖRLERİ
========================================

Outputs Klasörü:
{out['outputs_path']}
Durum: {durum_yaz(out['outputs_exists'])}

Transfer Raporları:
Klasör: {out['transfer_folder']}
Durum: {durum_yaz(out['transfer_folder_exists'])}
TXT Sayısı: {out['transfer_txt_count']}
JSON Sayısı: {out['transfer_json_count']}
Latest Dosyası: {durum_yaz(out['transfer_latest_exists'])}
Index Durumu: {index_ozeti_yaz(out['transfer_index'])}

Oyuncu Karşılaştırmaları:
Klasör: {out['comparison_folder']}
Durum: {durum_yaz(out['comparison_folder_exists'])}
TXT Sayısı: {out['comparison_txt_count']}
JSON Sayısı: {out['comparison_json_count']}
Latest Dosyası: {durum_yaz(out['comparison_latest_exists'])}
Index Durumu: {index_ozeti_yaz(out['comparison_index'])}

Transfer Kısa Listeleri:
Klasör: {out['shortlist_folder']}
Durum: {durum_yaz(out['shortlist_folder_exists'])}
TXT Sayısı: {out['shortlist_txt_count']}
JSON Sayısı: {out['shortlist_json_count']}
Latest Dosyası: {durum_yaz(out['shortlist_latest_exists'])}
Index Durumu: {index_ozeti_yaz(out['shortlist_index'])}

========================================
3. GENEL YORUM
========================================

{genel_sistem_yorumu(db, out)}
"""

    return rapor