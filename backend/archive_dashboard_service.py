import os
from datetime import datetime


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


def format_size(byte_value):
    try:
        byte_value = float(byte_value)

        if byte_value < 1024:
            return f"{round(byte_value, 2)} B"

        kb = byte_value / 1024

        if kb < 1024:
            return f"{round(kb, 2)} KB"

        mb = kb / 1024

        if mb < 1024:
            return f"{round(mb, 2)} MB"

        gb = mb / 1024
        return f"{round(gb, 2)} GB"

    except:
        return "0 B"


def tarih_formatla(timestamp):
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except:
        return "Bilinmiyor"


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def outputs_klasoru_getir():
    return os.path.join(
        proje_klasoru_getir(),
        "outputs"
    )


def dosya_oku(path):
    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except:
        return ""


def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    for satir in str(rapor_metni).splitlines():
        temiz = satir.strip()

        if temiz.startswith(baslik + ":"):
            parcalar = temiz.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


# ============================================================
# RAPOR TİPLERİ
# ============================================================

def rapor_tipleri_getir():
    outputs = outputs_klasoru_getir()

    return [
        {
            "key": "transfer_reports",
            "name": "Transfer Raporları",
            "folder": os.path.join(outputs, "transfer_reports"),
            "latest_file": "latest_transfer_report.txt",
            "index_file": "transfer_report_index.csv"
        },
        {
            "key": "player_comparisons",
            "name": "Oyuncu Karşılaştırmaları",
            "folder": os.path.join(outputs, "player_comparisons"),
            "latest_file": "latest_player_comparison.txt",
            "index_file": "player_comparison_index.csv"
        },
        {
            "key": "shortlists",
            "name": "Transfer Kısa Listeleri",
            "folder": os.path.join(outputs, "shortlists"),
            "latest_file": "latest_shortlist_report.txt",
            "index_file": "shortlist_report_index.csv"
        },
        {
            "key": "auto_candidate_reviews",
            "name": "Otomatik Aday İnceleme Raporları",
            "folder": os.path.join(outputs, "auto_candidate_reviews"),
            "latest_file": "latest_auto_candidate_review.txt",
            "index_file": "auto_candidate_review_index.csv"
        },
        {
            "key": "player_decision_reports",
            "name": "Oyuncu Karar Merkezi Raporları",
            "folder": os.path.join(outputs, "player_decision_reports"),
            "latest_file": "latest_player_decision_report.txt",
            "index_file": "player_decision_report_index.csv"
        }
    ]


# ============================================================
# KLASÖR ANALİZİ
# ============================================================

def klasor_dosya_bilgisi_getir(klasor, latest_file):
    bilgi = {
        "exists": os.path.exists(klasor),
        "txt_count": 0,
        "json_count": 0,
        "csv_count": 0,
        "other_count": 0,
        "total_size": 0,
        "latest_report_path": None,
        "latest_report_date": "Bilinmiyor"
    }

    if not bilgi["exists"]:
        return bilgi

    latest_timestamp = None

    for dosya_adi in os.listdir(klasor):
        path = os.path.join(klasor, dosya_adi)

        if not os.path.isfile(path):
            continue

        try:
            size = os.path.getsize(path)
            bilgi["total_size"] += size
        except:
            pass

        lower_name = dosya_adi.lower()

        if lower_name.endswith(".txt"):
            if dosya_adi != latest_file:
                bilgi["txt_count"] += 1
        elif lower_name.endswith(".json"):
            bilgi["json_count"] += 1
        elif lower_name.endswith(".csv"):
            bilgi["csv_count"] += 1
        else:
            bilgi["other_count"] += 1

        if lower_name.endswith(".txt") and dosya_adi != latest_file:
            try:
                mtime = os.path.getmtime(path)

                if latest_timestamp is None or mtime > latest_timestamp:
                    latest_timestamp = mtime
                    bilgi["latest_report_path"] = path
                    bilgi["latest_report_date"] = tarih_formatla(mtime)
            except:
                pass

    return bilgi


def latest_dosyasi_kontrol_et(klasor, latest_file):
    path = os.path.join(klasor, latest_file)

    return {
        "exists": os.path.exists(path),
        "path": path,
        "date": tarih_formatla(os.path.getmtime(path)) if os.path.exists(path) else "Yok"
    }


def index_dosyasi_kontrol_et(klasor, index_file):
    path = os.path.join(klasor, index_file)

    return {
        "exists": os.path.exists(path),
        "path": path,
        "date": tarih_formatla(os.path.getmtime(path)) if os.path.exists(path) else "Yok"
    }


def rapor_kisa_ozet_uret(path):
    if path is None or not os.path.exists(path):
        return "Son rapor bulunamadı."

    metin = dosya_oku(path)

    basliklar = [
        "Oyuncu",
        "Hedef Takım",
        "Hedef Taktik",
        "Veri",
        "Karar Seviyesi",
        "En güçlü aday",
        "Otomatik Belirlenen Rol",
        "Otomatik Seçilen Rol Tipi"
    ]

    ozet_satirlari = []

    for baslik in basliklar:
        deger = rapordan_satir_degeri_al(metin, baslik)

        if deger is not None:
            ozet_satirlari.append(f"{baslik}: {deger}")

    if len(ozet_satirlari) == 0:
        return "Rapor özeti çıkarılamadı."

    return "\n".join(ozet_satirlari[:5])


# ============================================================
# GENEL DASHBOARD
# ============================================================

def arsiv_dashboard_verisi_getir():
    tipler = rapor_tipleri_getir()

    genel = {
        "folder_count": 0,
        "existing_folder_count": 0,
        "total_txt": 0,
        "total_json": 0,
        "total_csv": 0,
        "total_size": 0,
        "missing_latest_count": 0,
        "missing_index_count": 0,
        "latest_overall_path": None,
        "latest_overall_type": None,
        "latest_overall_date": "Bilinmiyor"
    }

    detaylar = []

    latest_timestamp = None

    for tip in tipler:
        genel["folder_count"] += 1

        klasor_bilgi = klasor_dosya_bilgisi_getir(
            tip["folder"],
            tip["latest_file"]
        )

        latest_bilgi = latest_dosyasi_kontrol_et(
            tip["folder"],
            tip["latest_file"]
        )

        index_bilgi = index_dosyasi_kontrol_et(
            tip["folder"],
            tip["index_file"]
        )

        if klasor_bilgi["exists"]:
            genel["existing_folder_count"] += 1

        if not latest_bilgi["exists"]:
            genel["missing_latest_count"] += 1

        if not index_bilgi["exists"]:
            genel["missing_index_count"] += 1

        genel["total_txt"] += klasor_bilgi["txt_count"]
        genel["total_json"] += klasor_bilgi["json_count"]
        genel["total_csv"] += klasor_bilgi["csv_count"]
        genel["total_size"] += klasor_bilgi["total_size"]

        latest_path = klasor_bilgi["latest_report_path"]

        if latest_path is not None:
            try:
                mtime = os.path.getmtime(latest_path)

                if latest_timestamp is None or mtime > latest_timestamp:
                    latest_timestamp = mtime
                    genel["latest_overall_path"] = latest_path
                    genel["latest_overall_type"] = tip["name"]
                    genel["latest_overall_date"] = tarih_formatla(mtime)
            except:
                pass

        detaylar.append(
            {
                "type_name": tip["name"],
                "folder": tip["folder"],
                "folder_exists": klasor_bilgi["exists"],
                "txt_count": klasor_bilgi["txt_count"],
                "json_count": klasor_bilgi["json_count"],
                "csv_count": klasor_bilgi["csv_count"],
                "other_count": klasor_bilgi["other_count"],
                "total_size": klasor_bilgi["total_size"],
                "latest_report_path": klasor_bilgi["latest_report_path"],
                "latest_report_date": klasor_bilgi["latest_report_date"],
                "latest_file_exists": latest_bilgi["exists"],
                "latest_file_path": latest_bilgi["path"],
                "latest_file_date": latest_bilgi["date"],
                "index_file_exists": index_bilgi["exists"],
                "index_file_path": index_bilgi["path"],
                "index_file_date": index_bilgi["date"]
            }
        )

    return {
        "general": genel,
        "details": detaylar
    }


def arsiv_durum_yorumu_olustur(genel):
    yorumlar = []

    if genel["total_txt"] == 0:
        yorumlar.append("- Henüz arşivde txt rapor görünmüyor.")
    else:
        yorumlar.append("- Arşivde rapor dosyaları mevcut.")

    if genel["missing_latest_count"] > 0:
        yorumlar.append(f"- {genel['missing_latest_count']} rapor tipinde latest dosyası eksik.")
    else:
        yorumlar.append("- Tüm rapor tiplerinde latest dosyası mevcut.")

    if genel["missing_index_count"] > 0:
        yorumlar.append(f"- {genel['missing_index_count']} rapor tipinde index dosyası eksik.")
        yorumlar.append("- Gerekirse 34. arşiv bakım menüsü çalıştırılabilir.")
    else:
        yorumlar.append("- Index dosyaları genel olarak düzenli görünüyor.")

    if genel["latest_overall_path"] is not None:
        yorumlar.append(f"- En son üretilen rapor tipi: {genel['latest_overall_type']}.")

    return "\n".join(yorumlar)


def arsiv_dashboard_raporu_olustur():
    veri = arsiv_dashboard_verisi_getir()

    genel = veri["general"]
    detaylar = veri["details"]

    rapor = f"""
========================================
      KOÇ AI ARŞİV KONTROL PANELİ
========================================

Outputs Klasörü:
{outputs_klasoru_getir()}

========================================
1. GENEL DURUM
========================================

Takip Edilen Rapor Klasörü: {genel['folder_count']}
Mevcut Rapor Klasörü: {genel['existing_folder_count']}

Toplam TXT Rapor: {genel['total_txt']}
Toplam JSON Metadata: {genel['total_json']}
Toplam CSV Index: {genel['total_csv']}

Toplam Arşiv Boyutu: {format_size(genel['total_size'])}

Eksik Latest Dosyası: {genel['missing_latest_count']}
Eksik Index Dosyası: {genel['missing_index_count']}

En Son Rapor Tipi: {safe_text(genel['latest_overall_type'])}
En Son Rapor Tarihi: {genel['latest_overall_date']}
En Son Rapor Dosyası:
{safe_text(genel['latest_overall_path'])}

========================================
2. RAPOR TİPİ DETAYLARI
========================================
"""

    for detay in detaylar:
        rapor += f"""
Rapor Tipi: {detay['type_name']}
Klasör Var mı: {'Evet' if detay['folder_exists'] else 'Hayır'}
Klasör:
{detay['folder']}

TXT Rapor Sayısı: {detay['txt_count']}
JSON Sayısı: {detay['json_count']}
CSV Sayısı: {detay['csv_count']}
Diğer Dosya Sayısı: {detay['other_count']}
Klasör Boyutu: {format_size(detay['total_size'])}

Latest Dosyası Var mı: {'Evet' if detay['latest_file_exists'] else 'Hayır'}
Latest Tarihi: {detay['latest_file_date']}
Latest Yolu:
{detay['latest_file_path']}

Index Dosyası Var mı: {'Evet' if detay['index_file_exists'] else 'Hayır'}
Index Tarihi: {detay['index_file_date']}
Index Yolu:
{detay['index_file_path']}

En Son Normal Rapor Tarihi: {detay['latest_report_date']}
En Son Normal Rapor:
{safe_text(detay['latest_report_path'])}

Kısa Özet:
{rapor_kisa_ozet_uret(detay['latest_report_path'])}

----------------------------------------
"""

    rapor += f"""
========================================
3. KOÇ AI ARŞİV YORUMU
========================================

{arsiv_durum_yorumu_olustur(genel)}

========================================
4. KULLANIM ÖNERİSİ
========================================

Arşivde rapor aramak için:
45 - Tüm arşiv raporlarında ara

Arayıp raporu direkt açmak için:
46 - Arşivde ara ve seçilen raporu aç

Arşiv indexlerini onarmak için:
34 - Arşiv bakım ve index onarım

Oyuncu özel karar raporu için:
48 - Oyuncu karar merkezi raporu oluştur ve kaydet
"""

    return rapor