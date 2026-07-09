import os
import csv
import json
import shutil
from datetime import datetime


# ============================================================
# GENEL YARDIMCI FONKSİYONLAR
# ============================================================

def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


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
    outputs = os.path.join(
        proje_klasoru_getir(),
        "outputs"
    )

    os.makedirs(outputs, exist_ok=True)

    return outputs


def klasor_olustur(path):
    os.makedirs(path, exist_ok=True)
    return path


def dosya_metni_oku(path):
    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except:
        return ""


def json_oku(path):
    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return json.load(dosya)
    except:
        return {}


def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        temiz = satir.strip()

        if temiz.startswith(baslik + ":"):
            parcalar = temiz.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


def txt_dosyalari_getir(klasor, latest_dosya_adi):
    if not os.path.exists(klasor):
        return []

    dosyalar = []

    for dosya_adi in os.listdir(klasor):
        if not dosya_adi.lower().endswith(".txt"):
            continue

        if dosya_adi == latest_dosya_adi:
            continue

        dosya_yolu = os.path.join(klasor, dosya_adi)

        if os.path.isfile(dosya_yolu):
            dosyalar.append(dosya_yolu)

    dosyalar = sorted(
        dosyalar,
        key=lambda p: os.path.getmtime(p),
        reverse=True
    )

    return dosyalar


def latest_dosyasi_olustur(klasor, latest_dosya_adi):
    txt_dosyalar = txt_dosyalari_getir(
        klasor,
        latest_dosya_adi
    )

    if len(txt_dosyalar) == 0:
        return None

    latest_path = os.path.join(
        klasor,
        latest_dosya_adi
    )

    shutil.copyfile(
        txt_dosyalar[0],
        latest_path
    )

    return latest_path


def csv_yaz(index_path, fieldnames, rows):
    with open(index_path, "w", encoding="utf-8-sig", newline="") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for row in reversed(rows):
            temiz_row = {}

            for field in fieldnames:
                temiz_row[field] = row.get(field, "")

            writer.writerow(temiz_row)

    return index_path


def json_path_bul(txt_path):
    json_path = os.path.splitext(txt_path)[0] + ".json"

    if os.path.exists(json_path):
        return json_path

    return ""


# ============================================================
# TRANSFER RAPORLARI INDEX ONARIMI
# ============================================================

def transfer_metadata_uret(txt_path):
    rapor_metni = dosya_metni_oku(txt_path)
    json_path = json_path_bul(txt_path)
    json_data = json_oku(json_path) if json_path != "" else {}

    report_id = os.path.splitext(os.path.basename(txt_path))[0]

    created_at = json_data.get(
        "created_at",
        tarih_formatla(os.path.getmtime(txt_path))
    )

    player_name = json_data.get(
        "player_name",
        rapordan_satir_degeri_al(rapor_metni, "Oyuncu")
    )

    target_team = json_data.get(
        "target_team",
        rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
    )

    target_tactic = json_data.get(
        "target_tactic",
        rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
    )

    data_season = json_data.get(
        "data_season",
        rapordan_satir_degeri_al(rapor_metni, "Veri Sezonu")
    )

    data_league = json_data.get(
        "data_league",
        rapordan_satir_degeri_al(rapor_metni, "Veri Ligi")
    )

    general_score = json_data.get(
        "general_score",
        rapordan_satir_degeri_al(rapor_metni, "Genel Transfer Uygunluk Skoru")
    )

    decision = json_data.get(
        "decision",
        rapordan_satir_degeri_al(rapor_metni, "KOÇ AI Kararı")
    )

    action = json_data.get(
        "action",
        rapordan_satir_degeri_al(rapor_metni, "- Aksiyon")
    )

    return {
        "created_at": safe_text(created_at),
        "report_id": safe_text(json_data.get("report_id", report_id)),
        "player_name": safe_text(player_name),
        "target_team": safe_text(target_team),
        "target_tactic": safe_text(target_tactic),
        "data_season": safe_text(data_season),
        "data_league": safe_text(data_league),
        "general_score": safe_text(general_score),
        "decision": safe_text(decision),
        "action": safe_text(action),
        "txt_path": txt_path,
        "json_path": json_path
    }


def transfer_index_onar():
    outputs = outputs_klasoru_getir()

    klasor = klasor_olustur(
        os.path.join(outputs, "transfer_reports")
    )

    txt_dosyalar = txt_dosyalari_getir(
        klasor,
        "latest_transfer_report.txt"
    )

    rows = []

    for txt_path in txt_dosyalar:
        rows.append(
            transfer_metadata_uret(txt_path)
        )

    index_path = os.path.join(
        klasor,
        "transfer_report_index.csv"
    )

    fieldnames = [
        "created_at",
        "report_id",
        "player_name",
        "target_team",
        "target_tactic",
        "data_season",
        "data_league",
        "general_score",
        "decision",
        "action",
        "txt_path",
        "json_path"
    ]

    csv_yaz(
        index_path,
        fieldnames,
        rows
    )

    latest_path = latest_dosyasi_olustur(
        klasor,
        "latest_transfer_report.txt"
    )

    return {
        "folder": klasor,
        "index_path": index_path,
        "latest_path": latest_path,
        "txt_count": len(txt_dosyalar),
        "row_count": len(rows)
    }


# ============================================================
# OYUNCU KARŞILAŞTIRMA INDEX ONARIMI
# ============================================================

def comparison_metadata_uret(txt_path):
    rapor_metni = dosya_metni_oku(txt_path)
    json_path = json_path_bul(txt_path)
    json_data = json_oku(json_path) if json_path != "" else {}

    comparison_id = os.path.splitext(os.path.basename(txt_path))[0]

    player_1 = json_data.get(
        "player_1",
        rapordan_satir_degeri_al(rapor_metni, "1. Oyuncu")
    )

    player_2 = json_data.get(
        "player_2",
        rapordan_satir_degeri_al(rapor_metni, "2. Oyuncu")
    )

    data_season = json_data.get(
        "data_season",
        "Bilinmiyor"
    )

    data_league = json_data.get(
        "data_league",
        "Bilinmiyor"
    )

    player_1_score = json_data.get(
        "player_1_score",
        rapordan_satir_degeri_al(rapor_metni, safe_text(player_1) + " Hücum Skoru")
    )

    player_2_score = json_data.get(
        "player_2_score",
        rapordan_satir_degeri_al(rapor_metni, safe_text(player_2) + " Hücum Skoru")
    )

    decision_summary = json_data.get(
        "decision_summary",
        rapordan_satir_degeri_al(rapor_metni, "Karar Özeti")
    )

    return {
        "created_at": safe_text(
            json_data.get(
                "created_at",
                tarih_formatla(os.path.getmtime(txt_path))
            )
        ),
        "comparison_id": safe_text(
            json_data.get("comparison_id", comparison_id)
        ),
        "player_1": safe_text(player_1),
        "player_2": safe_text(player_2),
        "data_season": safe_text(data_season),
        "data_league": safe_text(data_league),
        "player_1_score": safe_text(player_1_score),
        "player_2_score": safe_text(player_2_score),
        "decision_summary": safe_text(decision_summary),
        "txt_path": txt_path,
        "json_path": json_path
    }


def comparison_index_onar():
    outputs = outputs_klasoru_getir()

    klasor = klasor_olustur(
        os.path.join(outputs, "player_comparisons")
    )

    txt_dosyalar = txt_dosyalari_getir(
        klasor,
        "latest_player_comparison.txt"
    )

    rows = []

    for txt_path in txt_dosyalar:
        rows.append(
            comparison_metadata_uret(txt_path)
        )

    index_path = os.path.join(
        klasor,
        "player_comparison_index.csv"
    )

    fieldnames = [
        "created_at",
        "comparison_id",
        "player_1",
        "player_2",
        "data_season",
        "data_league",
        "player_1_score",
        "player_2_score",
        "decision_summary",
        "txt_path",
        "json_path"
    ]

    csv_yaz(
        index_path,
        fieldnames,
        rows
    )

    latest_path = latest_dosyasi_olustur(
        klasor,
        "latest_player_comparison.txt"
    )

    return {
        "folder": klasor,
        "index_path": index_path,
        "latest_path": latest_path,
        "txt_count": len(txt_dosyalar),
        "row_count": len(rows)
    }


# ============================================================
# KISA LİSTE INDEX ONARIMI
# ============================================================

def shortlist_metadata_uret(txt_path):
    rapor_metni = dosya_metni_oku(txt_path)
    json_path = json_path_bul(txt_path)
    json_data = json_oku(json_path) if json_path != "" else {}

    shortlist_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(
            json_data.get(
                "created_at",
                tarih_formatla(os.path.getmtime(txt_path))
            )
        ),
        "shortlist_id": safe_text(
            json_data.get("shortlist_id", shortlist_id)
        ),
        "target_team": safe_text(
            json_data.get(
                "target_team",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
            )
        ),
        "target_tactic": safe_text(
            json_data.get(
                "target_tactic",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
            )
        ),
        "role_type": safe_text(
            json_data.get(
                "role_type",
                rapordan_satir_degeri_al(rapor_metni, "Aranan Rol")
            )
        ),
        "data_season": safe_text(
            json_data.get(
                "data_season",
                rapordan_satir_degeri_al(rapor_metni, "Veri Sezonu")
            )
        ),
        "data_league": safe_text(
            json_data.get(
                "data_league",
                rapordan_satir_degeri_al(rapor_metni, "Veri Ligi")
            )
        ),
        "best_candidate": safe_text(
            json_data.get(
                "best_candidate",
                rapordan_satir_degeri_al(rapor_metni, "En yüksek skorlu aday")
            )
        ),
        "best_score": safe_text(
            json_data.get(
                "best_score",
                rapordan_satir_degeri_al(rapor_metni, "Skor")
            )
        ),
        "txt_path": txt_path,
        "json_path": json_path
    }


def shortlist_index_onar():
    outputs = outputs_klasoru_getir()

    klasor = klasor_olustur(
        os.path.join(outputs, "shortlists")
    )

    txt_dosyalar = txt_dosyalari_getir(
        klasor,
        "latest_shortlist_report.txt"
    )

    rows = []

    for txt_path in txt_dosyalar:
        rows.append(
            shortlist_metadata_uret(txt_path)
        )

    index_path = os.path.join(
        klasor,
        "shortlist_report_index.csv"
    )

    fieldnames = [
        "created_at",
        "shortlist_id",
        "target_team",
        "target_tactic",
        "role_type",
        "data_season",
        "data_league",
        "best_candidate",
        "best_score",
        "txt_path",
        "json_path"
    ]

    csv_yaz(
        index_path,
        fieldnames,
        rows
    )

    latest_path = latest_dosyasi_olustur(
        klasor,
        "latest_shortlist_report.txt"
    )

    return {
        "folder": klasor,
        "index_path": index_path,
        "latest_path": latest_path,
        "txt_count": len(txt_dosyalar),
        "row_count": len(rows)
    }


# ============================================================
# ANA BAKIM RAPORU
# ============================================================

def arsiv_bakim_ve_onarim_yap():
    transfer = transfer_index_onar()
    comparison = comparison_index_onar()
    shortlist = shortlist_index_onar()

    rapor = f"""
========================================
      KOÇ AI ARŞİV BAKIM VE ONARIM
========================================

========================================
1. TRANSFER RAPORLARI
========================================
Klasör:
{transfer['folder']}

Bulunan TXT Rapor Sayısı: {transfer['txt_count']}
Yazılan Index Satır Sayısı: {transfer['row_count']}
Index Dosyası:
{transfer['index_path']}

Latest Dosyası:
{safe_text(transfer['latest_path'], 'Oluşturulamadı')}

========================================
2. OYUNCU KARŞILAŞTIRMALARI
========================================
Klasör:
{comparison['folder']}

Bulunan TXT Rapor Sayısı: {comparison['txt_count']}
Yazılan Index Satır Sayısı: {comparison['row_count']}
Index Dosyası:
{comparison['index_path']}

Latest Dosyası:
{safe_text(comparison['latest_path'], 'Oluşturulamadı')}

========================================
3. TRANSFER KISA LİSTELERİ
========================================
Klasör:
{shortlist['folder']}

Bulunan TXT Rapor Sayısı: {shortlist['txt_count']}
Yazılan Index Satır Sayısı: {shortlist['row_count']}
Index Dosyası:
{shortlist['index_path']}

Latest Dosyası:
{safe_text(shortlist['latest_path'], 'Oluşturulamadı')}

========================================
4. SONUÇ
========================================

Arşiv bakım işlemi tamamlandı.

Bundan sonra şu menüler daha sağlıklı çalışmalıdır:

30 - Kayıtlı transfer raporu seçerek görüntüle
31 - Kayıtlı oyuncu karşılaştırması seçerek görüntüle
32 - Kayıtlı kısa liste raporu seçerek görüntüle
33 - Sistem sağlık kontrolü
"""

    return rapor