import os
import json
from datetime import datetime

from global_archive_search_service import arsivde_ara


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


def safe_float(value, default=0):
    try:
        if value is None:
            return default

        value = str(value).replace("%", "").strip()

        if value == "":
            return default

        return float(value)
    except:
        return default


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

    for eski, yeni in replacements.items():
        text = text.replace(eski, yeni)

    return text


def dosya_oku(path):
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


def metinde_var_mi(metin, aranan):
    return normalize_text(aranan) in normalize_text(metin)


# ============================================================
# RAPOR ANALİZİ
# ============================================================

def rapor_karar_bilgisi_cikar(rapor_sonucu, oyuncu_adi):
    """
    Arşiv arama sonucundan karar merkezinde kullanılacak kısa bilgiyi çıkarır.
    """

    txt_path = rapor_sonucu.get("txt_path")
    json_path = rapor_sonucu.get("json_path")

    rapor_metni = dosya_oku(txt_path)
    json_data = json_oku(json_path)

    type_key = rapor_sonucu.get("type_key")
    type_name = rapor_sonucu.get("type_name")

    karar = "Bilinmiyor"
    aksiyon = "Bilinmiyor"
    skor = "Bilinmiyor"
    hedef_takim = "Bilinmiyor"
    hedef_taktik = "Bilinmiyor"
    ozet = rapor_sonucu.get("preview", "Bilinmiyor")

    if type_key == "transfer":
        karar = safe_text(
            json_data.get(
                "decision",
                rapordan_satir_degeri_al(rapor_metni, "Karar")
            )
        )

        aksiyon = safe_text(
            json_data.get(
                "action",
                rapordan_satir_degeri_al(rapor_metni, "Aksiyon")
            )
        )

        skor = safe_text(
            json_data.get(
                "general_score",
                rapordan_satir_degeri_al(rapor_metni, "Genel Skor")
            )
        )

        hedef_takim = safe_text(
            json_data.get(
                "target_team",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
            )
        )

        hedef_taktik = safe_text(
            json_data.get(
                "target_tactic",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
            )
        )

    elif type_key == "comparison":
        karar = safe_text(
            json_data.get(
                "decision",
                rapordan_satir_degeri_al(rapor_metni, "Karar")
            )
        )

        skor = safe_text(
            json_data.get(
                "player_1_score",
                "Karşılaştırma raporu"
            )
        )

    elif type_key == "shortlist":
        hedef_takim = safe_text(
            json_data.get(
                "target_team",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
            )
        )

        hedef_taktik = safe_text(
            json_data.get(
                "target_tactic",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
            )
        )

        karar = "Kısa listede geçti"
        aksiyon = "Detaylı transfer raporu üretilebilir"

    elif type_key == "auto_review":
        hedef_takim = safe_text(
            json_data.get(
                "target_team",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Takım")
            )
        )

        hedef_taktik = safe_text(
            json_data.get(
                "target_tactic",
                rapordan_satir_degeri_al(rapor_metni, "Hedef Taktik")
            )
        )

        en_guclu_aday = safe_text(
            json_data.get(
                "best_candidate",
                rapordan_satir_degeri_al(rapor_metni, "En güçlü aday")
            )
        )

        if metinde_var_mi(en_guclu_aday, oyuncu_adi) or metinde_var_mi(oyuncu_adi, en_guclu_aday):
            karar = "Otomatik incelemede en güçlü aday"
            aksiyon = "Öncelikli video scout ve maliyet analizi"
        else:
            karar = "Otomatik aday inceleme raporunda geçti"
            aksiyon = "Alternatif aday olarak incelenebilir"

    return {
        "type_key": type_key,
        "type_name": type_name,
        "title": safe_text(rapor_sonucu.get("title")),
        "created_at": safe_text(rapor_sonucu.get("created_at")),
        "score": safe_text(rapor_sonucu.get("score")),
        "decision": karar,
        "action": aksiyon,
        "general_score": skor,
        "target_team": hedef_takim,
        "target_tactic": hedef_taktik,
        "preview": safe_text(ozet),
        "txt_path": safe_text(txt_path),
        "json_path": safe_text(json_path, "")
    }


def rapor_tip_sayilari_hesapla(raporlar):
    sayilar = {
        "transfer": 0,
        "comparison": 0,
        "shortlist": 0,
        "auto_review": 0
    }

    for rapor in raporlar:
        type_key = rapor.get("type_key")

        if type_key in sayilar:
            sayilar[type_key] += 1

    return sayilar


def transfer_karar_ozeti_hesapla(raporlar):
    transferler = [
        rapor for rapor in raporlar
        if rapor.get("type_key") == "transfer"
    ]

    if len(transferler) == 0:
        return {
            "count": 0,
            "average_score": None,
            "positive_count": 0,
            "watch_count": 0,
            "negative_count": 0
        }

    skorlar = []
    positive_count = 0
    watch_count = 0
    negative_count = 0

    for rapor in transferler:
        skor = safe_float(rapor.get("general_score"), None)

        if skor is not None:
            skorlar.append(skor)

        karar_norm = normalize_text(rapor.get("decision"))
        aksiyon_norm = normalize_text(rapor.get("action"))

        combined = karar_norm + " " + aksiyon_norm

        if "alin" in combined or "transfer" in combined or "oneri" in combined or "öneri" in combined:
            positive_count += 1
        elif "izle" in combined or "takip" in combined:
            watch_count += 1
        elif "alma" in combined or "risk" in combined or "olumsuz" in combined:
            negative_count += 1

    average_score = None

    if len(skorlar) > 0:
        average_score = sum(skorlar) / len(skorlar)

    return {
        "count": len(transferler),
        "average_score": average_score,
        "positive_count": positive_count,
        "watch_count": watch_count,
        "negative_count": negative_count
    }


def genel_karar_uret(raporlar):
    if len(raporlar) == 0:
        return {
            "level": "Veri yok",
            "comment": "Bu oyuncu hakkında arşivde yeterli rapor bulunamadı."
        }

    transfer_ozet = transfer_karar_ozeti_hesapla(raporlar)
    sayilar = rapor_tip_sayilari_hesapla(raporlar)

    average_score = transfer_ozet.get("average_score")

    if average_score is not None:
        if average_score >= 75:
            return {
                "level": "Güçlü aday",
                "comment": "Transfer raporlarındaki ortalama skor yüksek. Oyuncu ciddi aday olarak değerlendirilebilir."
            }

        if average_score >= 60:
            return {
                "level": "İzlenebilir aday",
                "comment": "Transfer raporları oyuncuyu tamamen dışlamıyor. Video scout ve maliyet analizi sonrası karar verilmeli."
            }

        return {
            "level": "Riskli aday",
            "comment": "Transfer raporlarındaki ortalama skor düşük. Oyuncu için dikkatli olunmalı."
        }

    if sayilar["shortlist"] > 0 or sayilar["auto_review"] > 0:
        return {
            "level": "Ön elemeden geçmiş aday",
            "comment": "Oyuncu kısa liste veya otomatik aday inceleme raporlarında geçmiş. Detaylı transfer raporu oluşturulmalı."
        }

    if sayilar["comparison"] > 0:
        return {
            "level": "Karşılaştırmada geçen oyuncu",
            "comment": "Oyuncu karşılaştırma raporlarında yer almış. Net karar için transfer uygunluk raporu oluşturulmalı."
        }

    return {
        "level": "Sınırlı veri",
        "comment": "Oyuncu hakkında arşivde az sayıda rapor var."
    }


# ============================================================
# ANA KARAR MERKEZİ RAPORU
# ============================================================

def oyuncu_karar_merkezi_raporu_olustur(oyuncu_adi, limit=20):
    arama_sonuclari = arsivde_ara(
        oyuncu_adi,
        "hepsi",
        limit
    )

    raporlar = []

    for sonuc in arama_sonuclari:
        raporlar.append(
            rapor_karar_bilgisi_cikar(
                sonuc,
                oyuncu_adi
            )
        )

    sayilar = rapor_tip_sayilari_hesapla(raporlar)
    transfer_ozet = transfer_karar_ozeti_hesapla(raporlar)
    genel_karar = genel_karar_uret(raporlar)

    ortalama_skor_text = "Bilinmiyor"

    if transfer_ozet["average_score"] is not None:
        ortalama_skor_text = round(transfer_ozet["average_score"], 2)

    rapor = f"""
========================================
      KOÇ AI OYUNCU KARAR MERKEZİ
========================================

Oyuncu Araması: {oyuncu_adi}
Bulunan Toplam Rapor: {len(raporlar)}

========================================
1. GENEL KARAR
========================================

Karar Seviyesi: {genel_karar['level']}
Yorum: {genel_karar['comment']}

========================================
2. RAPOR DAĞILIMI
========================================

Transfer Raporu: {sayilar['transfer']}
Oyuncu Karşılaştırma Raporu: {sayilar['comparison']}
Kısa Liste Raporu: {sayilar['shortlist']}
Otomatik Aday İnceleme Raporu: {sayilar['auto_review']}

========================================
3. TRANSFER RAPORU ÖZETİ
========================================

Transfer Raporu Sayısı: {transfer_ozet['count']}
Ortalama Genel Skor: {ortalama_skor_text}
Olumlu / Transfere Yakın Sinyal: {transfer_ozet['positive_count']}
İzleme / Takip Sinyali: {transfer_ozet['watch_count']}
Risk / Olumsuz Sinyal: {transfer_ozet['negative_count']}

========================================
4. BULUNAN RAPORLAR
========================================
"""

    if len(raporlar) == 0:
        rapor += """
Bu oyuncu hakkında arşivde rapor bulunamadı.

Önerilen akış:
1. 35 ile oyuncunun tam adını bul
2. 17 ile transfer uygunluk raporu oluştur
3. 24 ile benzer oyuncuyla karşılaştır
4. 27 veya 39 ile kısa listeye girip girmediğini kontrol et
"""
        return rapor

    for sira, rapor_bilgi in enumerate(raporlar, start=1):
        rapor += f"""
{sira}. {rapor_bilgi['title']}
Rapor Tipi: {rapor_bilgi['type_name']}
Tarih: {rapor_bilgi['created_at']}
Arama Eşleşme Skoru: {rapor_bilgi['score']}

Hedef Takım: {rapor_bilgi['target_team']}
Hedef Taktik: {rapor_bilgi['target_tactic']}
Genel Skor: {rapor_bilgi['general_score']}
Karar: {rapor_bilgi['decision']}
Aksiyon: {rapor_bilgi['action']}

Önizleme:
{rapor_bilgi['preview']}

Dosya:
{rapor_bilgi['txt_path']}

----------------------------------------
"""

    rapor += """
========================================
5. KOÇ AI SONRAKİ ADIM ÖNERİSİ
========================================
"""

    if len(raporlar) == 0:
        rapor += """
Önce bu oyuncu için yeni transfer raporu oluşturulmalı.
"""
    elif transfer_ozet["count"] == 0:
        rapor += """
Bu oyuncu kısa liste veya karşılaştırma raporlarında geçiyor ama detaylı transfer raporu eksik.
Öneri:
17 - Transfer uygunluk raporu oluştur
"""
    elif genel_karar["level"] == "Güçlü aday":
        rapor += """
Oyuncu güçlü aday görünüyor.
Öneri:
- 24 ile alternatif adaylarla karşılaştır
- 41 ile ilk adaylar arasında detaylı incele
- Maliyet / maaş / sakatlık verisi eklendiğinde son karar ver
"""
    elif genel_karar["level"] == "İzlenebilir aday":
        rapor += """
Oyuncu izlenebilir seviyede.
Öneri:
- 24 ile daha güçlü bir alternatifle karşılaştır
- 17 raporunu farklı taktikler için tekrar çalıştır
- Video scout sonrası karar ver
"""
    else:
        rapor += """
Oyuncu için risk veya veri eksikliği var.
Öneri:
- 35 ile veri kalitesini kontrol et
- 24 ile başka adaylarla karşılaştır
- Gerekirse kısa liste havuzunda alternatif ara
"""

    return rapor