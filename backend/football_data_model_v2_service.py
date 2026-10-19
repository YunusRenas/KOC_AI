from psycopg2 import sql as pgsql
from db import get_connection


# ============================================================
# KOÇ AI - FUTBOLCU ANALİZ VERİ MODELİ V2
# ============================================================
# Bu dosya mevcut players / player_stats tablolarını silmez.
# Yeni profesyonel analiz tablolarını oluşturur.
#
# Amaç:
# - Sakatlık geçmişi
# - Sözleşme / maaş / bonservis
# - Piyasa değeri
# - Fiziksel profil
# - Disiplin
# - Kaleci istatistikleri
# - Scout notları
# - Pozisyon bazlı analiz ağırlıkları
# ============================================================


def safe_int(value, default=0):
    try:
        if value is None:
            return default
        return int(value)
    except:
        return default


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


# ============================================================
# GENEL DB YARDIMCILARI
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


def tablo_satir_sayisi_getir(cursor, tablo_adi):
    try:
        cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(tablo_adi)))
        row = cursor.fetchone()

        if row is None:
            return 0

        return safe_int(row[0], 0)

    except:
        return 0


def kolon_var_mi(cursor, tablo_adi, kolon_adi):
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
            AND table_name = %s
            AND column_name = %s
        );
        """,
        (tablo_adi, kolon_adi)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row[0])


# ============================================================
# TABLO OLUŞTURMA
# ============================================================

def futbolcu_veri_modeli_v2_tablolari_olustur(cursor):
    # ------------------------------------------------------------
    # 1. Oyuncu pozisyon / rol bilgisi
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_positions (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            primary_position VARCHAR(50),
            secondary_position VARCHAR(50),
            position_group VARCHAR(50),
            role_name VARCHAR(100),
            preferred_foot VARCHAR(20),
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(player_id)
        );
        """
    )

    # ------------------------------------------------------------
    # 2. Sözleşme / maaş / bonservis bilgileri
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_contracts (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            club_name VARCHAR(150),
            contract_start DATE,
            contract_end DATE,
            weekly_wage_eur NUMERIC(14, 2),
            yearly_wage_eur NUMERIC(14, 2),
            release_clause_eur NUMERIC(14, 2),
            estimated_transfer_fee_eur NUMERIC(14, 2),
            agent_name VARCHAR(150),
            source VARCHAR(150),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # ------------------------------------------------------------
    # 3. Piyasa değeri geçmişi
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_market_values (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            value_date DATE,
            market_value_eur NUMERIC(14, 2),
            estimated_transfer_fee_eur NUMERIC(14, 2),
            source VARCHAR(150),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # ------------------------------------------------------------
    # 4. Sakatlık geçmişi
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_injuries (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            injury_type VARCHAR(150),
            body_part VARCHAR(100),
            start_date DATE,
            end_date DATE,
            days_missed INTEGER DEFAULT 0,
            matches_missed INTEGER DEFAULT 0,
            severity VARCHAR(50),
            recurrence_flag BOOLEAN DEFAULT FALSE,
            source VARCHAR(150),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # ------------------------------------------------------------
    # 5. Fiziksel profil
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_physical_profiles (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            height_cm NUMERIC(5, 2),
            weight_kg NUMERIC(5, 2),
            dominant_foot VARCHAR(20),
            speed_score NUMERIC(5, 2),
            stamina_score NUMERIC(5, 2),
            strength_score NUMERIC(5, 2),
            agility_score NUMERIC(5, 2),
            jumping_score NUMERIC(5, 2),
            injury_resilience_score NUMERIC(5, 2),
            source VARCHAR(150),
            notes TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(player_id)
        );
        """
    )

    # ------------------------------------------------------------
    # 6. Disiplin / kart / ceza verileri
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_discipline (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            yellow_cards INTEGER DEFAULT 0,
            red_cards INTEGER DEFAULT 0,
            fouls_committed INTEGER DEFAULT 0,
            fouls_drawn INTEGER DEFAULT 0,
            suspensions INTEGER DEFAULT 0,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(player_id, season, competition)
        );
        """
    )

    # ------------------------------------------------------------
    # 7. Kaleci özel istatistikleri
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS goalkeeper_stats (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            appearances INTEGER DEFAULT 0,
            starts INTEGER DEFAULT 0,
            minutes_played INTEGER DEFAULT 0,
            goals_against INTEGER DEFAULT 0,
            saves INTEGER DEFAULT 0,
            save_percentage NUMERIC(6, 2),
            clean_sheets INTEGER DEFAULT 0,
            penalties_faced INTEGER DEFAULT 0,
            penalties_saved INTEGER DEFAULT 0,
            crosses_stopped INTEGER DEFAULT 0,
            sweeper_actions INTEGER DEFAULT 0,
            pass_accuracy NUMERIC(6, 2),
            long_pass_accuracy NUMERIC(6, 2),
            psxg NUMERIC(8, 2),
            psxg_minus_goals_allowed NUMERIC(8, 2),
            source VARCHAR(150),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(player_id, season, competition)
        );
        """
    )

    # ------------------------------------------------------------
    # 8. Scout notları
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_scout_notes (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            scout_name VARCHAR(150),
            report_date DATE,
            match_context VARCHAR(200),
            position_observed VARCHAR(100),
            strengths TEXT,
            weaknesses TEXT,
            tactical_notes TEXT,
            mental_notes TEXT,
            physical_notes TEXT,
            final_note TEXT,
            scout_rating NUMERIC(5, 2),
            recommendation VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # ------------------------------------------------------------
    # 9. Pozisyon bazlı analiz ağırlıkları
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS position_analysis_weights (
            id SERIAL PRIMARY KEY,
            position_group VARCHAR(50) NOT NULL,
            metric_name VARCHAR(100) NOT NULL,
            weight NUMERIC(6, 3) NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(position_group, metric_name)
        );
        """
    )

    # ------------------------------------------------------------
    # 10. Oyuncu veri kalite kayıtları
    # ------------------------------------------------------------
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS player_data_quality (
            id SERIAL PRIMARY KEY,
            player_id INTEGER NOT NULL,
            season VARCHAR(20),
            competition VARCHAR(100),
            data_confidence_score NUMERIC(6, 2),
            minutes_confidence VARCHAR(50),
            attacking_data_available BOOLEAN DEFAULT FALSE,
            defensive_data_available BOOLEAN DEFAULT FALSE,
            goalkeeper_data_available BOOLEAN DEFAULT FALSE,
            injury_data_available BOOLEAN DEFAULT FALSE,
            contract_data_available BOOLEAN DEFAULT FALSE,
            scout_note_available BOOLEAN DEFAULT FALSE,
            missing_data_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(player_id, season, competition)
        );
        """
    )


# ============================================================
# DEFAULT POZİSYON AĞIRLIKLARI
# ============================================================

def varsayilan_pozisyon_agirliklarini_ekle(cursor):
    weights = [
        # --------------------------------------------------------
        # KALECİ
        # --------------------------------------------------------
        ("goalkeeper", "save_percentage", 0.220, "Kaleci için kurtarış yüzdesi."),
        ("goalkeeper", "clean_sheets", 0.120, "Gol yemeden bitirilen maç katkısı."),
        ("goalkeeper", "psxg_minus_goals_allowed", 0.220, "Beklenen gol sonrası performans farkı."),
        ("goalkeeper", "goals_against", -0.120, "Yenilen gol riski."),
        ("goalkeeper", "pass_accuracy", 0.080, "Pasla oyun kurma."),
        ("goalkeeper", "long_pass_accuracy", 0.060, "Uzun pas kalitesi."),
        ("goalkeeper", "crosses_stopped", 0.080, "Ceza sahası hakimiyeti."),
        ("goalkeeper", "sweeper_actions", 0.060, "Önde oynama / süpürücü kaleci katkısı."),
        ("goalkeeper", "injury_risk", -0.080, "Sakatlık riski."),

        # --------------------------------------------------------
        # STOPER
        # --------------------------------------------------------
        ("center_back", "aerial_duels_won", 0.180, "Hava topu gücü."),
        ("center_back", "clearances", 0.150, "Ceza sahası savunması."),
        ("center_back", "interceptions", 0.160, "Pozisyon alma ve pas arası."),
        ("center_back", "tackles", 0.120, "İkili mücadele katkısı."),
        ("center_back", "pass_accuracy", 0.120, "Geriden oyun kurma."),
        ("center_back", "minutes_played", 0.100, "Süreklilik."),
        ("center_back", "discipline_risk", -0.070, "Kart / ceza riski."),
        ("center_back", "injury_risk", -0.100, "Sakatlık riski."),

        # --------------------------------------------------------
        # BEK
        # --------------------------------------------------------
        ("full_back", "tackles", 0.130, "Savunma bire bir katkısı."),
        ("full_back", "interceptions", 0.120, "Savunma sezgisi."),
        ("full_back", "key_passes", 0.140, "Hücumda yaratıcı pas katkısı."),
        ("full_back", "xa", 0.140, "Beklenen asist katkısı."),
        ("full_back", "successful_dribbles", 0.080, "Çizgi veya iç koridor taşıma."),
        ("full_back", "pass_accuracy", 0.100, "Pas güvenliği."),
        ("full_back", "stamina_score", 0.090, "Fiziksel süreklilik."),
        ("full_back", "minutes_played", 0.080, "Maç ritmi."),
        ("full_back", "injury_risk", -0.100, "Sakatlık riski."),

        # --------------------------------------------------------
        # ÖN LİBERO / 6 NUMARA
        # --------------------------------------------------------
        ("defensive_midfielder", "interceptions", 0.180, "Alan kapatma ve pas arası."),
        ("defensive_midfielder", "tackles", 0.160, "Top kazanma."),
        ("defensive_midfielder", "pass_accuracy", 0.150, "Pas güvenliği."),
        ("defensive_midfielder", "key_passes", 0.060, "İleri pas katkısı."),
        ("defensive_midfielder", "minutes_played", 0.100, "Süreklilik."),
        ("defensive_midfielder", "discipline_risk", -0.100, "Kart / faul riski."),
        ("defensive_midfielder", "injury_risk", -0.100, "Sakatlık riski."),

        # --------------------------------------------------------
        # MERKEZ ORTA SAHA / 8 NUMARA
        # --------------------------------------------------------
        ("central_midfielder", "pass_accuracy", 0.130, "Pas güvenliği."),
        ("central_midfielder", "key_passes", 0.130, "Yaratıcı pas."),
        ("central_midfielder", "tackles", 0.110, "Savunma katkısı."),
        ("central_midfielder", "interceptions", 0.110, "Pas arası."),
        ("central_midfielder", "xa", 0.110, "Yaratıcılık."),
        ("central_midfielder", "goals_assists", 0.080, "Skor katkısı."),
        ("central_midfielder", "minutes_played", 0.100, "Süreklilik."),
        ("central_midfielder", "injury_risk", -0.090, "Sakatlık riski."),

        # --------------------------------------------------------
        # OFANSİF ORTA SAHA / 10 NUMARA
        # --------------------------------------------------------
        ("attacking_midfielder", "key_passes", 0.180, "Anahtar pas üretimi."),
        ("attacking_midfielder", "xa", 0.180, "Beklenen asist."),
        ("attacking_midfielder", "assists", 0.100, "Asist katkısı."),
        ("attacking_midfielder", "successful_dribbles", 0.100, "Dar alanda adam eksiltme."),
        ("attacking_midfielder", "goals", 0.090, "Skor katkısı."),
        ("attacking_midfielder", "xg", 0.080, "Pozisyona girme."),
        ("attacking_midfielder", "pass_accuracy", 0.080, "Pas kalitesi."),
        ("attacking_midfielder", "injury_risk", -0.090, "Sakatlık riski."),

        # --------------------------------------------------------
        # KANAT
        # --------------------------------------------------------
        ("winger", "goals", 0.130, "Gol katkısı."),
        ("winger", "assists", 0.120, "Asist katkısı."),
        ("winger", "xg", 0.130, "Gol tehdidi."),
        ("winger", "xa", 0.130, "Yaratıcılık."),
        ("winger", "successful_dribbles", 0.120, "Adam eksiltme."),
        ("winger", "key_passes", 0.110, "Anahtar pas."),
        ("winger", "shots_on_target", 0.080, "Şut kalitesi."),
        ("winger", "injury_risk", -0.090, "Sakatlık riski."),

        # --------------------------------------------------------
        # FORVET
        # --------------------------------------------------------
        ("striker", "goals", 0.200, "Gol üretimi."),
        ("striker", "xg", 0.200, "Pozisyona girme kalitesi."),
        ("striker", "shots_on_target", 0.110, "İsabetli şut."),
        ("striker", "aerial_duels_won", 0.080, "Hava topu tehdidi."),
        ("striker", "assists", 0.070, "Bağlantı oyunu."),
        ("striker", "key_passes", 0.050, "Takım arkadaşına pozisyon hazırlama."),
        ("striker", "minutes_played", 0.080, "Süreklilik."),
        ("striker", "injury_risk", -0.100, "Sakatlık riski."),

        # --------------------------------------------------------
        # GENEL / BİLİNMEYEN
        # --------------------------------------------------------
        ("unknown", "minutes_played", 0.150, "Veri güveni için dakika."),
        ("unknown", "goals_assists", 0.120, "Genel skor katkısı."),
        ("unknown", "xg_xa", 0.120, "Beklenen gol/asist katkısı."),
        ("unknown", "pass_accuracy", 0.100, "Pas güvenliği."),
        ("unknown", "tackles_interceptions", 0.100, "Savunma katkısı."),
        ("unknown", "injury_risk", -0.100, "Sakatlık riski.")
    ]

    for item in weights:
        position_group, metric_name, weight, description = item

        cursor.execute(
            """
            INSERT INTO position_analysis_weights (
                position_group,
                metric_name,
                weight,
                description
            )
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (position_group, metric_name)
            DO UPDATE SET
                weight = EXCLUDED.weight,
                description = EXCLUDED.description;
            """,
            (
                position_group,
                metric_name,
                weight,
                description
            )
        )


# ============================================================
# INDEX OLUŞTURMA
# ============================================================

def indexleri_olustur(cursor):
    index_sql_list = [
        "CREATE INDEX IF NOT EXISTS idx_player_positions_player_id ON player_positions(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_positions_group ON player_positions(position_group);",

        "CREATE INDEX IF NOT EXISTS idx_player_contracts_player_id ON player_contracts(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_contracts_end ON player_contracts(contract_end);",

        "CREATE INDEX IF NOT EXISTS idx_player_market_values_player_id ON player_market_values(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_market_values_date ON player_market_values(value_date);",

        "CREATE INDEX IF NOT EXISTS idx_player_injuries_player_id ON player_injuries(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_injuries_dates ON player_injuries(start_date, end_date);",

        "CREATE INDEX IF NOT EXISTS idx_physical_profiles_player_id ON player_physical_profiles(player_id);",

        "CREATE INDEX IF NOT EXISTS idx_player_discipline_player_id ON player_discipline(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_discipline_season_comp ON player_discipline(season, competition);",

        "CREATE INDEX IF NOT EXISTS idx_goalkeeper_stats_player_id ON goalkeeper_stats(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_goalkeeper_stats_season_comp ON goalkeeper_stats(season, competition);",

        "CREATE INDEX IF NOT EXISTS idx_player_scout_notes_player_id ON player_scout_notes(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_scout_notes_date ON player_scout_notes(report_date);",

        "CREATE INDEX IF NOT EXISTS idx_position_weights_group ON position_analysis_weights(position_group);",

        "CREATE INDEX IF NOT EXISTS idx_player_data_quality_player_id ON player_data_quality(player_id);",
        "CREATE INDEX IF NOT EXISTS idx_player_data_quality_season_comp ON player_data_quality(season, competition);"
    ]

    for sql in index_sql_list:
        cursor.execute(sql)


# ============================================================
# KONTROL RAPORU
# ============================================================

def veri_modeli_v2_kontrol_raporu_olustur(cursor):
    tablolar = [
        "player_positions",
        "player_contracts",
        "player_market_values",
        "player_injuries",
        "player_physical_profiles",
        "player_discipline",
        "goalkeeper_stats",
        "player_scout_notes",
        "position_analysis_weights",
        "player_data_quality"
    ]

    rapor = """
========================================
      KOÇ AI FUTBOLCU VERİ MODELİ V2
========================================

Kurulum Durumu:
"""

    for tablo in tablolar:
        if tablo_var_mi(cursor, tablo):
            sayi = tablo_satir_sayisi_getir(cursor, tablo)
            rapor += f"✅ {tablo} | Var | Satır: {sayi}\n"
        else:
            rapor += f"❌ {tablo} | Yok\n"

    rapor += """

========================================
1. EKLENEN ANALİZ KAPSAMI
========================================

Bu veri modeliyle artık sistem şu başlıkları destekleyebilir:

- Pozisyon / rol bilgisi
- Sakatlık geçmişi
- Sözleşme ve maaş analizi
- Piyasa değeri ve tahmini bonservis
- Fiziksel profil
- Disiplin / kart riski
- Kaleci özel istatistikleri
- Scout gözlem notları
- Pozisyon bazlı analiz ağırlıkları
- Veri kalite skoru

========================================
2. POZİSYON GRUPLARI
========================================

Sistem şu pozisyon grupları için ayrı analiz ağırlıkları kullanabilecek:

- goalkeeper
- center_back
- full_back
- defensive_midfielder
- central_midfielder
- attacking_midfielder
- winger
- striker
- unknown

========================================
3. ÖNEMLİ NOT
========================================

Bu adım sadece veri altyapısını kurar.
Bazı tablolarda veri yoksa bu normaldir.

Sonraki adımlarda:
57 - Örnek veri ve import şablonları
58 - Pozisyon sınıflandırma motoru
59 - Pozisyona göre analiz ağırlık motoru
60 - Veri güven skoru v2
61 - Sakatlık riski motoru
62 - Sözleşme ve maliyet motoru
63 - Kaleci analiz motoru
64 - Defans analiz motoru
65 - Orta saha analiz motoru
66 - Hücum analiz motoru v2
67 - Genel scout karar motoru
"""

    return rapor


# ============================================================
# ANA FONKSİYON
# ============================================================

def futbolcu_veri_modeli_v2_kur_ve_kontrol_et():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        futbolcu_veri_modeli_v2_tablolari_olustur(cursor)
        varsayilan_pozisyon_agirliklarini_ekle(cursor)
        indexleri_olustur(cursor)

        conn.commit()

        rapor = veri_modeli_v2_kontrol_raporu_olustur(cursor)

        cursor.close()
        conn.close()

        return rapor

    except Exception as e:
        try:
            conn.rollback()
        except:
            pass

        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI FUTBOLCU VERİ MODELİ V2
========================================

Kurulum sırasında hata oluştu:

{repr(e)}

Olası nedenler:
- PostgreSQL bağlantısı kapalı olabilir.
- db.py bağlantı bilgileri yanlış olabilir.
- players tablosu yapısı beklenenden farklı olabilir.
- Yetki problemi olabilir.
"""