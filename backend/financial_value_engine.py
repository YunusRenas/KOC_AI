from datetime import date, datetime

from db import get_connection


# ============================================================
# KOÇ AI - SÖZLEŞME, PİYASA DEĞERİ VE MALİYET ANALİZ MOTORU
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

        value = str(value).strip().replace(",", ".")

        if value == "":
            return default

        return float(value)
    except:
        return default


def safe_int(value, default=0):
    try:
        if value is None:
            return default

        value = str(value).strip()

        if value == "":
            return default

        return int(float(value))
    except:
        return default


def clamp(value, min_value=0, max_value=100):
    value = safe_float(value)

    if value < min_value:
        return min_value

    if value > max_value:
        return max_value

    return value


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


def format_eur(value):
    value = safe_float(value, None)

    if value is None:
        return "Veri yok"

    try:
        return "€" + format(int(value), ",").replace(",", ".")
    except:
        return "Veri yok"


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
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


def tablo_kolonlarini_getir(cursor, tablo_adi):
    cursor.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
        AND table_name = %s;
        """,
        (tablo_adi,)
    )

    rows = cursor.fetchall()

    return set([row[0] for row in rows])


def ilk_uygun_kolon_expr(alias, kolonlar, adaylar, default_sql):
    for aday in adaylar:
        if aday in kolonlar:
            return f"{alias}.{aday}"

    return default_sql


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


# ============================================================
# YAŞ BİLGİSİ
# ============================================================

def yas_hesapla_from_birth_date(birth_date):
    birth_date = tarih_to_date(birth_date)

    if birth_date is None:
        return None

    today = date.today()

    age = today.year - birth_date.year

    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1

    return age


def oyuncu_yas_bilgisi_getir(cursor, player_id):
    kolonlar = tablo_kolonlarini_getir(cursor, "players")

    age_expr = ilk_uygun_kolon_expr(
        "p",
        kolonlar,
        [
            "age",
            "yas",
            "player_age"
        ],
        "NULL"
    )

    birth_expr = ilk_uygun_kolon_expr(
        "p",
        kolonlar,
        [
            "birth_date",
            "date_of_birth",
            "dob",
            "dogum_tarihi"
        ],
        "NULL"
    )

    sql = f"""
        SELECT
            {age_expr} AS age_value,
            {birth_expr} AS birth_date_value
        FROM players p
        WHERE p.id = %s
        LIMIT 1;
    """

    cursor.execute(sql, (player_id,))
    row = cursor.fetchone()

    if row is None:
        return {
            "age": None,
            "birth_date": None,
            "source": "Veri yok"
        }

    age_value = safe_float(row[0], None)

    if age_value is not None and age_value > 0:
        return {
            "age": age_value,
            "birth_date": row[1],
            "source": "players.age"
        }

    calculated_age = yas_hesapla_from_birth_date(row[1])

    if calculated_age is not None:
        return {
            "age": calculated_age,
            "birth_date": row[1],
            "source": "birth_date hesaplandı"
        }

    return {
        "age": None,
        "birth_date": None,
        "source": "Veri yok"
    }


# ============================================================
# SÖZLEŞME VE PİYASA VERİSİ
# ============================================================

def son_sozlesme_bilgisi_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_contracts"):
        return {}

    cursor.execute(
        """
        SELECT
            club_name,
            contract_start,
            contract_end,
            weekly_wage_eur,
            yearly_wage_eur,
            release_clause_eur,
            estimated_transfer_fee_eur,
            agent_name,
            source,
            notes
        FROM player_contracts
        WHERE player_id = %s
        ORDER BY contract_end DESC NULLS LAST, created_at DESC
        LIMIT 1;
        """,
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return {}

    weekly_wage = safe_float(row[3], None)
    yearly_wage = safe_float(row[4], None)

    if yearly_wage is None and weekly_wage is not None:
        yearly_wage = weekly_wage * 52

    return {
        "club_name": safe_text(row[0], ""),
        "contract_start": tarih_to_date(row[1]),
        "contract_end": tarih_to_date(row[2]),
        "weekly_wage_eur": weekly_wage,
        "yearly_wage_eur": yearly_wage,
        "release_clause_eur": safe_float(row[5], None),
        "estimated_transfer_fee_eur": safe_float(row[6], None),
        "agent_name": safe_text(row[7], ""),
        "source": safe_text(row[8], ""),
        "notes": safe_text(row[9], "")
    }


def son_piyasa_degeri_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_market_values"):
        return {}

    cursor.execute(
        """
        SELECT
            value_date,
            market_value_eur,
            estimated_transfer_fee_eur,
            source,
            notes
        FROM player_market_values
        WHERE player_id = %s
        ORDER BY value_date DESC NULLS LAST, created_at DESC
        LIMIT 1;
        """,
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return {}

    return {
        "value_date": tarih_to_date(row[0]),
        "market_value_eur": safe_float(row[1], None),
        "estimated_transfer_fee_eur": safe_float(row[2], None),
        "source": safe_text(row[3], ""),
        "notes": safe_text(row[4], "")
    }


def tahmini_bonservis_getir(contract, market):
    contract_fee = safe_float(contract.get("estimated_transfer_fee_eur"), None)
    release_clause = safe_float(contract.get("release_clause_eur"), None)
    market_fee = safe_float(market.get("estimated_transfer_fee_eur"), None)
    market_value = safe_float(market.get("market_value_eur"), None)

    if contract_fee is not None:
        return contract_fee, "Sözleşme tablosundaki tahmini bonservis"

    if market_fee is not None:
        return market_fee, "Piyasa değeri tablosundaki tahmini bonservis"

    if release_clause is not None:
        return release_clause, "Serbest kalma bedeli"

    if market_value is not None:
        return market_value * 1.20, "Piyasa değerinden türetilmiş yaklaşık bonservis"

    return None, "Bonservis verisi yok"


def sozlesme_ay_kaldi_hesapla(contract_end):
    contract_end = tarih_to_date(contract_end)

    if contract_end is None:
        return None

    today = date.today()

    diff_months = (contract_end.year - today.year) * 12 + (contract_end.month - today.month)

    if contract_end.day < today.day:
        diff_months -= 1

    return diff_months


# ============================================================
# PERFORMANS SKORU
# ============================================================

def oyuncu_performans_skoru_getir(player_name, season=None, competition=None):
    try:
        from position_weight_analysis_service import oyuncu_pozisyon_agirlik_analizi_getir

        sonuc = oyuncu_pozisyon_agirlik_analizi_getir(
            player_name,
            season,
            competition
        )

        if not sonuc.get("found", False):
            return {
                "performance_score": 0,
                "data_completeness": 0,
                "position_group": "unknown",
                "note": "Pozisyon ağırlık analizinden performans skoru alınamadı."
            }

        weighted = sonuc.get("weighted_result", {})
        position = sonuc.get("position", {})

        return {
            "performance_score": safe_float(weighted.get("final_score")),
            "data_completeness": safe_float(weighted.get("data_completeness")),
            "position_group": safe_text(position.get("position_group"), "unknown"),
            "note": "Pozisyon bazlı performans skoru kullanıldı."
        }

    except Exception as e:
        return {
            "performance_score": 0,
            "data_completeness": 0,
            "position_group": "unknown",
            "note": "Performans skoru hesaplanamadı: " + repr(e)
        }


# ============================================================
# MALİYET VE RİSK SKORLARI
# ============================================================

def fee_risk_hesapla(fee):
    fee = safe_float(fee, None)

    if fee is None:
        return 50, "Bonservis verisi yok"

    if fee >= 150_000_000:
        return 95, "Çok yüksek bonservis"

    if fee >= 100_000_000:
        return 85, "Yüksek bonservis"

    if fee >= 70_000_000:
        return 72, "Yüksek-orta bonservis"

    if fee >= 40_000_000:
        return 58, "Orta-yüksek bonservis"

    if fee >= 20_000_000:
        return 42, "Orta bonservis"

    if fee >= 5_000_000:
        return 25, "Düşük-orta bonservis"

    return 12, "Düşük bonservis"


def wage_risk_hesapla(yearly_wage):
    yearly_wage = safe_float(yearly_wage, None)

    if yearly_wage is None:
        return 50, "Maaş verisi yok"

    if yearly_wage >= 25_000_000:
        return 95, "Çok yüksek maaş"

    if yearly_wage >= 15_000_000:
        return 82, "Yüksek maaş"

    if yearly_wage >= 8_000_000:
        return 65, "Orta-yüksek maaş"

    if yearly_wage >= 4_000_000:
        return 48, "Orta maaş"

    if yearly_wage >= 1_500_000:
        return 30, "Düşük-orta maaş"

    return 15, "Düşük maaş"


def contract_difficulty_hesapla(months_left):
    if months_left is None:
        return 50, "Sözleşme bitiş verisi yok"

    if months_left <= 0:
        return 10, "Sözleşme bitmiş olabilir / serbest oyuncu fırsatı"

    if months_left <= 6:
        return 20, "Sözleşme kısa, pazarlık fırsatı"

    if months_left <= 12:
        return 35, "Sözleşme 1 yıl civarı, alınabilirlik daha iyi"

    if months_left <= 24:
        return 55, "Sözleşme orta vadeli"

    if months_left <= 36:
        return 70, "Sözleşme uzun, pazarlık zorlaşabilir"

    return 85, "Sözleşme çok uzun, transfer maliyeti artabilir"


def age_risk_ve_resale_hesapla(age):
    age = safe_float(age, None)

    if age is None:
        return 50, 40, "Yaş verisi yok"

    if age <= 21:
        return 20, 95, "Genç oyuncu, satış potansiyeli çok yüksek"

    if age <= 24:
        return 18, 90, "Gelişim ve satış potansiyeli yüksek"

    if age <= 27:
        return 30, 75, "Prime yaşlara yakın, satış potansiyeli iyi"

    if age <= 29:
        return 42, 60, "Prime dönem, satış potansiyeli orta"

    if age <= 32:
        return 65, 30, "Yaş maliyet riski artıyor"

    return 85, 10, "İleri yaş, satış potansiyeli düşük"


def cost_level_getir(fee, yearly_wage):
    fee = safe_float(fee, None)
    wage = safe_float(yearly_wage, None)

    total_signal = 0

    if fee is not None:
        if fee >= 80_000_000:
            total_signal += 3
        elif fee >= 40_000_000:
            total_signal += 2
        elif fee >= 15_000_000:
            total_signal += 1

    if wage is not None:
        if wage >= 15_000_000:
            total_signal += 3
        elif wage >= 8_000_000:
            total_signal += 2
        elif wage >= 3_000_000:
            total_signal += 1

    if total_signal >= 5:
        return "Çok pahalı transfer"

    if total_signal >= 3:
        return "Pahalı transfer"

    if total_signal >= 1:
        return "Orta maliyetli transfer"

    return "Düşük maliyetli veya veri eksik"


def risk_level_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "Çok yüksek maliyet riski"

    if score >= 65:
        return "Yüksek maliyet riski"

    if score >= 50:
        return "Orta maliyet riski"

    if score >= 35:
        return "Düşük-orta maliyet riski"

    return "Düşük maliyet riski"


def value_level_getir(score):
    score = safe_float(score)

    if score >= 80:
        return "Çok iyi değer/fırsat profili"

    if score >= 65:
        return "İyi değer profili"

    if score >= 50:
        return "Orta değer profili"

    if score >= 35:
        return "Zayıf değer profili"

    return "Değer profili düşük veya veri eksik"


def maliyet_karari_olustur(value_score, risk_score, cost_data_available):
    if not cost_data_available:
        return "Maliyet verisi eksik. Net finansal karar verilmemeli."

    if value_score >= 75 and risk_score <= 50:
        return "Transfer listesine alınabilir. Maliyet/performans dengesi olumlu."

    if value_score >= 60 and risk_score <= 65:
        return "İzlenebilir aday. Pazarlık şartlarına göre değerlendirilmeli."

    if risk_score >= 80:
        return "Maliyet riski çok yüksek. Transfer ancak özel gerekçeyle düşünülmeli."

    if risk_score >= 65:
        return "Maliyet riski yüksek. Alternatif adaylarla karşılaştırılmalı."

    if value_score < 40:
        return "Değer profili zayıf. Öncelikli transfer adayı olmamalı."

    return "Karar nötr. Daha fazla veri ve karşılaştırmalı analiz gerekli."


def eksik_veri_notlari_olustur(contract, market, age_info, performance_info):
    notes = []

    if len(contract) == 0:
        notes.append("Sözleşme verisi yok.")

    if len(market) == 0:
        notes.append("Piyasa değeri verisi yok.")

    if safe_float(contract.get("yearly_wage_eur"), None) is None:
        notes.append("Maaş verisi yok.")

    if safe_float(contract.get("estimated_transfer_fee_eur"), None) is None and safe_float(market.get("estimated_transfer_fee_eur"), None) is None and safe_float(market.get("market_value_eur"), None) is None:
        notes.append("Tahmini bonservis veya piyasa değeri verisi yok.")

    if tarih_to_date(contract.get("contract_end")) is None:
        notes.append("Sözleşme bitiş tarihi yok.")

    if age_info.get("age") is None:
        notes.append("Yaş / doğum tarihi verisi yok.")

    if safe_float(performance_info.get("performance_score")) <= 0:
        notes.append("Performans skoru hesaplanamadı.")

    if len(notes) == 0:
        notes.append("Kritik finansal veri eksikliği görünmüyor.")

    return notes


# ============================================================
# DEĞER ANALİZİ
# ============================================================

def maliyet_deger_skorlari_hesapla(
    estimated_fee,
    yearly_wage,
    months_left,
    age,
    performance_score,
    data_completeness,
    cost_data_available
):
    fee_risk, fee_note = fee_risk_hesapla(estimated_fee)
    wage_risk, wage_note = wage_risk_hesapla(yearly_wage)
    contract_difficulty, contract_note = contract_difficulty_hesapla(months_left)
    age_risk, resale_score, age_note = age_risk_ve_resale_hesapla(age)

    performance_score = safe_float(performance_score)
    data_completeness = safe_float(data_completeness)

    cost_pressure = (
        fee_risk * 0.45
        + wage_risk * 0.35
        + contract_difficulty * 0.20
    )

    if not cost_data_available:
        financial_risk_score = 55 + (100 - data_completeness) * 0.15
        value_score = performance_score * 0.50 + resale_score * 0.20
    else:
        financial_risk_score = (
            cost_pressure * 0.55
            + age_risk * 0.25
            + (100 - data_completeness) * 0.20
        )

        value_score = (
            performance_score * 0.55
            + resale_score * 0.25
            + (100 - cost_pressure) * 0.20
        )

    financial_risk_score = clamp(financial_risk_score, 0, 100)
    value_score = clamp(value_score, 0, 100)

    return {
        "fee_risk": fee_risk,
        "fee_note": fee_note,

        "wage_risk": wage_risk,
        "wage_note": wage_note,

        "contract_difficulty": contract_difficulty,
        "contract_note": contract_note,

        "age_risk": age_risk,
        "resale_potential_score": resale_score,
        "age_note": age_note,

        "cost_pressure": cost_pressure,
        "financial_risk_score": financial_risk_score,
        "value_score": value_score
    }


# ============================================================
# KAYIT TABLOSU
# ============================================================

def financial_assessment_tablosu_olustur(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_financial_assessments (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            assessment_season VARCHAR(20),
            assessment_competition VARCHAR(100),
            age NUMERIC(5, 2),
            yearly_wage_eur NUMERIC(14, 2),
            estimated_transfer_fee_eur NUMERIC(14, 2),
            market_value_eur NUMERIC(14, 2),
            contract_end DATE,
            performance_score NUMERIC(6, 2),
            data_completeness NUMERIC(6, 2),
            value_score NUMERIC(6, 2),
            financial_risk_score NUMERIC(6, 2),
            resale_potential_score NUMERIC(6, 2),
            cost_level VARCHAR(100),
            risk_level VARCHAR(100),
            recommendation TEXT,
            missing_data_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_financial_assessment_player_id
        ON player_financial_assessments(player_id);
        """
    )


def financial_assessment_kaydet(cursor, sonuc):
    financial_assessment_tablosu_olustur(cursor)

    cursor.execute(
        """
        INSERT INTO player_financial_assessments (
            player_id,
            assessment_season,
            assessment_competition,
            age,
            yearly_wage_eur,
            estimated_transfer_fee_eur,
            market_value_eur,
            contract_end,
            performance_score,
            data_completeness,
            value_score,
            financial_risk_score,
            resale_potential_score,
            cost_level,
            risk_level,
            recommendation,
            missing_data_notes,
            created_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP);
        """,
        (
            sonuc["player_id"],
            sonuc["season"],
            sonuc["competition"],
            sonuc["age"],
            sonuc["yearly_wage_eur"],
            sonuc["estimated_transfer_fee_eur"],
            sonuc["market_value_eur"],
            sonuc["contract_end"],
            sonuc["performance_score"],
            sonuc["data_completeness"],
            sonuc["value_score"],
            sonuc["financial_risk_score"],
            sonuc["resale_potential_score"],
            sonuc["cost_level"],
            sonuc["risk_level"],
            sonuc["recommendation"],
            sonuc["missing_data_notes_text"]
        )
    )


# ============================================================
# ANA ANALİZ
# ============================================================

def oyuncu_maliyet_deger_analizi_getir(player_name, season=None, competition=None, save_to_db=True):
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

        contract = son_sozlesme_bilgisi_getir(cursor, oyuncu["id"])
        market = son_piyasa_degeri_getir(cursor, oyuncu["id"])
        age_info = oyuncu_yas_bilgisi_getir(cursor, oyuncu["id"])

        performance_info = oyuncu_performans_skoru_getir(
            oyuncu["full_name"],
            season,
            competition
        )

        estimated_fee, fee_source = tahmini_bonservis_getir(contract, market)

        yearly_wage = safe_float(contract.get("yearly_wage_eur"), None)
        contract_end = tarih_to_date(contract.get("contract_end"))
        months_left = sozlesme_ay_kaldi_hesapla(contract_end)

        market_value = safe_float(market.get("market_value_eur"), None)

        cost_data_available = (
            yearly_wage is not None
            or estimated_fee is not None
            or market_value is not None
        )

        scores = maliyet_deger_skorlari_hesapla(
            estimated_fee,
            yearly_wage,
            months_left,
            age_info.get("age"),
            performance_info.get("performance_score"),
            performance_info.get("data_completeness"),
            cost_data_available
        )

        cost_level = cost_level_getir(
            estimated_fee,
            yearly_wage
        )

        risk_level = risk_level_getir(
            scores["financial_risk_score"]
        )

        recommendation = maliyet_karari_olustur(
            scores["value_score"],
            scores["financial_risk_score"],
            cost_data_available
        )

        missing_notes = eksik_veri_notlari_olustur(
            contract,
            market,
            age_info,
            performance_info
        )

        sonuc = {
            "found": True,
            "player_id": oyuncu["id"],
            "full_name": oyuncu["full_name"],
            "season": safe_text(season, "Bilinmiyor"),
            "competition": safe_text(competition, "Bilinmiyor"),

            "club_name": safe_text(contract.get("club_name"), "Veri yok"),
            "contract_start": contract.get("contract_start"),
            "contract_end": contract_end,
            "months_left": months_left,

            "weekly_wage_eur": safe_float(contract.get("weekly_wage_eur"), None),
            "yearly_wage_eur": yearly_wage,
            "release_clause_eur": safe_float(contract.get("release_clause_eur"), None),

            "market_value_eur": market_value,
            "market_value_date": market.get("value_date"),

            "estimated_transfer_fee_eur": estimated_fee,
            "estimated_transfer_fee_source": fee_source,

            "age": age_info.get("age"),
            "age_source": age_info.get("source"),

            "performance_score": safe_float(performance_info.get("performance_score")),
            "data_completeness": safe_float(performance_info.get("data_completeness")),
            "position_group": safe_text(performance_info.get("position_group"), "unknown"),
            "performance_note": safe_text(performance_info.get("note")),

            "fee_risk": scores["fee_risk"],
            "fee_note": scores["fee_note"],
            "wage_risk": scores["wage_risk"],
            "wage_note": scores["wage_note"],
            "contract_difficulty": scores["contract_difficulty"],
            "contract_note": scores["contract_note"],
            "age_risk": scores["age_risk"],
            "resale_potential_score": scores["resale_potential_score"],
            "age_note": scores["age_note"],
            "cost_pressure": scores["cost_pressure"],

            "value_score": scores["value_score"],
            "financial_risk_score": scores["financial_risk_score"],
            "value_level": value_level_getir(scores["value_score"]),
            "risk_level": risk_level,
            "cost_level": cost_level,
            "recommendation": recommendation,

            "cost_data_available": cost_data_available,
            "missing_data_notes": missing_notes,
            "missing_data_notes_text": "\n".join(missing_notes)
        }

        if save_to_db:
            financial_assessment_kaydet(cursor, sonuc)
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
            "message": "Maliyet/değer analizi sırasında hata oluştu: " + repr(e),
            "player_name": player_name
        }


# ============================================================
# RAPOR
# ============================================================

def oyuncu_maliyet_deger_raporu_olustur(player_name, season=None, competition=None):
    sonuc = oyuncu_maliyet_deger_analizi_getir(
        player_name,
        season,
        competition,
        save_to_db=True
    )

    if not sonuc.get("found", False):
        return f"""
========================================
      KOÇ AI MALİYET VE DEĞER RAPORU
========================================

Oyuncu: {player_name}

Sonuç:
{safe_text(sonuc.get('message'))}
"""

    rapor = f"""
========================================
      KOÇ AI MALİYET VE DEĞER RAPORU
========================================

Oyuncu: {sonuc['full_name']}
Oyuncu ID: {sonuc['player_id']}
Analiz Verisi: {sonuc['season']} - {sonuc['competition']}
Pozisyon Grubu: {sonuc['position_group']}

========================================
1. GENEL MALİYET / DEĞER SONUCU
========================================

Değer Skoru: %{format_number(sonuc['value_score'])}
Değer Seviyesi: {sonuc['value_level']}

Finansal Risk Skoru: %{format_number(sonuc['financial_risk_score'])}
Risk Seviyesi: {sonuc['risk_level']}

Maliyet Seviyesi: {sonuc['cost_level']}

KOÇ AI Kararı:
{sonuc['recommendation']}

========================================
2. SÖZLEŞME BİLGİSİ
========================================

Kulüp: {sonuc['club_name']}
Sözleşme Başlangıç: {safe_text(sonuc['contract_start'], 'Veri yok')}
Sözleşme Bitiş: {safe_text(sonuc['contract_end'], 'Veri yok')}
Kalan Ay: {safe_text(sonuc['months_left'], 'Veri yok')}

Haftalık Maaş: {format_eur(sonuc['weekly_wage_eur'])}
Yıllık Maaş: {format_eur(sonuc['yearly_wage_eur'])}
Serbest Kalma Bedeli: {format_eur(sonuc['release_clause_eur'])}

Sözleşme Zorluk Skoru: %{format_number(sonuc['contract_difficulty'])}
Sözleşme Yorumu:
{sonuc['contract_note']}

========================================
3. PİYASA DEĞERİ VE BONSERVİS
========================================

Piyasa Değeri: {format_eur(sonuc['market_value_eur'])}
Piyasa Değeri Tarihi: {safe_text(sonuc['market_value_date'], 'Veri yok')}

Tahmini Bonservis: {format_eur(sonuc['estimated_transfer_fee_eur'])}
Bonservis Kaynağı:
{sonuc['estimated_transfer_fee_source']}

Bonservis Risk Skoru: %{format_number(sonuc['fee_risk'])}
Bonservis Yorumu:
{sonuc['fee_note']}

Maaş Risk Skoru: %{format_number(sonuc['wage_risk'])}
Maaş Yorumu:
{sonuc['wage_note']}

========================================
4. YAŞ VE SATIŞ POTANSİYELİ
========================================

Yaş: {safe_text(sonuc['age'], 'Veri yok')}
Yaş Verisi Kaynağı: {sonuc['age_source']}

Yaş Risk Skoru: %{format_number(sonuc['age_risk'])}
Satış Potansiyeli Skoru: %{format_number(sonuc['resale_potential_score'])}

Yaş Yorumu:
{sonuc['age_note']}

========================================
5. PERFORMANS / MALİYET DENGESİ
========================================

Pozisyon Bazlı Performans Skoru: %{format_number(sonuc['performance_score'])}
Veri Tamamlanma Oranı: %{format_number(sonuc['data_completeness'])}

Performans Notu:
{sonuc['performance_note']}

Maliyet Baskısı Skoru: %{format_number(sonuc['cost_pressure'])}

========================================
6. EKSİK VERİ NOTLARI
========================================
"""

    for note in sonuc["missing_data_notes"]:
        rapor += f"- {note}\n"

    rapor += """

========================================
7. KOÇ AI NOTU
========================================

Bu motor gerçek transfer piyasasını birebir bilmez.
Verilen sözleşme, maaş, piyasa değeri ve bonservis verilerini kullanarak finansal risk sinyali üretir.

Veri yoksa sistem kesin karar vermez.
Eksik verileri tamamlamak için:

57 - Futbolcu veri modeli v2 CSV şablonları ve veri import

Doldurulabilecek dosyalar:
- player_contracts.csv
- player_market_values.csv
- player_physical_profiles.csv

Bu analiz player_financial_assessments tablosuna kaydedildi.
"""

    return rapor


# ============================================================
# TOPLU MALİYET RİSK LİSTESİ
# ============================================================

def toplu_maliyet_risk_listesi_olustur(limit=1000, season=None, competition=None):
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

            sonuc = oyuncu_maliyet_deger_analizi_getir(
                full_name,
                season,
                competition,
                save_to_db=True
            )

            if sonuc.get("found", False):
                sonuclar.append(
                    {
                        "full_name": sonuc["full_name"],
                        "position_group": sonuc["position_group"],
                        "value_score": sonuc["value_score"],
                        "financial_risk_score": sonuc["financial_risk_score"],
                        "risk_level": sonuc["risk_level"],
                        "cost_level": sonuc["cost_level"],
                        "estimated_fee": sonuc["estimated_transfer_fee_eur"],
                        "yearly_wage": sonuc["yearly_wage_eur"],
                        "recommendation": sonuc["recommendation"]
                    }
                )
            else:
                hata += 1

        sonuclar_risk = sorted(
            sonuclar,
            key=lambda x: x["financial_risk_score"],
            reverse=True
        )

        sonuclar_deger = sorted(
            sonuclar,
            key=lambda x: x["value_score"],
            reverse=True
        )

        rapor = f"""
========================================
      KOÇ AI TOPLU MALİYET / DEĞER LİSTESİ
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Başarılı Analiz: {len(sonuclar)}
Hata: {hata}

Sezon: {safe_text(season, 'Tüm sezonlar')}
Lig: {safe_text(competition, 'Tüm ligler')}

========================================
1. EN YÜKSEK MALİYET RİSKİ OLAN 30 OYUNCU
========================================
"""

        for item in sonuclar_risk[:30]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Risk: %{format_number(item['financial_risk_score'])} | "
                f"Değer: %{format_number(item['value_score'])} | "
                f"{item['risk_level']} | "
                f"Bonservis: {format_eur(item['estimated_fee'])} | "
                f"Maaş: {format_eur(item['yearly_wage'])}\n"
            )

        rapor += """

========================================
2. EN İYİ DEĞER PROFİLİ OLAN 30 OYUNCU
========================================
"""

        for item in sonuclar_deger[:30]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Değer: %{format_number(item['value_score'])} | "
                f"Risk: %{format_number(item['financial_risk_score'])} | "
                f"{item['cost_level']}\n"
            )

        rapor += """

========================================
3. KOÇ AI NOTU
========================================

Eğer birçok oyuncuda maaş/bonservis verisi yok görünüyorsa bu normaldir.
Bu durumda finansal karar düşük güvenlidir.

Gerçek veri eklemek için:
57 - Futbolcu veri modeli v2 CSV şablonları ve veri import

Doldurulacak dosyalar:
- player_contracts.csv
- player_market_values.csv
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU MALİYET / DEĞER LİSTESİ
========================================

Toplu maliyet/değer analizi sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def maliyet_deger_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return oyuncu_maliyet_deger_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return toplu_maliyet_risk_listesi_olustur(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu sözleşme / piyasa değeri / maliyet raporu
2 - Toplu maliyet ve değer listesi
"""