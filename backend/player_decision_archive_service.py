import os
import csv
import json
import shutil
from datetime import datetime

from player_decision_center_service import oyuncu_karar_merkezi_raporu_olustur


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


def dosya_adi_temizle(metin):
    metin = safe_text(metin, "bilinmeyen")

    karakterler = {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "C",
        "Ğ": "G",
        "İ": "I",
        "Ö": "O",
        "Ş": "S",
        "Ü": "U",
        " ": "_",
        "/": "_",
        "\\": "_",
        ":": "_",
        "*": "_",
        "?": "_",
        "\"": "_",
        "<": "_",
        ">": "_",
        "|": "_",
        "\n": "_",
        "\t": "_"
    }

    for eski, yeni in karakterler.items():
        metin = metin.replace(eski, yeni)

    while "__" in metin:
        metin = metin.replace("__", "_")

    metin = metin.strip("_")

    if metin == "":
        metin = "bilinmeyen"

    return metin


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def karar_merkezi_klasoru_getir():
    klasor = os.path.join(
        proje_klasoru_getir(),
        "outputs",
        "player_decision_reports"
    )

    os.makedirs(klasor, exist_ok=True)

    return klasor


def index_yolu_getir():
    return os.path.join(
        karar_merkezi_klasoru_getir(),
        "player_decision_report_index.csv"
    )


def latest_yolu_getir():
    return os.path.join(
        karar_merkezi_klasoru_getir(),
        "latest_player_decision_report.txt"
    )


def tarih_formatla(timestamp):
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except:
        return "Bilinmiyor"


def txt_oku(path):
    if path is None or str(path).strip() == "":
        return None

    if not os.path.exists(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as dosya:
            return dosya.read()
    except:
        return None


def json_oku(path):
    if path is None or str(path).strip() == "":
        return {}

    if not os.path.exists(path):
        return {}

    try:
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


# ============================================================
# RAPOR KAYDETME
# ============================================================

def karar_raporu_id_olustur(oyuncu_adi, tarih):
    return (
        dosya_adi_temizle(oyuncu_adi)
        + "_player_decision_"
        + tarih
    )


def txt_rapor_kaydet(rapor_metni, dosya_yolu):
    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        dosya.write(rapor_metni)


def json_metadata_kaydet(metadata, dosya_yolu):
    with open(dosya_yolu, "w", encoding="utf-8") as dosya:
        json.dump(
            metadata,
            dosya,
            ensure_ascii=False,
            indent=4
        )


def latest_rapor_kopyala(txt_dosya_yolu):
    latest_yolu = latest_yolu_getir()

    shutil.copyfile(
        txt_dosya_yolu,
        latest_yolu
    )

    return latest_yolu


def index_csv_guncelle(metadata):
    index_yolu = index_yolu_getir()

    alanlar = [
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

    dosya_var_mi = os.path.exists(index_yolu)

    with open(index_yolu, "a", encoding="utf-8-sig", newline="") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=alanlar
        )

        if not dosya_var_mi:
            writer.writeheader()

        writer.writerow(
            {
                "created_at": metadata.get("created_at"),
                "decision_report_id": metadata.get("decision_report_id"),
                "player_search": metadata.get("player_search"),
                "decision_level": metadata.get("decision_level"),
                "total_reports": metadata.get("total_reports"),
                "transfer_report_count": metadata.get("transfer_report_count"),
                "comparison_report_count": metadata.get("comparison_report_count"),
                "shortlist_report_count": metadata.get("shortlist_report_count"),
                "auto_review_report_count": metadata.get("auto_review_report_count"),
                "txt_path": metadata.get("txt_path"),
                "json_path": metadata.get("json_path")
            }
        )

    return index_yolu


def metadata_rapordan_uret(rapor_metni, oyuncu_adi, txt_path, json_path, karar_id, created_at):
    return {
        "created_at": created_at,
        "decision_report_id": karar_id,
        "player_search": oyuncu_adi,
        "decision_level": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Karar Seviyesi")
        ),
        "total_reports": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Bulunan Toplam Rapor"),
            "0"
        ),
        "transfer_report_count": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Transfer Raporu"),
            "0"
        ),
        "comparison_report_count": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Oyuncu Karşılaştırma Raporu"),
            "0"
        ),
        "shortlist_report_count": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Kısa Liste Raporu"),
            "0"
        ),
        "auto_review_report_count": safe_text(
            rapordan_satir_degeri_al(rapor_metni, "Otomatik Aday İnceleme Raporu"),
            "0"
        ),
        "txt_path": txt_path,
        "json_path": json_path,
        "format": {
            "txt": True,
            "json": True,
            "pdf_ready": False,
            "word_ready": False
        }
    }


def oyuncu_karar_merkezi_raporunu_kaydet(rapor_metni, oyuncu_adi):
    try:
        klasor = karar_merkezi_klasoru_getir()

        tarih = datetime.now().strftime("%Y%m%d_%H%M%S")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        karar_id = karar_raporu_id_olustur(
            oyuncu_adi,
            tarih
        )

        txt_dosya_yolu = os.path.join(
            klasor,
            karar_id + ".txt"
        )

        json_dosya_yolu = os.path.join(
            klasor,
            karar_id + ".json"
        )

        txt_rapor_kaydet(
            rapor_metni,
            txt_dosya_yolu
        )

        metadata = metadata_rapordan_uret(
            rapor_metni,
            oyuncu_adi,
            txt_dosya_yolu,
            json_dosya_yolu,
            karar_id,
            created_at
        )

        json_metadata_kaydet(
            metadata,
            json_dosya_yolu
        )

        latest_yolu = latest_rapor_kopyala(
            txt_dosya_yolu
        )

        index_yolu = index_csv_guncelle(
            metadata
        )

        print("\nOyuncu karar merkezi raporu dosyaya kaydedildi:")
        print(txt_dosya_yolu)

        print("\nMetadata dosyası oluşturuldu:")
        print(json_dosya_yolu)

        print("\nSon oyuncu karar merkezi raporu kopyası oluşturuldu:")
        print(latest_yolu)

        print("\nIndex dosyası güncellendi:")
        print(index_yolu)

        return txt_dosya_yolu

    except Exception as e:
        print("Oyuncu karar merkezi raporu kaydedilirken hata oluştu:")
        print(repr(e))
        return None


def oyuncu_karar_merkezi_raporu_olustur_ve_kaydet(oyuncu_adi, limit=20):
    rapor = oyuncu_karar_merkezi_raporu_olustur(
        oyuncu_adi,
        limit
    )

    oyuncu_karar_merkezi_raporunu_kaydet(
        rapor,
        oyuncu_adi
    )

    return rapor


# ============================================================
# ARŞİVDEN TOPARLAMA
# ============================================================

def txt_dosyalari_getir():
    klasor = karar_merkezi_klasoru_getir()

    dosyalar = []

    for dosya_adi in os.listdir(klasor):
        if not dosya_adi.lower().endswith(".txt"):
            continue

        if dosya_adi == "latest_player_decision_report.txt":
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


def metadata_uret(txt_path):
    rapor_metni = txt_oku(txt_path)

    if rapor_metni is None:
        return None

    json_path = os.path.splitext(txt_path)[0] + ".json"
    json_data = json_oku(json_path)

    karar_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(
            json_data.get(
                "created_at",
                tarih_formatla(os.path.getmtime(txt_path))
            )
        ),
        "decision_report_id": safe_text(
            json_data.get("decision_report_id", karar_id)
        ),
        "player_search": safe_text(
            json_data.get(
                "player_search",
                rapordan_satir_degeri_al(rapor_metni, "Oyuncu Araması")
            )
        ),
        "decision_level": safe_text(
            json_data.get(
                "decision_level",
                rapordan_satir_degeri_al(rapor_metni, "Karar Seviyesi")
            )
        ),
        "total_reports": safe_text(
            json_data.get(
                "total_reports",
                rapordan_satir_degeri_al(rapor_metni, "Bulunan Toplam Rapor")
            ),
            "0"
        ),
        "transfer_report_count": safe_text(
            json_data.get(
                "transfer_report_count",
                rapordan_satir_degeri_al(rapor_metni, "Transfer Raporu")
            ),
            "0"
        ),
        "comparison_report_count": safe_text(
            json_data.get(
                "comparison_report_count",
                rapordan_satir_degeri_al(rapor_metni, "Oyuncu Karşılaştırma Raporu")
            ),
            "0"
        ),
        "shortlist_report_count": safe_text(
            json_data.get(
                "shortlist_report_count",
                rapordan_satir_degeri_al(rapor_metni, "Kısa Liste Raporu")
            ),
            "0"
        ),
        "auto_review_report_count": safe_text(
            json_data.get(
                "auto_review_report_count",
                rapordan_satir_degeri_al(rapor_metni, "Otomatik Aday İnceleme Raporu")
            ),
            "0"
        ),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def index_yeniden_olustur(raporlar):
    index_yolu = index_yolu_getir()

    alanlar = [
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

    try:
        with open(index_yolu, "w", encoding="utf-8-sig", newline="") as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=alanlar
            )

            writer.writeheader()

            for rapor in reversed(raporlar):
                writer.writerow(
                    {
                        "created_at": rapor.get("created_at"),
                        "decision_report_id": rapor.get("decision_report_id"),
                        "player_search": rapor.get("player_search"),
                        "decision_level": rapor.get("decision_level"),
                        "total_reports": rapor.get("total_reports"),
                        "transfer_report_count": rapor.get("transfer_report_count"),
                        "comparison_report_count": rapor.get("comparison_report_count"),
                        "shortlist_report_count": rapor.get("shortlist_report_count"),
                        "auto_review_report_count": rapor.get("auto_review_report_count"),
                        "txt_path": rapor.get("txt_path"),
                        "json_path": rapor.get("json_path")
                    }
                )

        return index_yolu

    except Exception as e:
        print("Oyuncu karar merkezi index dosyası oluşturulurken hata oluştu:")
        print(repr(e))
        return None


def latest_dosyasi_guncelle(raporlar):
    if len(raporlar) == 0:
        return None

    latest_path = latest_yolu_getir()
    en_son_txt = raporlar[0].get("txt_path")

    if en_son_txt is None or not os.path.exists(en_son_txt):
        return None

    try:
        shutil.copyfile(en_son_txt, latest_path)
        return latest_path
    except:
        return None


# ============================================================
# LİSTELEME / OKUMA
# ============================================================

def oyuncu_karar_merkezi_raporlarini_listele(limit=10):
    txt_dosyalar = txt_dosyalari_getir()
    raporlar = []

    for txt_path in txt_dosyalar:
        metadata = metadata_uret(txt_path)

        if metadata is not None:
            raporlar.append(metadata)

    raporlar = sorted(
        raporlar,
        key=lambda r: os.path.getmtime(r.get("txt_path")),
        reverse=True
    )

    if len(raporlar) > 0:
        index_yeniden_olustur(raporlar)
        latest_dosyasi_guncelle(raporlar)

    return raporlar[:limit]


def oyuncu_karar_merkezi_raporu_oku(dosya_yolu):
    metin = txt_oku(dosya_yolu)

    if metin is None:
        print("Oyuncu karar merkezi raporu okunamadı.")
        print("Dosya yolu:")
        print(dosya_yolu)

    return metin


def son_oyuncu_karar_merkezi_raporunu_oku():
    latest_path = latest_yolu_getir()

    if os.path.exists(latest_path):
        return oyuncu_karar_merkezi_raporu_oku(latest_path)

    raporlar = oyuncu_karar_merkezi_raporlarini_listele(limit=1)

    if len(raporlar) == 0:
        return None

    return oyuncu_karar_merkezi_raporu_oku(
        raporlar[0].get("txt_path")
    )