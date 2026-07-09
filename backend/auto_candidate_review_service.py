import os
import csv
import json
import shutil
from datetime import datetime

from db import get_connection
from auto_shortlist_service import otomatik_rol_belirle
from shortlist_engine import kisa_liste_olustur
from transfer_fit_report_engine import transfer_uygunluk_raporu_olustur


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


def output_klasoru_getir():
    output_klasoru = os.path.join(
        proje_klasoru_getir(),
        "outputs",
        "auto_candidate_reviews"
    )

    os.makedirs(output_klasoru, exist_ok=True)

    return output_klasoru


# ============================================================
# OYUNCU SÖZLÜĞÜ GETİRME
# ============================================================

def oyuncu_sozlugu_getir(oyuncu_adi):
    """
    transfer_uygunluk_raporu_olustur fonksiyonu oyuncu sözlüğü bekliyor.
    Bu yüzden players tablosundan oyuncuyu sözlük olarak getiriyoruz.
    """

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT *
            FROM players
            WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(%s))
            LIMIT 1;
            """,
            (oyuncu_adi,)
        )

        row = cursor.fetchone()

        if row is None:
            cursor.execute(
                """
                SELECT *
                FROM players
                WHERE LOWER(full_name) LIKE LOWER(%s)
                ORDER BY full_name ASC
                LIMIT 1;
                """,
                ("%" + oyuncu_adi + "%",)
            )

            row = cursor.fetchone()

        if row is None:
            cursor.close()
            return None

        column_names = [desc[0] for desc in cursor.description]
        cursor.close()

        oyuncu = dict(zip(column_names, row))

        return oyuncu

    except Exception as e:
        print("Oyuncu sözlüğü alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


# ============================================================
# ÖZET VE YORUM
# ============================================================

def aday_ozet_satiri_olustur(aday, sira):
    return f"""
{sira}. {aday.get('full_name', 'Bilinmiyor')}
Mevcut Takım: {aday.get('team', 'Bilinmiyor')}
Yaş: {aday.get('age', 'Bilinmiyor')}
Mevki: {aday.get('position', 'Bilinmiyor')}
Kısa Liste Skoru: %{aday.get('shortlist_score', 'Bilinmiyor')}
Seviye: {aday.get('shortlist_level', 'Bilinmiyor')}
Rol Profili: {aday.get('role_display', 'Bilinmiyor')}

Temel Veriler:
- Dakika: {int(safe_float(aday.get('minutes')))}
- Gol: {int(safe_float(aday.get('goals')))}
- Asist: {int(safe_float(aday.get('assists')))}
- xG: {round(safe_float(aday.get('xg')), 2)}
- xA: {round(safe_float(aday.get('xa')), 2)}

90 Dakika Verileri:
- Gol/90: {round(safe_float(aday.get('goals_90')), 2)}
- Asist/90: {round(safe_float(aday.get('assists_90')), 2)}
- xG/90: {round(safe_float(aday.get('xg_90')), 2)}
- xA/90: {round(safe_float(aday.get('xa_90')), 2)}
- Gol Katkısı/90: {round(safe_float(aday.get('goal_contribution_90')), 2)}
"""


def genel_kiyas_yorumu_olustur(adaylar):
    if len(adaylar) == 0:
        return "Aday bulunamadığı için kıyas yorumu üretilemedi."

    en_iyi = adaylar[0]

    metin = f"""
En yüksek kısa liste skoruna sahip aday: {en_iyi.get('full_name')}
Skor: %{en_iyi.get('shortlist_score')}
Mevcut Takım: {en_iyi.get('team')}

KOÇ AI Yorumu:
Bu oyuncu kısa liste skorlamasında en üstte yer aldı.
Ancak nihai karar için detaylı transfer raporundaki risk, rol uyumu,
taktik uyum, yaş, sakatlık ve maliyet başlıkları ayrıca incelenmelidir.
"""

    if len(adaylar) >= 2:
        ikinci = adaylar[1]
        fark = safe_float(en_iyi.get("shortlist_score")) - safe_float(ikinci.get("shortlist_score"))

        metin += f"""
İkinci aday: {ikinci.get('full_name')}
İlk aday ile skor farkı: {round(fark, 2)}

"""

        if abs(fark) < 3:
            metin += "İlk iki aday birbirine oldukça yakın. Video scout ve maliyet karşılaştırması belirleyici olabilir.\n"
        elif fark >= 8:
            metin += "İlk aday kısa liste skorunda belirgin şekilde öne çıkıyor.\n"
        else:
            metin += "İlk aday önde olsa da alternatif aday da takip edilmeli.\n"

    return metin


# ============================================================
# ANA RAPOR OLUŞTURMA
# ============================================================

def otomatik_aday_inceleme_raporu_olustur(
    takim_adi,
    hedef_taktik,
    season="2024/2025",
    competition="EPL",
    min_minutes=700,
    shortlist_pool=10,
    review_count=3
):
    """
    Takım ihtiyacını analiz eder, kısa liste oluşturur,
    ilk adayları detaylı transfer raporlarıyla inceler.
    """

    analiz = otomatik_rol_belirle(
        takim_adi,
        season,
        competition,
        min_minutes
    )

    onerilen_rol = analiz.get("recommended_role", "balanced")

    kisa_liste_sonucu = kisa_liste_olustur(
        takim_adi,
        hedef_taktik,
        onerilen_rol,
        season,
        competition,
        min_minutes,
        shortlist_pool
    )

    adaylar = kisa_liste_sonucu.get("candidates", [])

    incelenecek_adaylar = adaylar[:review_count]

    rapor = f"""
========================================
      KOÇ AI OTOMATİK ADAY İNCELEME RAPORU
========================================

Hedef Takım: {takim_adi}
Hedef Taktik: {hedef_taktik}
Veri: {season} - {competition}
Minimum Dakika: {min_minutes}

Otomatik Belirlenen Rol: {onerilen_rol}
Kısa Liste Havuzu: {shortlist_pool}
Detaylı İncelenecek Aday Sayısı: {review_count}
Bulunan Aday Sayısı: {len(adaylar)}

========================================
1. KISA LİSTE ÖZETİ
========================================
"""

    if len(adaylar) == 0:
        rapor += """
Uygun aday bulunamadı.

Deneyebileceğin şeyler:
- Minimum dakikayı düşür
- Sezon veya lig filtresini değiştir
- Takım adını kontrol et
"""
        return {
            "report": rapor,
            "recommended_role": onerilen_rol,
            "best_candidate": None,
            "candidate_count": 0
        }

    for sira, aday in enumerate(incelenecek_adaylar, start=1):
        rapor += aday_ozet_satiri_olustur(aday, sira)
        rapor += "\n----------------------------------------\n"

    rapor += f"""

========================================
2. GENEL KIYAS YORUMU
========================================

{genel_kiyas_yorumu_olustur(incelenecek_adaylar)}

========================================
3. DETAYLI TRANSFER RAPORLARI
========================================
"""

    for sira, aday in enumerate(incelenecek_adaylar, start=1):
        oyuncu_adi = aday.get("full_name")
        oyuncu = oyuncu_sozlugu_getir(oyuncu_adi)

        rapor += f"""

##################################################
ADAY {sira}: {safe_text(oyuncu_adi)}
##################################################

Kısa Liste Skoru: %{aday.get('shortlist_score')}
Seviye: {aday.get('shortlist_level')}
Mevcut Takım: {aday.get('team')}
Rol Profili: {aday.get('role_display')}

"""

        if oyuncu is None:
            rapor += """
Bu aday players tablosunda tekrar bulunamadı.
Detaylı transfer uygunluk raporu oluşturulamadı.
"""
            continue

        try:
            detay_rapor = transfer_uygunluk_raporu_olustur(
                oyuncu,
                takim_adi,
                hedef_taktik,
                season,
                competition
            )

            rapor += detay_rapor

        except Exception as e:
            rapor += """
Detaylı transfer uygunluk raporu oluşturulurken hata oluştu:
"""
            rapor += repr(e)

        rapor += "\n\n"

    en_iyi_aday = incelenecek_adaylar[0]

    rapor += f"""
========================================
4. KOÇ AI SONUÇ
========================================

En güçlü aday: {en_iyi_aday.get('full_name')}
Mevcut Takım: {en_iyi_aday.get('team')}
Kısa Liste Skoru: %{en_iyi_aday.get('shortlist_score')}
Otomatik Rol: {onerilen_rol}

Önerilen sonraki adımlar:
1. Bu oyuncular için video scout yapılmalı.
2. Transfer maliyeti ve maaş beklentisi eklenmeli.
3. Sakatlık geçmişi kontrol edilmeli.
4. Lig adaptasyonu ve ülke adaptasyonu incelenmeli.
5. Son karar için 24. menüde adaylar birbirleriyle karşılaştırılmalı.
"""

    return {
        "report": rapor,
        "recommended_role": onerilen_rol,
        "best_candidate": en_iyi_aday.get("full_name"),
        "candidate_count": len(incelenecek_adaylar)
    }


# ============================================================
# RAPOR KAYDETME
# ============================================================

def auto_review_id_olustur(takim_adi, hedef_taktik, role, season, competition, tarih):
    return (
        dosya_adi_temizle(takim_adi)
        + "_"
        + dosya_adi_temizle(hedef_taktik)
        + "_"
        + dosya_adi_temizle(role)
        + "_"
        + dosya_adi_temizle(season)
        + "_"
        + dosya_adi_temizle(competition)
        + "_"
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


def latest_auto_review_kopyala(txt_dosya_yolu):
    output_klasoru = output_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_auto_candidate_review.txt"
    )

    shutil.copyfile(
        txt_dosya_yolu,
        latest_yolu
    )

    return latest_yolu


def index_csv_guncelle(metadata):
    output_klasoru = output_klasoru_getir()

    index_yolu = os.path.join(
        output_klasoru,
        "auto_candidate_review_index.csv"
    )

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
                "review_id": metadata.get("review_id"),
                "target_team": metadata.get("target_team"),
                "target_tactic": metadata.get("target_tactic"),
                "recommended_role": metadata.get("recommended_role"),
                "data_season": metadata.get("data_season"),
                "data_league": metadata.get("data_league"),
                "best_candidate": metadata.get("best_candidate"),
                "candidate_count": metadata.get("candidate_count"),
                "txt_path": metadata.get("txt_path"),
                "json_path": metadata.get("json_path")
            }
        )

    return index_yolu


def otomatik_aday_inceleme_raporunu_kaydet(
    rapor_metni,
    takim_adi,
    hedef_taktik,
    recommended_role,
    season,
    competition,
    best_candidate=None,
    candidate_count=0
):
    try:
        output_klasoru = output_klasoru_getir()

        tarih = datetime.now().strftime("%Y%m%d_%H%M%S")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        review_id = auto_review_id_olustur(
            takim_adi,
            hedef_taktik,
            recommended_role,
            season,
            competition,
            tarih
        )

        txt_dosya_yolu = os.path.join(
            output_klasoru,
            review_id + ".txt"
        )

        json_dosya_yolu = os.path.join(
            output_klasoru,
            review_id + ".json"
        )

        txt_rapor_kaydet(
            rapor_metni,
            txt_dosya_yolu
        )

        metadata = {
            "created_at": created_at,
            "review_id": review_id,
            "target_team": takim_adi,
            "target_tactic": hedef_taktik,
            "recommended_role": recommended_role,
            "data_season": season,
            "data_league": competition,
            "best_candidate": best_candidate,
            "candidate_count": candidate_count,
            "txt_path": txt_dosya_yolu,
            "json_path": json_dosya_yolu,
            "format": {
                "txt": True,
                "json": True,
                "pdf_ready": False,
                "word_ready": False
            }
        }

        json_metadata_kaydet(
            metadata,
            json_dosya_yolu
        )

        latest_yolu = latest_auto_review_kopyala(
            txt_dosya_yolu
        )

        index_yolu = index_csv_guncelle(
            metadata
        )

        print("\nOtomatik aday inceleme raporu dosyaya kaydedildi:")
        print(txt_dosya_yolu)

        print("\nMetadata dosyası oluşturuldu:")
        print(json_dosya_yolu)

        print("\nSon otomatik aday inceleme kopyası oluşturuldu:")
        print(latest_yolu)

        print("\nIndex dosyası güncellendi:")
        print(index_yolu)

        return txt_dosya_yolu

    except Exception as e:
        print("Otomatik aday inceleme raporu kaydedilirken hata oluştu:")
        print(repr(e))
        return None