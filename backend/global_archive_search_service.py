import os
import json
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


def normalize_text(text):
    text = safe_text(text, "").lower().strip()

    replacements = {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "İ": "i",
        "I": "i",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u"
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text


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


def json_path_bul(txt_path):
    json_path = os.path.splitext(txt_path)[0] + ".json"

    if os.path.exists(json_path):
        return json_path

    return ""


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
# RAPOR TİPLERİ
# ============================================================

def rapor_tipleri_getir():
    outputs = outputs_klasoru_getir()

    return [
        {
            "type_key": "transfer",
            "display_name": "Transfer Raporu",
            "folder": os.path.join(outputs, "transfer_reports"),
            "latest_name": "latest_transfer_report.txt"
        },
        {
            "type_key": "comparison",
            "display_name": "Oyuncu Karşılaştırma",
            "folder": os.path.join(outputs, "player_comparisons"),
            "latest_name": "latest_player_comparison.txt"
        },
        {
            "type_key": "shortlist",
            "display_name": "Transfer Kısa Liste",
            "folder": os.path.join(outputs, "shortlists"),
            "latest_name": "latest_shortlist_report.txt"
        },
        {
            "type_key": "auto_review",
            "display_name": "Otomatik Aday İnceleme",
            "folder": os.path.join(outputs, "auto_candidate_reviews"),
            "latest_name": "latest_auto_candidate_review.txt"
        },
        {
            "type_key": "player_decision",
            "display_name": "Oyuncu Karar Merkezi",
            "folder": os.path.join(outputs, "player_decision_reports"),
            "latest_name": "latest_player_decision_report.txt"
        }
    ]


def rapor_tipi_filtrele(rapor_tipi):
    rapor_tipi = normalize_text(rapor_tipi)

    if rapor_tipi in ["", "all", "hepsi", "tum", "tüm"]:
        return None

    aliases = {
        "transfer": "transfer",
        "transfer raporu": "transfer",

        "comparison": "comparison",
        "karsilastirma": "comparison",
        "karşılaştırma": "comparison",
        "oyuncu karsilastirma": "comparison",
        "oyuncu karşılaştırma": "comparison",

        "shortlist": "shortlist",
        "kisa liste": "shortlist",
        "kısa liste": "shortlist",

        "auto": "auto_review",
        "auto review": "auto_review",
        "otomatik": "auto_review",
        "otomatik aday": "auto_review",
        "aday inceleme": "auto_review",
        "auto_review": "auto_review",

        "decision": "player_decision",
        "player decision": "player_decision",
        "player_decision": "player_decision",
        "karar": "player_decision",
        "oyuncu karar": "player_decision",
        "karar merkezi": "player_decision",
        "oyuncu karar merkezi": "player_decision"
    }

    if rapor_tipi in aliases:
        return aliases[rapor_tipi]

    return rapor_tipi


# ============================================================
# DOSYA TARAMA
# ============================================================

def tum_txt_raporlarini_getir(rapor_tipi=None):
    tipler = rapor_tipleri_getir()
    filtre = rapor_tipi_filtrele(rapor_tipi)

    raporlar = []

    for tip in tipler:
        if filtre is not None and tip["type_key"] != filtre:
            continue

        klasor = tip["folder"]

        if not os.path.exists(klasor):
            continue

        for dosya_adi in os.listdir(klasor):
            if not dosya_adi.lower().endswith(".txt"):
                continue

            if dosya_adi == tip["latest_name"]:
                continue

            txt_path = os.path.join(klasor, dosya_adi)

            if not os.path.isfile(txt_path):
                continue

            json_path = json_path_bul(txt_path)
            json_data = json_oku(json_path) if json_path != "" else {}

            raporlar.append(
                {
                    "type_key": tip["type_key"],
                    "type_name": tip["display_name"],
                    "txt_path": txt_path,
                    "json_path": json_path,
                    "file_name": dosya_adi,
                    "created_at": safe_text(
                        json_data.get(
                            "created_at",
                            tarih_formatla(os.path.getmtime(txt_path))
                        )
                    )
                }
            )

    raporlar = sorted(
        raporlar,
        key=lambda r: os.path.getmtime(r["txt_path"]),
        reverse=True
    )

    return raporlar


# ============================================================
# ARAMA
# ============================================================

def eslesme_skoru_hesapla(arama, rapor_metni, dosya_adi, json_data):
    arama_norm = normalize_text(arama)
    metin_norm = normalize_text(rapor_metni)
    dosya_norm = normalize_text(dosya_adi)
    json_norm = normalize_text(json.dumps(json_data, ensure_ascii=False))

    skor = 0

    if arama_norm == "":
        return 0

    if arama_norm in dosya_norm:
        skor += 25

    if arama_norm in json_norm:
        skor += 20

    if arama_norm in metin_norm:
        skor += 40

    tekrar_sayisi = metin_norm.count(arama_norm)

    if tekrar_sayisi > 0:
        skor += min(tekrar_sayisi * 3, 30)

    return skor


def onizleme_olustur(rapor_metni, arama, max_uzunluk=350):
    arama_norm = normalize_text(arama)
    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        if arama_norm in normalize_text(satir):
            temiz = satir.strip()

            if len(temiz) > max_uzunluk:
                return temiz[:max_uzunluk] + "..."

            return temiz

    temiz_metin = " ".join(str(rapor_metni).split())

    if len(temiz_metin) > max_uzunluk:
        return temiz_metin[:max_uzunluk] + "..."

    return temiz_metin


def baslik_bilgisi_uret(type_key, rapor_metni, json_data):
    if type_key == "transfer":
        oyuncu = json_data.get(
            "player_name",
            rapordan_satir_degeri_al(rapor_metni, "Oyuncu")
        )

        hedef_takim = json_data.get(
            "target_team",
            rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
        )

        return f"{safe_text(oyuncu)} → {safe_text(hedef_takim)}"

    if type_key == "comparison":
        player_1 = json_data.get(
            "player_1",
            rapordan_satir_degeri_al(rapor_metni, "1. Oyuncu")
        )

        player_2 = json_data.get(
            "player_2",
            rapordan_satir_degeri_al(rapor_metni, "2. Oyuncu")
        )

        return f"{safe_text(player_1)} vs {safe_text(player_2)}"

    if type_key == "shortlist":
        hedef_takim = json_data.get(
            "target_team",
            rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
        )

        rol = json_data.get(
            "role_type",
            rapordan_satir_degeri_al(rapor_metni, "Aranan Rol")
        )

        return f"{safe_text(hedef_takim)} | {safe_text(rol)}"

    if type_key == "auto_review":
        hedef_takim = json_data.get(
            "target_team",
            rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
        )

        aday = json_data.get(
            "best_candidate",
            rapordan_satir_degeri_al(rapor_metni, "En güçlü aday")
        )

        return f"{safe_text(hedef_takim)} | En güçlü aday: {safe_text(aday)}"

    if type_key == "player_decision":
        oyuncu_arama = json_data.get(
            "player_search",
            rapordan_satir_degeri_al(rapor_metni, "Oyuncu Araması")
        )

        karar_seviyesi = json_data.get(
            "decision_level",
            rapordan_satir_degeri_al(rapor_metni, "Karar Seviyesi")
        )

        return f"{safe_text(oyuncu_arama)} | Karar: {safe_text(karar_seviyesi)}"

    return "Bilinmiyor"


def arsivde_ara(arama_metni, rapor_tipi=None, limit=10):
    arama_metni = safe_text(arama_metni, "")

    if arama_metni == "":
        return []

    raporlar = tum_txt_raporlarini_getir(rapor_tipi)

    sonuclar = []

    for rapor in raporlar:
        rapor_metni = txt_oku(rapor["txt_path"])
        json_data = json_oku(rapor["json_path"]) if rapor["json_path"] != "" else {}

        skor = eslesme_skoru_hesapla(
            arama_metni,
            rapor_metni,
            rapor["file_name"],
            json_data
        )

        if skor <= 0:
            continue

        sonuclar.append(
            {
                "score": skor,
                "type_key": rapor["type_key"],
                "type_name": rapor["type_name"],
                "title": baslik_bilgisi_uret(
                    rapor["type_key"],
                    rapor_metni,
                    json_data
                ),
                "created_at": rapor["created_at"],
                "file_name": rapor["file_name"],
                "txt_path": rapor["txt_path"],
                "json_path": rapor["json_path"],
                "preview": onizleme_olustur(
                    rapor_metni,
                    arama_metni
                )
            }
        )

    sonuclar = sorted(
        sonuclar,
        key=lambda x: x["score"],
        reverse=True
    )

    return sonuclar[:limit]


# ============================================================
# RAPOR
# ============================================================

def arsiv_arama_raporu_olustur(arama_metni, rapor_tipi=None, limit=10):
    sonuclar = arsivde_ara(
        arama_metni,
        rapor_tipi,
        limit
    )

    tip_text = safe_text(rapor_tipi, "hepsi")

    rapor = f"""
========================================
      KOÇ AI GENEL ARŞİV ARAMA
========================================

Arama Metni: {arama_metni}
Rapor Tipi Filtresi: {tip_text}
Bulunan Sonuç Sayısı: {len(sonuclar)}

========================================
1. ARAMA SONUÇLARI
========================================
"""

    if len(sonuclar) == 0:
        rapor += """
Sonuç bulunamadı.

Deneyebileceğin şeyler:
- Oyuncu soyadı yaz: salah, haaland, palmer
- Takım adı yaz: liverpool, arsenal, city
- Taktik yaz: gegenpress, possession
- Rapor tipi filtresini boş bırak
"""
        return rapor

    for sira, sonuc in enumerate(sonuclar, start=1):
        rapor += f"""
{sira}. {sonuc['title']}
Rapor Tipi: {sonuc['type_name']}
Tarih: {sonuc['created_at']}
Eşleşme Skoru: {sonuc['score']}
Dosya: {sonuc['txt_path']}

Önizleme:
{sonuc['preview']}

----------------------------------------
"""

    rapor += """
========================================
2. KULLANIM
========================================

Bu arama sonucu sana hangi raporun nerede olduğunu gösterir.

Raporu açmak için:
- Transfer raporuysa: 30
- Oyuncu karşılaştırmasıysa: 31
- Kısa listeyse: 32
- Otomatik aday incelemeyse: 44
- Oyuncu karar merkezi raporuysa: 51

Daha kolay açmak için:
46 - Arşivde ara ve seçilen raporu aç
"""

    return rapor