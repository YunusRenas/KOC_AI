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


def auto_review_klasoru_getir():
    klasor = os.path.join(
        proje_klasoru_getir(),
        "outputs",
        "auto_candidate_reviews"
    )

    os.makedirs(klasor, exist_ok=True)

    return klasor


def index_yolu_getir():
    return os.path.join(
        auto_review_klasoru_getir(),
        "auto_candidate_review_index.csv"
    )


def latest_yolu_getir():
    return os.path.join(
        auto_review_klasoru_getir(),
        "latest_auto_candidate_review.txt"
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

    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        temiz = satir.strip()

        if temiz.startswith(baslik + ":"):
            parcalar = temiz.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


# ============================================================
# TXT / JSON DOSYALARINDAN KURTARMA
# ============================================================

def txt_dosyalari_getir():
    klasor = auto_review_klasoru_getir()

    dosyalar = []

    for dosya_adi in os.listdir(klasor):
        if not dosya_adi.lower().endswith(".txt"):
            continue

        if dosya_adi == "latest_auto_candidate_review.txt":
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

    review_id = os.path.splitext(os.path.basename(txt_path))[0]

    return {
        "created_at": safe_text(
            json_data.get(
                "created_at",
                tarih_formatla(os.path.getmtime(txt_path))
            )
        ),
        "review_id": safe_text(
            json_data.get("review_id", review_id)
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
        "recommended_role": safe_text(
            json_data.get(
                "recommended_role",
                rapordan_satir_degeri_al(rapor_metni, "Otomatik Belirlenen Rol")
            )
        ),
        "data_season": safe_text(
            json_data.get(
                "data_season",
                "Bilinmiyor"
            )
        ),
        "data_league": safe_text(
            json_data.get(
                "data_league",
                "Bilinmiyor"
            )
        ),
        "best_candidate": safe_text(
            json_data.get(
                "best_candidate",
                rapordan_satir_degeri_al(rapor_metni, "En güçlü aday")
            )
        ),
        "candidate_count": safe_text(
            json_data.get(
                "candidate_count",
                "Bilinmiyor"
            )
        ),
        "txt_path": txt_path,
        "json_path": json_path if os.path.exists(json_path) else ""
    }


def index_yeniden_olustur(raporlar):
    index_yolu = index_yolu_getir()

    alanlar = [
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
                        "review_id": rapor.get("review_id"),
                        "target_team": rapor.get("target_team"),
                        "target_tactic": rapor.get("target_tactic"),
                        "recommended_role": rapor.get("recommended_role"),
                        "data_season": rapor.get("data_season"),
                        "data_league": rapor.get("data_league"),
                        "best_candidate": rapor.get("best_candidate"),
                        "candidate_count": rapor.get("candidate_count"),
                        "txt_path": rapor.get("txt_path"),
                        "json_path": rapor.get("json_path")
                    }
                )

        return index_yolu

    except Exception as e:
        print("Otomatik aday inceleme index dosyası oluşturulurken hata oluştu:")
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

def auto_review_raporlarini_listele(limit=10):
    """
    Otomatik aday inceleme raporlarını listeler.
    Index bozuksa txt/json dosyalarından kendini toparlar.
    """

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


def auto_review_raporu_oku(dosya_yolu):
    metin = txt_oku(dosya_yolu)

    if metin is None:
        print("Otomatik aday inceleme raporu okunamadı.")
        print("Dosya yolu:")
        print(dosya_yolu)

    return metin


def son_auto_review_raporunu_oku():
    latest_path = latest_yolu_getir()

    if os.path.exists(latest_path):
        return auto_review_raporu_oku(latest_path)

    raporlar = auto_review_raporlarini_listele(limit=1)

    if len(raporlar) == 0:
        return None

    return auto_review_raporu_oku(
        raporlar[0].get("txt_path")
    )