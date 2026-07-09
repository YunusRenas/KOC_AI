import os
import csv
import json
import shutil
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


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def outputs_klasoru_getir():
    return os.path.join(
        proje_klasoru_getir(),
        "outputs"
    )


def tarih_formatla(timestamp):
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except:
        return "Bilinmiyor"


def txt_oku(path):
    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except:
        return ""


def json_oku(path):
    try:
        if path is None or str(path).strip() == "":
            return {}

        if not os.path.exists(path):
            return {}

        with open(path, "r", encoding="utf-8") as dosya:
            return json.load(dosya)
    except:
        return {}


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


def txt_dosyalari_getir(klasor, latest_file):
    if not os.path.exists(klasor):
        return []

    dosyalar = []

    for dosya_adi in os.listdir(klasor):
        if not dosya_adi.lower().endswith(".txt"):
            continue

        if dosya_adi == latest_file:
            continue

        path = os.path.join(klasor, dosya_adi)

        if os.path.isfile(path):
            dosyalar.append(path)

    dosyalar = sorted(
        dosyalar,
        key=lambda p: os.path.getmtime(p),
        reverse=True
    )

    return dosyalar


def latest_guncelle(raporlar, latest_path):
    if len(raporlar) == 0:
        return False

    en_son_txt = raporlar[0].get("txt_path")

    if en_son_txt is None or not os.path.exists(en_son_txt):
        return False

    try:
        shutil.copyfile(en_son_txt, latest_path)
        return True
    except:
        return False


def index_yaz(index_path, fieldnames, raporlar):
    try:
        os.makedirs(os.path.dirname(index_path), exist_ok=True)

        with open(index_path, "w", encoding="utf-8-sig", newline="") as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=fieldnames
            )

            writer.writeheader()

            # CSV içinde eski -> yeni sıralı dursun diye ters yazıyoruz.
            for rapor in reversed(raporlar):
                row = {}

                for field in fieldnames:
                    row[field] = rapor.get(field, "")

                writer.writerow(row)

        return True

    except Exception as e:
        print("Index yazılırken hata oluştu:")
        print(index_path)
        print(repr(e))
        return False


# ============================================================
# RAPOR TİPİ TANIMLARI
# ============================================================

def rapor_tipleri_getir():
    outputs = outputs_klasoru_getir()

    return [
        {
            "key": "transfer_reports",
            "name": "Transfer Raporları",
            "folder": os.path.join(outputs, "transfer_reports"),
            "latest_file": "latest_transfer_report.txt",
            "index_file": "transfer_report_index.csv",
            "fields": [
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
        },
        {
            "key": "player_comparisons",
            "name": "Oyuncu Karşılaştırmaları",
            "folder": os.path.join(outputs, "player_comparisons"),
            "latest_file": "latest_player_comparison.txt",
            "index_file": "player_comparison_index.csv",
            "fields": [
                "created_at",
                "comparison_id",
                "player_1",
                "player_2",
                "data_season",
                "data_league",
                "player_1_score",
                "player_2_score",
                "decision",
                "txt_path",
                "json_path"
            ]
        },
        {
            "key": "shortlists",
            "name": "Transfer Kısa Listeleri",
            "folder": os.path.join(outputs, "shortlists"),
            "latest_file": "latest_shortlist_report.txt",
            "index_file": "shortlist_report_index.csv",
            "fields": [
                "created_at",
                "shortlist_id",
                "target_team",
                "target_tactic",
                "role_type",
                "data_season",
                "data_league",
                "candidate_count",
                "best_candidate",
                "txt_path",
                "json_path"
            ]
        },
        {
            "key": "auto_candidate_reviews",
            "name": "Otomatik Aday İnceleme Raporları",
            "folder": os.path.join(outputs, "auto_candidate_reviews"),
            "latest_file": "latest_auto_candidate_review.txt",
            "index_file": "auto_candidate_review_index.csv",
            "fields": [
                "created_at",
                "review_id",
                "target_team",
                "target_tactic",
                "recommended_role",
                "data_season",
                "data_league",
                "best_candidate",
                "candidate_count",
                "txt_path",
                "json_path"
            ]
        },
        {
            "key": "player_decision_reports",
            "name": "Oyuncu Karar Merkezi Raporları",
            "folder": os.path.join(outputs, "player_decision_reports"),
            "latest_file": "latest_player_decision_report.txt",
            "index_file": "player_decision_report_index.csv",
            "fields": [
                "created_at",
                "decision_report_id",
                "player_search",
                "decision_level",
                "total_reports",
                "transfer_report_count",
                "comparison_report_count",
                "shortlist_report_count",
                "auto_review_report_count",
                "txt_path",
                "json_path"
            ]
        }
    ]


# ============================================================
# METADATA ÜRETME
# ============================================================

def transfer_metadata_uret(txt_path):
    rapor = txt_oku(txt_path)
    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    report_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(json_data.get("created_at", tarih_formatla(os.path.getmtime(txt_path)))),
        "report_id": safe_text(json_data.get("report_id", report_id)),
        "player_name": safe_text(json_data.get("player_name", rapordan_satir_degeri_al(rapor, "Oyuncu"))),
        "target_team": safe_text(json_data.get("target_team", rapordan_satir_degeri_al(rapor, "Hedef Takım"))),
        "target_tactic": safe_text(json_data.get("target_tactic", rapordan_satir_degeri_al(rapor, "Hedef Taktik"))),
        "data_season": safe_text(json_data.get("data_season", rapordan_satir_degeri_al(rapor, "Veri Sezonu"))),
        "data_league": safe_text(json_data.get("data_league", rapordan_satir_degeri_al(rapor, "Veri Ligi"))),
        "general_score": safe_text(json_data.get("general_score", rapordan_satir_degeri_al(rapor, "Genel Skor"))),
        "decision": safe_text(json_data.get("decision", rapordan_satir_degeri_al(rapor, "Karar"))),
        "action": safe_text(json_data.get("action", rapordan_satir_degeri_al(rapor, "Aksiyon"))),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def comparison_metadata_uret(txt_path):
    rapor = txt_oku(txt_path)
    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    comparison_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(json_data.get("created_at", tarih_formatla(os.path.getmtime(txt_path)))),
        "comparison_id": safe_text(json_data.get("comparison_id", comparison_id)),
        "player_1": safe_text(json_data.get("player_1", rapordan_satir_degeri_al(rapor, "1. Oyuncu"))),
        "player_2": safe_text(json_data.get("player_2", rapordan_satir_degeri_al(rapor, "2. Oyuncu"))),
        "data_season": safe_text(json_data.get("data_season", rapordan_satir_degeri_al(rapor, "Veri Sezonu"))),
        "data_league": safe_text(json_data.get("data_league", rapordan_satir_degeri_al(rapor, "Veri Ligi"))),
        "player_1_score": safe_text(json_data.get("player_1_score", rapordan_satir_degeri_al(rapor, "1. Oyuncu Skoru"))),
        "player_2_score": safe_text(json_data.get("player_2_score", rapordan_satir_degeri_al(rapor, "2. Oyuncu Skoru"))),
        "decision": safe_text(json_data.get("decision", rapordan_satir_degeri_al(rapor, "Karar"))),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def shortlist_metadata_uret(txt_path):
    rapor = txt_oku(txt_path)
    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    shortlist_id = os.path.splitext(os.path.basename(txt_path))[0]

    best_candidate = safe_text(
        json_data.get(
            "best_candidate",
            rapordan_satir_degeri_al(rapor, "1. Oyuncu")
        )
    )

    return {
        "created_at": safe_text(json_data.get("created_at", tarih_formatla(os.path.getmtime(txt_path)))),
        "shortlist_id": safe_text(json_data.get("shortlist_id", shortlist_id)),
        "target_team": safe_text(json_data.get("target_team", rapordan_satir_degeri_al(rapor, "Hedef Takım"))),
        "target_tactic": safe_text(json_data.get("target_tactic", rapordan_satir_degeri_al(rapor, "Hedef Taktik"))),
        "role_type": safe_text(json_data.get("role_type", rapordan_satir_degeri_al(rapor, "Aranan Rol"))),
        "data_season": safe_text(json_data.get("data_season", rapordan_satir_degeri_al(rapor, "Veri Sezonu"))),
        "data_league": safe_text(json_data.get("data_league", rapordan_satir_degeri_al(rapor, "Veri Ligi"))),
        "candidate_count": safe_text(json_data.get("candidate_count", "Bilinmiyor")),
        "best_candidate": best_candidate,
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def auto_review_metadata_uret(txt_path):
    rapor = txt_oku(txt_path)
    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    review_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(json_data.get("created_at", tarih_formatla(os.path.getmtime(txt_path)))),
        "review_id": safe_text(json_data.get("review_id", review_id)),
        "target_team": safe_text(json_data.get("target_team", rapordan_satir_degeri_al(rapor, "Hedef Takım"))),
        "target_tactic": safe_text(json_data.get("target_tactic", rapordan_satir_degeri_al(rapor, "Hedef Taktik"))),
        "recommended_role": safe_text(json_data.get("recommended_role", rapordan_satir_degeri_al(rapor, "Otomatik Belirlenen Rol"))),
        "data_season": safe_text(json_data.get("data_season", "Bilinmiyor")),
        "data_league": safe_text(json_data.get("data_league", "Bilinmiyor")),
        "best_candidate": safe_text(json_data.get("best_candidate", rapordan_satir_degeri_al(rapor, "En güçlü aday"))),
        "candidate_count": safe_text(json_data.get("candidate_count", "Bilinmiyor")),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def player_decision_metadata_uret(txt_path):
    rapor = txt_oku(txt_path)
    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    decision_report_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(json_data.get("created_at", tarih_formatla(os.path.getmtime(txt_path)))),
        "decision_report_id": safe_text(json_data.get("decision_report_id", decision_report_id)),
        "player_search": safe_text(json_data.get("player_search", rapordan_satir_degeri_al(rapor, "Oyuncu Araması"))),
        "decision_level": safe_text(json_data.get("decision_level", rapordan_satir_degeri_al(rapor, "Karar Seviyesi"))),
        "total_reports": safe_text(json_data.get("total_reports", rapordan_satir_degeri_al(rapor, "Bulunan Toplam Rapor")), "0"),
        "transfer_report_count": safe_text(json_data.get("transfer_report_count", rapordan_satir_degeri_al(rapor, "Transfer Raporu")), "0"),
        "comparison_report_count": safe_text(json_data.get("comparison_report_count", rapordan_satir_degeri_al(rapor, "Oyuncu Karşılaştırma Raporu")), "0"),
        "shortlist_report_count": safe_text(json_data.get("shortlist_report_count", rapordan_satir_degeri_al(rapor, "Kısa Liste Raporu")), "0"),
        "auto_review_report_count": safe_text(json_data.get("auto_review_report_count", rapordan_satir_degeri_al(rapor, "Otomatik Aday İnceleme Raporu")), "0"),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def metadata_uret(tip_key, txt_path):
    if tip_key == "transfer_reports":
        return transfer_metadata_uret(txt_path)

    if tip_key == "player_comparisons":
        return comparison_metadata_uret(txt_path)

    if tip_key == "shortlists":
        return shortlist_metadata_uret(txt_path)

    if tip_key == "auto_candidate_reviews":
        return auto_review_metadata_uret(txt_path)

    if tip_key == "player_decision_reports":
        return player_decision_metadata_uret(txt_path)

    return None


# ============================================================
# ANA BAKIM
# ============================================================

def tek_rapor_tipini_onar(tip):
    klasor = tip["folder"]
    latest_path = os.path.join(klasor, tip["latest_file"])
    index_path = os.path.join(klasor, tip["index_file"])

    os.makedirs(klasor, exist_ok=True)

    txt_dosyalar = txt_dosyalari_getir(
        klasor,
        tip["latest_file"]
    )

    raporlar = []

    hata_sayisi = 0

    for txt_path in txt_dosyalar:
        try:
            metadata = metadata_uret(
                tip["key"],
                txt_path
            )

            if metadata is not None:
                raporlar.append(metadata)
        except Exception as e:
            hata_sayisi += 1
            print("Metadata üretme hatası:")
            print(txt_path)
            print(repr(e))

    raporlar = sorted(
        raporlar,
        key=lambda r: os.path.getmtime(r.get("txt_path")),
        reverse=True
    )

    index_ok = index_yaz(
        index_path,
        tip["fields"],
        raporlar
    )

    latest_ok = latest_guncelle(
        raporlar,
        latest_path
    )

    return {
        "name": tip["name"],
        "folder": klasor,
        "txt_count": len(txt_dosyalar),
        "metadata_count": len(raporlar),
        "error_count": hata_sayisi,
        "index_ok": index_ok,
        "index_path": index_path,
        "latest_ok": latest_ok,
        "latest_path": latest_path
    }


def gelismis_arsiv_bakim_ve_onarim_yap():
    tipler = rapor_tipleri_getir()

    sonuclar = []

    for tip in tipler:
        sonuc = tek_rapor_tipini_onar(tip)
        sonuclar.append(sonuc)

    toplam_txt = sum([sonuc["txt_count"] for sonuc in sonuclar])
    toplam_metadata = sum([sonuc["metadata_count"] for sonuc in sonuclar])
    toplam_hata = sum([sonuc["error_count"] for sonuc in sonuclar])

    rapor = f"""
========================================
      KOÇ AI GELİŞMİŞ ARŞİV BAKIM
========================================

Kontrol Edilen Rapor Tipi: {len(sonuclar)}
Toplam TXT Rapor: {toplam_txt}
Toplam Metadata Satırı: {toplam_metadata}
Toplam Hata: {toplam_hata}

========================================
1. RAPOR TİPİ SONUÇLARI
========================================
"""

    for sonuc in sonuclar:
        rapor += f"""
Rapor Tipi: {sonuc['name']}
Klasör:
{sonuc['folder']}

TXT Rapor Sayısı: {sonuc['txt_count']}
Indexe Yazılan Satır: {sonuc['metadata_count']}
Hata Sayısı: {sonuc['error_count']}

Index Onarım: {'Başarılı' if sonuc['index_ok'] else 'Başarısız'}
Index Yolu:
{sonuc['index_path']}

Latest Güncelleme: {'Başarılı' if sonuc['latest_ok'] else 'Yapılamadı / Rapor yok'}
Latest Yolu:
{sonuc['latest_path']}

----------------------------------------
"""

    rapor += """
========================================
2. KOÇ AI YORUMU
========================================
"""

    if toplam_txt == 0:
        rapor += """
Arşivde henüz rapor bulunmuyor.
Önce 17, 24, 27, 41 veya 48 gibi menülerden rapor üret.
"""
    elif toplam_hata == 0:
        rapor += """
Gelişmiş arşiv bakım işlemi başarıyla tamamlandı.
Tüm rapor klasörleri tarandı, index dosyaları yeniden oluşturuldu
ve latest dosyaları güncellendi.
"""
    else:
        rapor += f"""
Bakım tamamlandı ama {toplam_hata} dosyada hata oluştu.
Hata veren dosyalar bozuk, eksik veya okunamıyor olabilir.
"""

    rapor += """
Sonraki kontrol için:
52 - Arşiv kontrol paneli

Arşivde arama için:
45 - Tüm arşiv raporlarında ara
46 - Arşivde ara ve seçilen raporu aç
"""

    return rapor