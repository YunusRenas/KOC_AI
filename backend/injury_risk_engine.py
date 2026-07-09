from datetime import datetime, date

from db import get_connection


# ============================================================
# KOÇ AI - SAKATLIK RİSKİ MOTORU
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
        return float(value)
    except:
        return default


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def clamp(value, min_value=0, max_value=100):
    value = safe_float(value)

    if value < min_value:
        return min_value

    if value > max_value:
        return max_value

    return value


def normalize_text(text):
    text = safe_text(text, "").lower()

    replacements = {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "â": "a",
        "î": "i",
        "û": "u"
    }

    for old, new in replacements.items():
        text = text.replace(old, new)

    return text


def bugun_getir():
    return date.today()


def tarih_to_date(value):
    if value is None:
        return None

    if isinstance(value, date):
        return value

    value = safe_text(value, "")

    if value == "":
        return None

    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except:
        return None


def gun_farki_hesapla(start_date, end_date):
    start_date = tarih_to_date(start_date)
    end_date = tarih_to_date(end_date)

    if start_date is None or end_date is None:
        return 0

    try:
        fark = (end_date - start_date).days

        if fark < 0:
            return 0

        return fark
    except:
        return 0


# ============================================================
# DB YARDIMCILARI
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


def oyuncu_bul(cursor, player_name):
    cursor.execute(
        """
        SELECT id, full_name
        FROM players
        WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(%s))
        LIMIT 1;
        """,
        (player_name,)
    )

    row = cursor.fetchone()

    if row is not None:
        return {
            "id": row[0],
            "full_name": row[1]
        }

    cursor.execute(
        """
        SELECT id, full_name
        FROM players
        WHERE LOWER(full_name) LIKE LOWER(%s)
        ORDER BY full_name ASC
        LIMIT 1;
        """,
        ("%" + player_name + "%",)
    )

    row = cursor.fetchone()

    if row is not None:
        return {
            "id": row[0],
            "full_name": row[1]
        }

    return None


def injury_risk_assessment_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_injury_risk_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            risk_score NUMERIC(6, 2),
            risk_level VARCHAR(50),
            injury_count INTEGER DEFAULT 0,
            total_days_missed INTEGER DEFAULT 0,
            total_matches_missed INTEGER DEFAULT 0,
            recurrence_count INTEGER DEFAULT 0,
            severe_injury_count INTEGER DEFAULT 0,
            recent_injury_count INTEGER DEFAULT 0,
            transfer_impact VARCHAR(100),
            summary TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_injury_risk_player_id
        ON player_injury_risk_assessments(player_id);
        """
    )


# ============================================================
# SAKATLIK VERİSİ
# ============================================================

def sakatlik_kayitlari_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_injuries"):
        return []

    cursor.execute(
        """
        SELECT
            injury_type,
            body_part,
            start_date,
            end_date,
            days_missed,
            matches_missed,
            severity,
            recurrence_flag,
            source,
            notes
        FROM player_injuries
        WHERE player_id = %s
        ORDER BY start_date DESC NULLS LAST, id DESC;
        """,
        (player_id,)
    )

    rows = cursor.fetchall()

    injuries = []

    for row in rows:
        start_date = tarih_to_date(row[2])
        end_date = tarih_to_date(row[3])

        days_missed = safe_int(row[4], 0)

        if days_missed <= 0:
            days_missed = gun_farki_hesapla(start_date, end_date)

        injuries.append(
            {
                "injury_type": safe_text(row[0], ""),
                "body_part": safe_text(row[1], ""),
                "start_date": start_date,
                "end_date": end_date,
                "days_missed": days_missed,
                "matches_missed": safe_int(row[5], 0),
                "severity": safe_text(row[6], ""),
                "recurrence_flag": bool(row[7]) if row[7] is not None else False,
                "source": safe_text(row[8], ""),
                "notes": safe_text(row[9], "")
            }
        )

    return injuries


# ============================================================
# RİSK SKORLAMA
# ============================================================

def severity_risk_puani(severity):
    text = normalize_text(severity)

    if text in ["very high", "very_high", "critical", "cok yuksek", "çok yüksek", "severe", "major", "agir", "agır", "ağır"]:
        return 25

    if text in ["high", "yuksek", "yüksek"]:
        return 20

    if text in ["medium", "moderate", "orta"]:
        return 12

    if text in ["low", "minor", "dusuk", "düşük", "hafif"]:
        return 5

    if text == "":
        return 6

    return 8


def body_part_risk_puani(body_part, injury_type):
    text = normalize_text(body_part + " " + injury_type)

    high_risk_terms = [
        "acl",
        "mcl",
        "ligament",
        "bag",
        "bağ",
        "knee",
        "diz",
        "achilles",
        "asil",
        "hamstring",
        "thigh",
        "uyluk",
        "muscle tear",
        "kas yirtigi",
        "kas yırtığı"
    ]

    medium_risk_terms = [
        "ankle",
        "ayak bilegi",
        "ayak bileği",
        "groin",
        "kasik",
        "kasık",
        "calf",
        "baldir",
        "baldır",
        "back",
        "sirt",
        "sırt",
        "hip",
        "kalca",
        "kalça"
    ]

    low_risk_terms = [
        "illness",
        "hastalik",
        "hastalık",
        "bruise",
        "ezik",
        "knock",
        "darbe",
        "flu",
        "grip"
    ]

    for term in high_risk_terms:
        if normalize_text(term) in text:
            return 22

    for term in medium_risk_terms:
        if normalize_text(term) in text:
            return 12

    for term in low_risk_terms:
        if normalize_text(term) in text:
            return 4

    return 7


def days_missed_risk_puani(days_missed):
    days_missed = safe_int(days_missed)

    if days_missed >= 180:
        return 30

    if days_missed >= 90:
        return 24

    if days_missed >= 45:
        return 17

    if days_missed >= 21:
        return 10

    if days_missed >= 7:
        return 5

    if days_missed > 0:
        return 2

    return 0


def matches_missed_risk_puani(matches_missed):
    matches_missed = safe_int(matches_missed)

    if matches_missed >= 25:
        return 25

    if matches_missed >= 15:
        return 18

    if matches_missed >= 8:
        return 12

    if matches_missed >= 3:
        return 6

    if matches_missed > 0:
        return 2

    return 0


def recency_risk_carpani(start_date):
    start_date = tarih_to_date(start_date)

    if start_date is None:
        return 1.0

    today = bugun_getir()

    try:
        days_ago = (today - start_date).days
    except:
        return 1.0

    if days_ago <= 365:
        return 1.25

    if days_ago <= 730:
        return 1.10

    if days_ago <= 1095:
        return 1.00

    return 0.75


def tek_sakatlik_risk_skoru_hesapla(injury):
    severity_score = severity_risk_puani(
        injury.get("severity")
    )

    body_score = body_part_risk_puani(
        injury.get("body_part"),
        injury.get("injury_type")
    )

    days_score = days_missed_risk_puani(
        injury.get("days_missed")
    )

    matches_score = matches_missed_risk_puani(
        injury.get("matches_missed")
    )

    recurrence_score = 12 if injury.get("recurrence_flag") else 0

    raw_score = (
        severity_score * 0.25
        + body_score * 0.25
        + days_score * 0.25
        + matches_score * 0.15
        + recurrence_score * 0.10
    )

    recency_multiplier = recency_risk_carpani(
        injury.get("start_date")
    )

    final_score = raw_score * recency_multiplier

    return clamp(final_score, 0, 40)


def sakatlik_risk_analizi_hesapla(injuries):
    injury_count = len(injuries)

    if injury_count == 0:
        return {
            "risk_score": 0,
            "risk_level": "Veri yok / risk hesaplanamadı",
            "injury_count": 0,
            "total_days_missed": 0,
            "total_matches_missed": 0,
            "recurrence_count": 0,
            "severe_injury_count": 0,
            "recent_injury_count": 0,
            "injury_details": [],
            "transfer_impact": "Bilinmiyor",
            "summary": "Oyuncu için sakatlık kaydı bulunamadı."
        }

    today = bugun_getir()

    total_days_missed = 0
    total_matches_missed = 0
    recurrence_count = 0
    severe_injury_count = 0
    recent_injury_count = 0
    detail_scores = []

    for injury in injuries:
        total_days_missed += safe_int(injury.get("days_missed"))
        total_matches_missed += safe_int(injury.get("matches_missed"))

        if injury.get("recurrence_flag"):
            recurrence_count += 1

        severity_text = normalize_text(injury.get("severity"))

        if severity_text in ["high", "yuksek", "yüksek", "very high", "very_high", "critical", "severe", "major", "agir", "ağır"]:
            severe_injury_count += 1

        start_date = tarih_to_date(injury.get("start_date"))

        if start_date is not None:
            try:
                days_ago = (today - start_date).days

                if days_ago <= 365:
                    recent_injury_count += 1
            except:
                pass

        single_score = tek_sakatlik_risk_skoru_hesapla(injury)

        detail_scores.append(
            {
                "injury": injury,
                "single_score": single_score
            }
        )

    base_score = 0

    base_score += min(injury_count * 5, 25)
    base_score += min(total_days_missed * 0.20, 25)
    base_score += min(total_matches_missed * 1.20, 20)
    base_score += min(recurrence_count * 12, 20)
    base_score += min(severe_injury_count * 15, 20)
    base_score += min(recent_injury_count * 10, 15)

    if len(detail_scores) > 0:
        average_single_score = sum([item["single_score"] for item in detail_scores]) / len(detail_scores)
    else:
        average_single_score = 0

    risk_score = base_score * 0.65 + average_single_score * 0.35
    risk_score = clamp(risk_score, 0, 100)

    risk_level = sakatlik_risk_seviyesi_getir(risk_score)
    transfer_impact = transfer_etkisi_getir(risk_score)

    summary = sakatlik_ozet_yorumu_olustur(
        risk_score,
        injury_count,
        total_days_missed,
        total_matches_missed,
        recurrence_count,
        severe_injury_count,
        recent_injury_count
    )

    return {
        "risk_score": risk_score,
        "risk_level": risk_level,
        "injury_count": injury_count,
        "total_days_missed": total_days_missed,
        "total_matches_missed": total_matches_missed,
        "recurrence_count": recurrence_count,
        "severe_injury_count": severe_injury_count,
        "recent_injury_count": recent_injury_count,
        "injury_details": detail_scores,
        "transfer_impact": transfer_impact,
        "summary": summary
    }


def sakatlik_risk_seviyesi_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "Çok yüksek risk"

    if score >= 60:
        return "Yüksek risk"

    if score >= 40:
        return "Orta risk"

    if score >= 20:
        return "Düşük-orta risk"

    if score > 0:
        return "Düşük risk"

    return "Veri yok / risk hesaplanamadı"


def transfer_etkisi_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "Transfer için ciddi sağlık kontrolü gerekir. Kırmızı bayrak."

    if score >= 60:
        return "Transfer kararı verilmeden önce detaylı medikal rapor şart."

    if score >= 40:
        return "Risk izlenmeli. Sözleşme ve bonservis kararında dikkate alınmalı."

    if score >= 20:
        return "Risk düşük-orta. Takip edilmeli ama tek başına engel değildir."

    if score > 0:
        return "Sakatlık riski düşük görünüyor."

    return "Sakatlık verisi olmadığı için transfer etkisi hesaplanamadı."


def sakatlik_ozet_yorumu_olustur(
    risk_score,
    injury_count,
    total_days_missed,
    total_matches_missed,
    recurrence_count,
    severe_injury_count,
    recent_injury_count
):
    yorumlar = []

    yorumlar.append(f"Toplam sakatlık kaydı: {injury_count}")
    yorumlar.append(f"Toplam kaçırılan gün: {total_days_missed}")
    yorumlar.append(f"Toplam kaçırılan maç: {total_matches_missed}")

    if recurrence_count > 0:
        yorumlar.append(f"Tekrarlayan sakatlık sinyali var. Tekrar sayısı: {recurrence_count}")
    else:
        yorumlar.append("Tekrarlayan sakatlık sinyali görünmüyor.")

    if severe_injury_count > 0:
        yorumlar.append(f"Ciddi sakatlık kaydı var. Ciddi sakatlık sayısı: {severe_injury_count}")

    if recent_injury_count > 0:
        yorumlar.append(f"Son 1 yıl içinde sakatlık kaydı var. Güncel risk takip edilmeli.")

    if risk_score >= 60:
        yorumlar.append("Bu oyuncuda transfer öncesi medikal kontrol kritik önemdedir.")
    elif risk_score >= 40:
        yorumlar.append("Oyuncunun sakatlık geçmişi transfer değerlemesinde dikkate alınmalıdır.")
    elif risk_score > 0:
        yorumlar.append("Sakatlık geçmişi düşük risk seviyesinde görünüyor.")
    else:
        yorumlar.append("Sakatlık verisi olmadığı için kesin yorum yapılamaz.")

    return "\n".join(["- " + item for item in yorumlar])


# ============================================================
# KAYIT
# ============================================================

def sakatlik_risk_sonucunu_kaydet(cursor, player_id, sonuc):
    injury_risk_assessment_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO player_injury_risk_assessments (
            player_id,
            risk_score,
            risk_level,
            injury_count,
            total_days_missed,
            total_matches_missed,
            recurrence_count,
            severe_injury_count,
            recent_injury_count,
            transfer_impact,
            summary,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """,
        (
            player_id,
            sonuc["risk_score"],
            sonuc["risk_level"],
            sonuc["injury_count"],
            sonuc["total_days_missed"],
            sonuc["total_matches_missed"],
            sonuc["recurrence_count"],
            sonuc["severe_injury_count"],
            sonuc["recent_injury_count"],
            sonuc["transfer_impact"],
            sonuc["summary"]
        )
    )


# ============================================================
# ANA ANALİZ
# ============================================================

def oyuncu_sakatlik_risk_analizi_getir(player_name, save_to_db=True):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        oyuncu = oyuncu_bul(cursor, player_name)

        if oyuncu is None:
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "Oyuncu veritabanında bulunamadı.",
                "player_name": player_name
            }

        if not tablo_var_mi(cursor, "player_injuries"):
            cursor.close()
            conn.close()

            return {
                "found": False,
                "message": "player_injuries tablosu yok. Önce 56. menüyü çalıştır.",
                "player_name": oyuncu["full_name"]
            }

        injuries = sakatlik_kayitlari_getir(
            cursor,
            oyuncu["id"]
        )

        sonuc = sakatlik_risk_analizi_hesapla(
            injuries
        )

        sonuc["found"] = True
        sonuc["player_id"] = oyuncu["id"]
        sonuc["full_name"] = oyuncu["full_name"]

        if save_to_db:
            sakatlik_risk_sonucunu_kaydet(
                cursor,
                oyuncu["id"],
                sonuc
            )

            conn.commit()

        cursor.close()
        conn.close()

        return sonuc

    except Exception as e:
        try:
            conn.rollback()
        except:
            pass

        try:
            conn.close()
        except:
            pass

        return {
            "found": False,
            "message": "Sakatlık riski analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def oyuncu_sakatlik_risk_raporu_olustur(player_name):
    sonuc = oyuncu_sakatlik_risk_analizi_getir(
        player_name,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI SAKATLIK RİSKİ RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    rapor = f"""
========================================
      KOÇ AI SAKATLIK RİSKİ RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}

========================================
1. GENEL SAKATLIK RİSKİ
========================================

Sakatlık Risk Skoru: %{round(sonuc['risk_score'], 2)}
Risk Seviyesi: {sonuc['risk_level']}

Transfer Etkisi:
{sonuc['transfer_impact']}

========================================
2. SAKATLIK ÖZETİ
========================================

Sakatlık Sayısı: {sonuc['injury_count']}
Toplam Kaçırılan Gün: {sonuc['total_days_missed']}
Toplam Kaçırılan Maç: {sonuc['total_matches_missed']}
Tekrarlayan Sakatlık Sayısı: {sonuc['recurrence_count']}
Ciddi Sakatlık Sayısı: {sonuc['severe_injury_count']}
Son 1 Yıldaki Sakatlık Sayısı: {sonuc['recent_injury_count']}

========================================
3. KOÇ AI YORUMU
========================================

{sonuc['summary']}

========================================
4. SAKATLIK KAYIT DETAYLARI
========================================
"""

    details = sonuc.get("injury_details", [])

    if len(details) == 0:
        rapor += """
Bu oyuncu için kayıtlı sakatlık verisi bulunamadı.

Not:
Bu, oyuncunun hiç sakatlanmadığı anlamına gelmez.
Sadece sistemde sakatlık verisi olmadığı anlamına gelir.
"""
    else:
        for item in details:
            injury = item["injury"]

            rapor += f"""
Sakatlık Türü: {safe_text(injury.get('injury_type'), 'Bilinmiyor')}
Bölge: {safe_text(injury.get('body_part'), 'Bilinmiyor')}
Başlangıç: {safe_text(injury.get('start_date'), 'Bilinmiyor')}
Bitiş: {safe_text(injury.get('end_date'), 'Bilinmiyor')}
Kaçırılan Gün: {safe_int(injury.get('days_missed'))}
Kaçırılan Maç: {safe_int(injury.get('matches_missed'))}
Şiddet: {safe_text(injury.get('severity'), 'Bilinmiyor')}
Tekrarlayan mı: {'Evet' if injury.get('recurrence_flag') else 'Hayır'}
Tek Sakatlık Risk Katkısı: %{round(item['single_score'], 2)}
Kaynak: {safe_text(injury.get('source'), 'Bilinmiyor')}
Not: {safe_text(injury.get('notes'), 'Yok')}
----------------------------------------
"""

    rapor += """

========================================
5. ÖNEMLİ NOT
========================================

Bu motor gerçek doktor raporu yerine geçmez.
Ama transfer analizi açısından oyuncunun sağlık geçmişini risk sinyaline dönüştürür.

Risk yüksekse:
- Medikal rapor istenmeli
- Bonservis ve maaş pazarlığında dikkate alınmalı
- Uzun sözleşme riski tekrar değerlendirilmelidir

Bu analiz player_injury_risk_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU RİSK LİSTESİ
# ============================================================

def toplu_sakatlik_risk_listesi_olustur(limit=1000):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, full_name
            FROM players
            ORDER BY id ASC
            LIMIT %s;
            """,
            (limit,)
        )

        players = cursor.fetchall()

        cursor.close()
        conn.close()

        sonuclar = []
        hata = 0

        for row in players:
            full_name = row[1]

            sonuc = oyuncu_sakatlik_risk_analizi_getir(
                full_name,
                save_to_db=True
            )

            if sonuc.get("found", False):
                sonuclar.append(
                    {
                        "full_name": sonuc["full_name"],
                        "risk_score": sonuc["risk_score"],
                        "risk_level": sonuc["risk_level"],
                        "injury_count": sonuc["injury_count"],
                        "days_missed": sonuc["total_days_missed"],
                        "transfer_impact": sonuc["transfer_impact"]
                    }
                )
            else:
                hata += 1

        sonuclar = sorted(
            sonuclar,
            key=lambda x: x["risk_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU SAKATLIK RİSK LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Başarılı Analiz: {len(sonuclar)}
Hata: {hata}

========================================
1. EN RİSKLİ 50 OYUNCU
========================================
"""

        for item in sonuclar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"Risk: %{round(item['risk_score'], 2)} | "
                f"{item['risk_level']} | "
                f"Sakatlık: {item['injury_count']} | "
                f"Gün: {item['days_missed']}\n"
            )

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Eğer bütün oyuncularda risk 0 görünüyorsa bu büyük ihtimalle player_injuries tablosunda veri olmadığı anlamına gelir.

Sakatlık verisi eklemek için:
57 - Futbolcu veri modeli v2 CSV şablonları ve veri import

Doldurulacak dosya:
data/v2_imports/player_injuries.csv
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU SAKATLIK RİSK LİSTESİ
========================================

Toplu sakatlık riski sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def sakatlik_risk_sistemi_calistir(islem, player_name=None, limit=1000):
    islem = safe_text(islem, "")

    if islem == "1":
        return oyuncu_sakatlik_risk_raporu_olustur(
            player_name
        )

    if islem == "2":
        return toplu_sakatlik_risk_listesi_olustur(
            limit
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu sakatlık riski raporu
2 - Toplu sakatlık risk listesi
"""