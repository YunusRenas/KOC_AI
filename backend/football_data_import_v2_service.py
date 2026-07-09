import os
import csv
from datetime import datetime

from db import get_connection
from football_data_model_v2_service import futbolcu_veri_modeli_v2_kur_ve_kontrol_et


# ============================================================
# KOÇ AI - FUTBOLCU VERİ MODELİ V2 IMPORT SİSTEMİ
# ============================================================
# Bu dosya şunları yapar:
# 1. CSV import şablonları oluşturur.
# 2. Kullanıcının doldurduğu CSV dosyalarını okur.
# 3. Oyuncu adından player_id bulur.
# 4. Yeni V2 tablolarına veri aktarır.
# ============================================================


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

def safe_text(value, default=""):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def safe_int(value, default=0):
    try:
        value = safe_text(value, "")

        if value == "":
            return default

        return int(float(value))
    except:
        return default


def safe_float(value, default=None):
    try:
        value = safe_text(value, "")

        if value == "":
            return default

        value = value.replace(",", ".")

        return float(value)
    except:
        return default


def safe_bool(value, default=False):
    value = safe_text(value, "").lower()

    if value in ["true", "1", "yes", "evet", "e", "var"]:
        return True

    if value in ["false", "0", "no", "hayır", "hayir", "h", "yok"]:
        return False

    return default


def safe_date(value):
    value = safe_text(value, "")

    if value == "":
        return None

    # Beklenen format: YYYY-MM-DD
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except:
        return None


def temiz_none(value):
    value = safe_text(value, "")

    if value == "":
        return None

    return value


def proje_klasoru_getir():
    backend_klasoru = os.path.dirname(os.path.abspath(__file__))
    proje_klasoru = os.path.dirname(backend_klasoru)
    return proje_klasoru


def data_klasoru_getir():
    klasor = os.path.join(
        proje_klasoru_getir(),
        "data"
    )

    os.makedirs(klasor, exist_ok=True)

    return klasor


def template_klasoru_getir():
    klasor = os.path.join(
        data_klasoru_getir(),
        "v2_import_templates"
    )

    os.makedirs(klasor, exist_ok=True)

    return klasor


def import_klasoru_getir():
    klasor = os.path.join(
        data_klasoru_getir(),
        "v2_imports"
    )

    os.makedirs(klasor, exist_ok=True)

    return klasor


def csv_yaz(path, headers, rows=None):
    if rows is None:
        rows = []

    with open(path, "w", encoding="utf-8-sig", newline="") as csvfile:
        writer = csv.DictWriter(
            csvfile,
            fieldnames=headers
        )

        writer.writeheader()

        for row in rows:
            writer.writerow(row)


def csv_oku(path):
    rows = []

    if not os.path.exists(path):
        return rows

    with open(path, "r", encoding="utf-8-sig", newline="") as csvfile:
        reader = csv.DictReader(csvfile)

        for row in reader:
            rows.append(row)

    return rows


# ============================================================
# OYUNCU BULMA
# ============================================================

def oyuncu_id_bul(cursor, player_name):
    player_name = safe_text(player_name, "")

    if player_name == "":
        return None

    # Önce tam eşleşme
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

    # Sonra parçalı eşleşme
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
# ŞABLON OLUŞTURMA
# ============================================================

def v2_import_sablonlarini_olustur():
    template_dir = template_klasoru_getir()
    import_dir = import_klasoru_getir()

    sablonlar = []

    definitions = [
        {
            "file": "player_positions.csv",
            "headers": [
                "player_name",
                "primary_position",
                "secondary_position",
                "position_group",
                "role_name",
                "preferred_foot"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "primary_position": "RW",
                "secondary_position": "ST",
                "position_group": "winger",
                "role_name": "Inside Forward",
                "preferred_foot": "Left"
            }
        },
        {
            "file": "player_contracts.csv",
            "headers": [
                "player_name",
                "club_name",
                "contract_start",
                "contract_end",
                "weekly_wage_eur",
                "yearly_wage_eur",
                "release_clause_eur",
                "estimated_transfer_fee_eur",
                "agent_name",
                "source",
                "notes"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "club_name": "Liverpool",
                "contract_start": "2022-07-01",
                "contract_end": "2025-06-30",
                "weekly_wage_eur": "",
                "yearly_wage_eur": "",
                "release_clause_eur": "",
                "estimated_transfer_fee_eur": "",
                "agent_name": "",
                "source": "Manual",
                "notes": "Gerçek veriyle doldur."
            }
        },
        {
            "file": "player_market_values.csv",
            "headers": [
                "player_name",
                "value_date",
                "market_value_eur",
                "estimated_transfer_fee_eur",
                "source",
                "notes"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "value_date": "2025-06-01",
                "market_value_eur": "",
                "estimated_transfer_fee_eur": "",
                "source": "Manual",
                "notes": "Gerçek piyasa değeri gir."
            }
        },
        {
            "file": "player_injuries.csv",
            "headers": [
                "player_name",
                "injury_type",
                "body_part",
                "start_date",
                "end_date",
                "days_missed",
                "matches_missed",
                "severity",
                "recurrence_flag",
                "source",
                "notes"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "injury_type": "Hamstring",
                "body_part": "Thigh",
                "start_date": "2024-01-20",
                "end_date": "2024-02-10",
                "days_missed": "21",
                "matches_missed": "4",
                "severity": "medium",
                "recurrence_flag": "false",
                "source": "Manual",
                "notes": "Örnek format. Gerçek veriyle değiştir."
            }
        },
        {
            "file": "player_physical_profiles.csv",
            "headers": [
                "player_name",
                "height_cm",
                "weight_kg",
                "dominant_foot",
                "speed_score",
                "stamina_score",
                "strength_score",
                "agility_score",
                "jumping_score",
                "injury_resilience_score",
                "source",
                "notes"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "height_cm": "",
                "weight_kg": "",
                "dominant_foot": "Left",
                "speed_score": "",
                "stamina_score": "",
                "strength_score": "",
                "agility_score": "",
                "jumping_score": "",
                "injury_resilience_score": "",
                "source": "Manual",
                "notes": "0-100 arası skorlar girilebilir."
            }
        },
        {
            "file": "player_discipline.csv",
            "headers": [
                "player_name",
                "season",
                "competition",
                "yellow_cards",
                "red_cards",
                "fouls_committed",
                "fouls_drawn",
                "suspensions",
                "notes"
            ],
            "example": {
                "player_name": "Virgil van Dijk",
                "season": "2024/2025",
                "competition": "EPL",
                "yellow_cards": "",
                "red_cards": "",
                "fouls_committed": "",
                "fouls_drawn": "",
                "suspensions": "",
                "notes": "Gerçek disiplin verisi gir."
            }
        },
        {
            "file": "goalkeeper_stats.csv",
            "headers": [
                "player_name",
                "season",
                "competition",
                "appearances",
                "starts",
                "minutes_played",
                "goals_against",
                "saves",
                "save_percentage",
                "clean_sheets",
                "penalties_faced",
                "penalties_saved",
                "crosses_stopped",
                "sweeper_actions",
                "pass_accuracy",
                "long_pass_accuracy",
                "psxg",
                "psxg_minus_goals_allowed",
                "source"
            ],
            "example": {
                "player_name": "Alisson",
                "season": "2024/2025",
                "competition": "EPL",
                "appearances": "",
                "starts": "",
                "minutes_played": "",
                "goals_against": "",
                "saves": "",
                "save_percentage": "",
                "clean_sheets": "",
                "penalties_faced": "",
                "penalties_saved": "",
                "crosses_stopped": "",
                "sweeper_actions": "",
                "pass_accuracy": "",
                "long_pass_accuracy": "",
                "psxg": "",
                "psxg_minus_goals_allowed": "",
                "source": "Manual"
            }
        },
        {
            "file": "player_scout_notes.csv",
            "headers": [
                "player_name",
                "scout_name",
                "report_date",
                "match_context",
                "position_observed",
                "strengths",
                "weaknesses",
                "tactical_notes",
                "mental_notes",
                "physical_notes",
                "final_note",
                "scout_rating",
                "recommendation"
            ],
            "example": {
                "player_name": "Mohamed Salah",
                "scout_name": "Yunus",
                "report_date": "2026-01-01",
                "match_context": "Liverpool vs Example",
                "position_observed": "RW",
                "strengths": "Bitiricilik, hız, topsuz koşu",
                "weaknesses": "Yaş profili izlenmeli",
                "tactical_notes": "Gegenpress ve geçiş hücumuna uygun",
                "mental_notes": "Lider profil",
                "physical_notes": "Patlayıcılık güçlü",
                "final_note": "Gerçek scout notu ile doldur.",
                "scout_rating": "8.0",
                "recommendation": "watch"
            }
        }
    ]

    for item in definitions:
        blank_path = os.path.join(
            template_dir,
            item["file"]
        )

        example_path = os.path.join(
            template_dir,
            item["file"].replace(".csv", "_example.csv")
        )

        import_path = os.path.join(
            import_dir,
            item["file"]
        )

        csv_yaz(
            blank_path,
            item["headers"],
            []
        )

        csv_yaz(
            example_path,
            item["headers"],
            [item["example"]]
        )

        # Import klasörüne sadece boş dosya oluşturuyoruz.
        # Kullanıcı gerçek veriyi buraya girecek.
        if not os.path.exists(import_path):
            csv_yaz(
                import_path,
                item["headers"],
                []
            )

        sablonlar.append(
            {
                "file": item["file"],
                "blank_path": blank_path,
                "example_path": example_path,
                "import_path": import_path
            }
        )

    rapor = f"""
========================================
      KOÇ AI V2 IMPORT ŞABLONLARI
========================================

Şablon klasörü:
{template_dir}

Import klasörü:
{import_dir}

Oluşturulan dosyalar:
"""

    for item in sablonlar:
        rapor += f"""
Dosya: {item['file']}
Boş Şablon:
{item['blank_path']}
Örnek Şablon:
{item['example_path']}
Doldurulacak Import Dosyası:
{item['import_path']}
"""

    rapor += """
========================================
KULLANIM
========================================

1. data/v2_imports klasörünü aç.
2. İlgili CSV dosyasını doldur.
3. player_name alanına veritabanındaki oyuncu adını yaz.
4. Tarih alanlarını YYYY-MM-DD formatında yaz.
5. Programdan 57. menüyü tekrar çalıştırıp import seçeneğini kullan.

Önemli:
- Örnek dosyalardaki veriler gerçek veri kabul edilmemelidir.
- Gerçek sakatlık, maaş, piyasa değeri gibi bilgileri kendin doldurmalısın.
- Oyuncu adı veritabanında bulunamazsa o satır atlanır.
"""

    return rapor


# ============================================================
# IMPORT FONKSİYONLARI
# ============================================================

def player_positions_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_positions (
                player_id,
                primary_position,
                secondary_position,
                position_group,
                role_name,
                preferred_foot,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (player_id)
            DO UPDATE SET
                primary_position = EXCLUDED.primary_position,
                secondary_position = EXCLUDED.secondary_position,
                position_group = EXCLUDED.position_group,
                role_name = EXCLUDED.role_name,
                preferred_foot = EXCLUDED.preferred_foot,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("primary_position")),
                temiz_none(row.get("secondary_position")),
                temiz_none(row.get("position_group")),
                temiz_none(row.get("role_name")),
                temiz_none(row.get("preferred_foot"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_contracts_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_contracts (
                player_id,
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
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("club_name")),
                safe_date(row.get("contract_start")),
                safe_date(row.get("contract_end")),
                safe_float(row.get("weekly_wage_eur")),
                safe_float(row.get("yearly_wage_eur")),
                safe_float(row.get("release_clause_eur")),
                safe_float(row.get("estimated_transfer_fee_eur")),
                temiz_none(row.get("agent_name")),
                temiz_none(row.get("source")),
                temiz_none(row.get("notes"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_market_values_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_market_values (
                player_id,
                value_date,
                market_value_eur,
                estimated_transfer_fee_eur,
                source,
                notes
            )
            VALUES (%s, %s, %s, %s, %s, %s);
            """,
            (
                oyuncu["id"],
                safe_date(row.get("value_date")),
                safe_float(row.get("market_value_eur")),
                safe_float(row.get("estimated_transfer_fee_eur")),
                temiz_none(row.get("source")),
                temiz_none(row.get("notes"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_injuries_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_injuries (
                player_id,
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
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("injury_type")),
                temiz_none(row.get("body_part")),
                safe_date(row.get("start_date")),
                safe_date(row.get("end_date")),
                safe_int(row.get("days_missed"), 0),
                safe_int(row.get("matches_missed"), 0),
                temiz_none(row.get("severity")),
                safe_bool(row.get("recurrence_flag"), False),
                temiz_none(row.get("source")),
                temiz_none(row.get("notes"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_physical_profiles_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_physical_profiles (
                player_id,
                height_cm,
                weight_kg,
                dominant_foot,
                speed_score,
                stamina_score,
                strength_score,
                agility_score,
                jumping_score,
                injury_resilience_score,
                source,
                notes,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (player_id)
            DO UPDATE SET
                height_cm = EXCLUDED.height_cm,
                weight_kg = EXCLUDED.weight_kg,
                dominant_foot = EXCLUDED.dominant_foot,
                speed_score = EXCLUDED.speed_score,
                stamina_score = EXCLUDED.stamina_score,
                strength_score = EXCLUDED.strength_score,
                agility_score = EXCLUDED.agility_score,
                jumping_score = EXCLUDED.jumping_score,
                injury_resilience_score = EXCLUDED.injury_resilience_score,
                source = EXCLUDED.source,
                notes = EXCLUDED.notes,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (
                oyuncu["id"],
                safe_float(row.get("height_cm")),
                safe_float(row.get("weight_kg")),
                temiz_none(row.get("dominant_foot")),
                safe_float(row.get("speed_score")),
                safe_float(row.get("stamina_score")),
                safe_float(row.get("strength_score")),
                safe_float(row.get("agility_score")),
                safe_float(row.get("jumping_score")),
                safe_float(row.get("injury_resilience_score")),
                temiz_none(row.get("source")),
                temiz_none(row.get("notes"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_discipline_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_discipline (
                player_id,
                season,
                competition,
                yellow_cards,
                red_cards,
                fouls_committed,
                fouls_drawn,
                suspensions,
                notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (player_id, season, competition)
            DO UPDATE SET
                yellow_cards = EXCLUDED.yellow_cards,
                red_cards = EXCLUDED.red_cards,
                fouls_committed = EXCLUDED.fouls_committed,
                fouls_drawn = EXCLUDED.fouls_drawn,
                suspensions = EXCLUDED.suspensions,
                notes = EXCLUDED.notes;
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("season")),
                temiz_none(row.get("competition")),
                safe_int(row.get("yellow_cards"), 0),
                safe_int(row.get("red_cards"), 0),
                safe_int(row.get("fouls_committed"), 0),
                safe_int(row.get("fouls_drawn"), 0),
                safe_int(row.get("suspensions"), 0),
                temiz_none(row.get("notes"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def goalkeeper_stats_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO goalkeeper_stats (
                player_id,
                season,
                competition,
                appearances,
                starts,
                minutes_played,
                goals_against,
                saves,
                save_percentage,
                clean_sheets,
                penalties_faced,
                penalties_saved,
                crosses_stopped,
                sweeper_actions,
                pass_accuracy,
                long_pass_accuracy,
                psxg,
                psxg_minus_goals_allowed,
                source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (player_id, season, competition)
            DO UPDATE SET
                appearances = EXCLUDED.appearances,
                starts = EXCLUDED.starts,
                minutes_played = EXCLUDED.minutes_played,
                goals_against = EXCLUDED.goals_against,
                saves = EXCLUDED.saves,
                save_percentage = EXCLUDED.save_percentage,
                clean_sheets = EXCLUDED.clean_sheets,
                penalties_faced = EXCLUDED.penalties_faced,
                penalties_saved = EXCLUDED.penalties_saved,
                crosses_stopped = EXCLUDED.crosses_stopped,
                sweeper_actions = EXCLUDED.sweeper_actions,
                pass_accuracy = EXCLUDED.pass_accuracy,
                long_pass_accuracy = EXCLUDED.long_pass_accuracy,
                psxg = EXCLUDED.psxg,
                psxg_minus_goals_allowed = EXCLUDED.psxg_minus_goals_allowed,
                source = EXCLUDED.source;
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("season")),
                temiz_none(row.get("competition")),
                safe_int(row.get("appearances"), 0),
                safe_int(row.get("starts"), 0),
                safe_int(row.get("minutes_played"), 0),
                safe_int(row.get("goals_against"), 0),
                safe_int(row.get("saves"), 0),
                safe_float(row.get("save_percentage")),
                safe_int(row.get("clean_sheets"), 0),
                safe_int(row.get("penalties_faced"), 0),
                safe_int(row.get("penalties_saved"), 0),
                safe_int(row.get("crosses_stopped"), 0),
                safe_int(row.get("sweeper_actions"), 0),
                safe_float(row.get("pass_accuracy")),
                safe_float(row.get("long_pass_accuracy")),
                safe_float(row.get("psxg")),
                safe_float(row.get("psxg_minus_goals_allowed")),
                temiz_none(row.get("source"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


def player_scout_notes_import(cursor, path):
    rows = csv_oku(path)
    inserted = 0
    skipped = 0
    errors = []

    for i, row in enumerate(rows, start=2):
        oyuncu = oyuncu_id_bul(cursor, row.get("player_name"))

        if oyuncu is None:
            skipped += 1
            errors.append(f"{path} satır {i}: Oyuncu bulunamadı -> {row.get('player_name')}")
            continue

        cursor.execute(
            """
            INSERT INTO player_scout_notes (
                player_id,
                scout_name,
                report_date,
                match_context,
                position_observed,
                strengths,
                weaknesses,
                tactical_notes,
                mental_notes,
                physical_notes,
                final_note,
                scout_rating,
                recommendation
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                oyuncu["id"],
                temiz_none(row.get("scout_name")),
                safe_date(row.get("report_date")),
                temiz_none(row.get("match_context")),
                temiz_none(row.get("position_observed")),
                temiz_none(row.get("strengths")),
                temiz_none(row.get("weaknesses")),
                temiz_none(row.get("tactical_notes")),
                temiz_none(row.get("mental_notes")),
                temiz_none(row.get("physical_notes")),
                temiz_none(row.get("final_note")),
                safe_float(row.get("scout_rating")),
                temiz_none(row.get("recommendation"))
            )
        )

        inserted += 1

    return inserted, skipped, errors


# ============================================================
# TÜM IMPORTLARI ÇALIŞTIRMA
# ============================================================

def v2_import_dosyalari_tanimlari_getir():
    import_dir = import_klasoru_getir()

    return [
        {
            "name": "player_positions.csv",
            "path": os.path.join(import_dir, "player_positions.csv"),
            "function": player_positions_import
        },
        {
            "name": "player_contracts.csv",
            "path": os.path.join(import_dir, "player_contracts.csv"),
            "function": player_contracts_import
        },
        {
            "name": "player_market_values.csv",
            "path": os.path.join(import_dir, "player_market_values.csv"),
            "function": player_market_values_import
        },
        {
            "name": "player_injuries.csv",
            "path": os.path.join(import_dir, "player_injuries.csv"),
            "function": player_injuries_import
        },
        {
            "name": "player_physical_profiles.csv",
            "path": os.path.join(import_dir, "player_physical_profiles.csv"),
            "function": player_physical_profiles_import
        },
        {
            "name": "player_discipline.csv",
            "path": os.path.join(import_dir, "player_discipline.csv"),
            "function": player_discipline_import
        },
        {
            "name": "goalkeeper_stats.csv",
            "path": os.path.join(import_dir, "goalkeeper_stats.csv"),
            "function": goalkeeper_stats_import
        },
        {
            "name": "player_scout_notes.csv",
            "path": os.path.join(import_dir, "player_scout_notes.csv"),
            "function": player_scout_notes_import
        }
    ]


def v2_importlari_calistir():
    # Önce tabloların olduğundan emin oluyoruz.
    futbolcu_veri_modeli_v2_kur_ve_kontrol_et()

    conn = get_connection()

    genel_inserted = 0
    genel_skipped = 0
    genel_errors = []

    try:
        cursor = conn.cursor()

        rapor = f"""
========================================
      KOÇ AI V2 VERİ IMPORT RAPORU
========================================

Import klasörü:
{import_klasoru_getir()}

Sonuçlar:
"""

        for item in v2_import_dosyalari_tanimlari_getir():
            path = item["path"]

            if not os.path.exists(path):
                rapor += f"""
Dosya: {item['name']}
Durum: Bulunamadı, atlandı.
"""
                continue

            rows = csv_oku(path)

            if len(rows) == 0:
                rapor += f"""
Dosya: {item['name']}
Durum: Boş dosya, import yapılmadı.
"""
                continue

            inserted, skipped, errors = item["function"](
                cursor,
                path
            )

            genel_inserted += inserted
            genel_skipped += skipped
            genel_errors.extend(errors)

            rapor += f"""
Dosya: {item['name']}
Okunan Satır: {len(rows)}
Eklenen/Güncellenen: {inserted}
Atlanan: {skipped}
"""

        conn.commit()

        rapor += f"""

========================================
GENEL ÖZET
========================================

Toplam Eklenen/Güncellenen: {genel_inserted}
Toplam Atlanan: {genel_skipped}
Toplam Hata/Not: {len(genel_errors)}
"""

        if len(genel_errors) > 0:
            rapor += """
Hata / Not Detayları:
"""

            for error in genel_errors[:50]:
                rapor += f"- {error}\n"

            if len(genel_errors) > 50:
                rapor += f"- Daha fazla hata var. Toplam hata: {len(genel_errors)}\n"

        rapor += """
========================================
KULLANIM NOTU
========================================

Import sonrası analizlerde bu yeni veriler kullanılabilecek.

Sonraki adımlar:
58 - Pozisyon sınıflandırma motoru
59 - Pozisyon bazlı analiz ağırlık motoru
60 - Veri güven skoru v2
61 - Sakatlık riski motoru
62 - Sözleşme ve maliyet motoru
"""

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
      KOÇ AI V2 VERİ IMPORT RAPORU
========================================

Import sırasında hata oluştu:

{repr(e)}

Olası nedenler:
- CSV dosyasında kolon adı eksik olabilir.
- Tarih formatı YYYY-MM-DD değil olabilir.
- Sayısal alana metin yazılmış olabilir.
- PostgreSQL bağlantısı kapalı olabilir.
"""


# ============================================================
# ANA MENÜ RAPORU
# ============================================================

def futbolcu_v2_import_sistemi_calistir(islem="1"):
    if str(islem).strip() == "1":
        return v2_import_sablonlarini_olustur()

    if str(islem).strip() == "2":
        return v2_importlari_calistir()

    return """
Geçersiz seçim.

1 - CSV şablonlarını oluştur
2 - data/v2_imports klasöründeki CSV dosyalarını import et
"""