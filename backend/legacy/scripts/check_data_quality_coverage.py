from datetime import datetime, date
from collections import Counter, defaultdict

from db import get_connection


PLAYER_TABLE = "unified_players"

RELATED_TABLES = [
    "unified_player_market_values",
    "unified_player_season_stats",
    "unified_player_team_history",
    "unified_external_mappings",
    "unified_data_sources",
    "unified_teams",
]


def print_section(title):
    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)


def fetch_all(cursor, sql, params=None):
    cursor.execute(sql, params or [])
    columns = [description[0] for description in cursor.description]
    rows = cursor.fetchall()

    result = []

    for row in rows:
        item = {}

        for index, column in enumerate(columns):
            item[column] = row[index]

        result.append(item)

    return result


def table_exists(cursor, table_name):
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name = %s
        )
        """,
        [table_name],
    )

    return bool(cursor.fetchone()[0])


def get_table_columns(cursor, table_name):
    rows = fetch_all(
        cursor,
        """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = %s
        ORDER BY ordinal_position
        """,
        [table_name],
    )

    return {
        row["column_name"]: row["data_type"]
        for row in rows
    }


def safe_table_count(cursor, table_name):
    try:
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        return cursor.fetchone()[0]
    except Exception as exc:
        return f"HATA: {exc}"


def normalize_text(value):
    if value is None:
        return ""

    return str(value).strip().lower()


def parse_birth_date(value):
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    supported_formats = [
        "%Y-%m-%d",
        "%d.%m.%Y",
        "%d/%m/%Y",
        "%Y/%m/%d",
    ]

    for date_format in supported_formats:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            pass

    return None


def calculate_age(birth_date):
    if not birth_date:
        return None

    today = date.today()

    age = today.year - birth_date.year

    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1

    return age


def classify_age(age):
    if age is None:
        return "Yaş bilinmiyor"

    if age < 18:
        return "18 altı"

    if age <= 21:
        return "18-21"

    if age <= 26:
        return "22-26"

    if age <= 30:
        return "27-30"

    if age <= 34:
        return "31-34"

    return "35+"


def classify_position(primary_position, detailed_position):
    primary = normalize_text(primary_position)
    detailed = normalize_text(detailed_position)

    combined = f"{primary} {detailed}".strip()

    if not combined:
        return "Pozisyon eksik"

    if "sportmonks_position" in combined or "sportmonks_detailed_position" in combined:
        return "Kod formatlı pozisyon"

    broad_positions = {
        "attack",
        "midfield",
        "defender",
        "goalkeeper",
    }

    if primary in broad_positions and detailed in broad_positions:
        return "Çok genel pozisyon"

    if primary in broad_positions and not detailed:
        return "Çok genel pozisyon"

    if primary in broad_positions and detailed:
        return "Genel + detaylı pozisyon"

    return "Standart/spesifik pozisyon"


def find_first_existing_column(columns, candidates):
    for candidate in candidates:
        if candidate in columns:
            return candidate

    return None


def count_distinct_players_in_related_table(cursor, table_name):
    if not table_exists(cursor, table_name):
        return {
            "exists": False,
            "table_count": 0,
            "player_column": None,
            "distinct_players": 0,
            "message": "Tablo yok.",
        }

    columns = get_table_columns(cursor, table_name)

    player_column = find_first_existing_column(
        columns,
        [
            "player_id",
            "unified_player_id",
            "unified_entity_id",
        ],
    )

    table_count = safe_table_count(cursor, table_name)

    if not player_column:
        return {
            "exists": True,
            "table_count": table_count,
            "player_column": None,
            "distinct_players": 0,
            "message": "Oyuncu id kolonu bulunamadı.",
        }

    where_sql = ""

    if table_name == "unified_external_mappings":
        if "entity_type" in columns:
            where_sql = "WHERE entity_type = 'player'"

    try:
        cursor.execute(
            f"""
            SELECT COUNT(DISTINCT {player_column})
            FROM {table_name}
            {where_sql}
            """
        )
        distinct_players = cursor.fetchone()[0]
    except Exception as exc:
        return {
            "exists": True,
            "table_count": table_count,
            "player_column": player_column,
            "distinct_players": 0,
            "message": f"HATA: {exc}",
        }

    return {
        "exists": True,
        "table_count": table_count,
        "player_column": player_column,
        "distinct_players": distinct_players,
        "message": "OK",
    }


def count_players_with_positive_minutes(cursor):
    table_name = "unified_player_season_stats"

    if not table_exists(cursor, table_name):
        return {
            "exists": False,
            "minutes_column": None,
            "players_with_minutes": 0,
            "message": "Performans tablosu yok.",
        }

    columns = get_table_columns(cursor, table_name)

    player_column = find_first_existing_column(
        columns,
        [
            "player_id",
            "unified_player_id",
        ],
    )

    minutes_column = find_first_existing_column(
        columns,
        [
            "total_minutes",
            "minutes",
            "minutes_played",
            "played_minutes",
        ],
    )

    if not player_column or not minutes_column:
        return {
            "exists": True,
            "minutes_column": minutes_column,
            "players_with_minutes": 0,
            "message": "player_id veya dakika kolonu bulunamadı.",
        }

    try:
        cursor.execute(
            f"""
            SELECT COUNT(DISTINCT {player_column})
            FROM {table_name}
            WHERE COALESCE({minutes_column}, 0) > 0
            """
        )

        players_with_minutes = cursor.fetchone()[0]

        return {
            "exists": True,
            "minutes_column": minutes_column,
            "players_with_minutes": players_with_minutes,
            "message": "OK",
        }

    except Exception as exc:
        return {
            "exists": True,
            "minutes_column": minutes_column,
            "players_with_minutes": 0,
            "message": f"HATA: {exc}",
        }


def count_transfermarkt_players(cursor):
    if not table_exists(cursor, "unified_external_mappings"):
        return {
            "players": 0,
            "message": "unified_external_mappings tablosu yok.",
        }

    if not table_exists(cursor, "unified_data_sources"):
        return {
            "players": 0,
            "message": "unified_data_sources tablosu yok.",
        }

    mapping_columns = get_table_columns(cursor, "unified_external_mappings")
    source_columns = get_table_columns(cursor, "unified_data_sources")

    player_column = find_first_existing_column(
        mapping_columns,
        [
            "unified_entity_id",
            "player_id",
            "unified_player_id",
        ],
    )

    if not player_column:
        return {
            "players": 0,
            "message": "Oyuncu id kolonu bulunamadı.",
        }

    if "source_id" not in mapping_columns:
        return {
            "players": 0,
            "message": "source_id kolonu yok.",
        }

    if "source_code" not in source_columns:
        return {
            "players": 0,
            "message": "source_code kolonu yok.",
        }

    entity_filter = ""

    if "entity_type" in mapping_columns:
        entity_filter = "AND em.entity_type = 'player'"

    try:
        cursor.execute(
            f"""
            SELECT COUNT(DISTINCT em.{player_column})
            FROM unified_external_mappings em
            JOIN unified_data_sources ds ON ds.id = em.source_id
            WHERE UPPER(COALESCE(ds.source_code, '')) LIKE '%TRANSFERMARKT%'
            {entity_filter}
            """
        )

        players = cursor.fetchone()[0]

        return {
            "players": players,
            "message": "OK",
        }

    except Exception as exc:
        return {
            "players": 0,
            "message": f"HATA: {exc}",
        }


def percentage(value, total):
    if not total:
        return "0.00%"

    return f"{(value / total) * 100:.2f}%"


def main():
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        print_section("1) Tablo varlık kontrolü")

        all_tables = [PLAYER_TABLE] + RELATED_TABLES

        for table_name in all_tables:
            exists = table_exists(cursor, table_name)

            if exists:
                count = safe_table_count(cursor, table_name)
                print(f"{table_name}: VAR | satır sayısı: {count}")
            else:
                print(f"{table_name}: YOK")

        if not table_exists(cursor, PLAYER_TABLE):
            print("unified_players tablosu yok. Rapor üretilemedi.")
            return

        player_columns = get_table_columns(cursor, PLAYER_TABLE)

        print_section("2) unified_players kolonları")

        for column_name, data_type in player_columns.items():
            print(f"{column_name} | {data_type}")

        required_columns = [
            "id",
            "player_name",
            "display_name",
            "date_of_birth",
            "primary_position",
            "detailed_position",
            "data_quality_level",
        ]

        print_section("3) Temel kolon kontrolü")

        for column_name in required_columns:
            status = "VAR" if column_name in player_columns else "YOK"
            print(f"{column_name}: {status}")

        select_columns = [
            "id",
        ]

        for column_name in [
            "player_name",
            "display_name",
            "date_of_birth",
            "primary_position",
            "detailed_position",
            "data_quality_level",
        ]:
            if column_name in player_columns:
                select_columns.append(column_name)

        select_sql = ", ".join(select_columns)

        players = fetch_all(
            cursor,
            f"""
            SELECT {select_sql}
            FROM {PLAYER_TABLE}
            ORDER BY id ASC
            """
        )

        total_players = len(players)

        print_section("4) Genel oyuncu kapsama özeti")
        print(f"Toplam oyuncu: {total_players}")

        age_counter = Counter()
        position_counter = Counter()
        data_quality_counter = Counter()

        missing_name_count = 0
        missing_birth_date_count = 0
        invalid_birth_date_count = 0
        missing_position_count = 0
        sportmonks_position_count = 0
        broad_position_count = 0
        players_35_plus = 0

        duplicate_name_map = defaultdict(list)

        for player in players:
            player_id = player.get("id")
            player_name = player.get("player_name")
            display_name = player.get("display_name")
            date_of_birth = player.get("date_of_birth")
            primary_position = player.get("primary_position")
            detailed_position = player.get("detailed_position")
            data_quality_level = player.get("data_quality_level")

            main_name = player_name or display_name

            if not normalize_text(main_name):
                missing_name_count += 1
            else:
                duplicate_name_map[normalize_text(main_name)].append(player_id)

            birth_date = parse_birth_date(date_of_birth)

            if not normalize_text(date_of_birth):
                missing_birth_date_count += 1
            elif not birth_date:
                invalid_birth_date_count += 1

            age = calculate_age(birth_date)
            age_group = classify_age(age)
            age_counter[age_group] += 1

            if age is not None and age >= 35:
                players_35_plus += 1

            position_class = classify_position(primary_position, detailed_position)
            position_counter[position_class] += 1

            if position_class == "Pozisyon eksik":
                missing_position_count += 1

            if position_class == "Kod formatlı pozisyon":
                sportmonks_position_count += 1

            if position_class == "Çok genel pozisyon":
                broad_position_count += 1

            if data_quality_level is None:
                data_quality_counter["Veri kalitesi boş"] += 1
            else:
                data_quality_counter[str(data_quality_level)] += 1

        duplicate_groups = {
            name: ids
            for name, ids in duplicate_name_map.items()
            if len(ids) > 1
        }

        print(f"İsim eksik oyuncu: {missing_name_count} | {percentage(missing_name_count, total_players)}")
        print(f"Doğum tarihi eksik oyuncu: {missing_birth_date_count} | {percentage(missing_birth_date_count, total_players)}")
        print(f"Doğum tarihi geçersiz format: {invalid_birth_date_count} | {percentage(invalid_birth_date_count, total_players)}")
        print(f"Pozisyon eksik oyuncu: {missing_position_count} | {percentage(missing_position_count, total_players)}")
        print(f"Kod formatlı pozisyon: {sportmonks_position_count} | {percentage(sportmonks_position_count, total_players)}")
        print(f"Çok genel pozisyon: {broad_position_count} | {percentage(broad_position_count, total_players)}")
        print(f"35 yaş üstü oyuncu: {players_35_plus} | {percentage(players_35_plus, total_players)}")
        print(f"Duplicate isim grubu: {len(duplicate_groups)}")

        print_section("5) Yaş dağılımı")

        for group_name, count in age_counter.most_common():
            print(f"{group_name}: {count} | {percentage(count, total_players)}")

        print_section("6) Pozisyon kalite dağılımı")

        for group_name, count in position_counter.most_common():
            print(f"{group_name}: {count} | {percentage(count, total_players)}")

        print_section("7) Veri kalitesi dağılımı")

        for group_name, count in data_quality_counter.most_common():
            print(f"{group_name}: {count} | {percentage(count, total_players)}")

        print_section("8) İlişkili veri tabloları kapsama oranları")

        related_table_results = {}

        for table_name in [
            "unified_player_market_values",
            "unified_player_season_stats",
            "unified_player_team_history",
            "unified_external_mappings",
        ]:
            result = count_distinct_players_in_related_table(cursor, table_name)
            related_table_results[table_name] = result

            print(f"\n{table_name}")
            print(f"Tablo var mı: {result['exists']}")
            print(f"Satır sayısı: {result['table_count']}")
            print(f"Oyuncu kolonu: {result['player_column']}")
            print(f"Distinct oyuncu: {result['distinct_players']} | {percentage(result['distinct_players'], total_players)}")
            print(f"Mesaj: {result['message']}")

        print_section("9) Performans dakikası kapsaması")

        minutes_result = count_players_with_positive_minutes(cursor)

        print(f"Tablo var mı: {minutes_result['exists']}")
        print(f"Dakika kolonu: {minutes_result['minutes_column']}")
        print(
            "Dakika verisi olan oyuncu: "
            f"{minutes_result['players_with_minutes']} | "
            f"{percentage(minutes_result['players_with_minutes'], total_players)}"
        )
        print(f"Mesaj: {minutes_result['message']}")

        print_section("10) Transfermarkt kaynak kapsaması")

        transfermarkt_result = count_transfermarkt_players(cursor)

        print(
            "Transfermarkt kaynaklı oyuncu: "
            f"{transfermarkt_result['players']} | "
            f"{percentage(transfermarkt_result['players'], total_players)}"
        )
        print(f"Mesaj: {transfermarkt_result['message']}")

        print_section("11) Duplicate isimlerden ilk 30 örnek")

        shown_duplicate_count = 0

        for name, ids in list(duplicate_groups.items())[:30]:
            print(f"{name} -> {ids}")
            shown_duplicate_count += 1

        if shown_duplicate_count == 0:
            print("Duplicate isim bulunmadı.")

        print_section("12) İlk 30 adet 35 yaş üstü oyuncu")

        old_players = []

        for player in players:
            birth_date = parse_birth_date(player.get("date_of_birth"))
            age = calculate_age(birth_date)

            if age is not None and age >= 35:
                old_players.append({
                    "id": player.get("id"),
                    "name": player.get("player_name") or player.get("display_name"),
                    "age": age,
                    "primary_position": player.get("primary_position"),
                    "detailed_position": player.get("detailed_position"),
                    "data_quality_level": player.get("data_quality_level"),
                })

        old_players.sort(key=lambda item: item["age"], reverse=True)

        for player in old_players[:30]:
            print(player)

        print_section("13) Otomatik risk özeti")

        risks = []

        if missing_birth_date_count / total_players > 0.2:
            risks.append("Doğum tarihi eksikliği yüksek.")

        if sportmonks_position_count / total_players > 0.05:
            risks.append("Kod formatlı pozisyon oranı dikkat gerektiriyor.")

        if broad_position_count / total_players > 0.3:
            risks.append("Çok genel pozisyon oranı yüksek.")

        if players_35_plus / total_players > 0.1:
            risks.append("35 yaş üstü oyuncu oranı yüksek; aktiflik filtresi gerekli.")

        if len(duplicate_groups) > 50:
            risks.append("Duplicate isim grubu yüksek; eşleştirme/tekilleştirme gerekli.")

        if related_table_results.get("unified_player_market_values", {}).get("distinct_players", 0) / total_players < 0.5:
            risks.append("Piyasa değeri kapsaması düşük olabilir.")

        if minutes_result["players_with_minutes"] / total_players < 0.5:
            risks.append("Performans dakika kapsaması düşük olabilir.")

        if transfermarkt_result["players"] / total_players < 0.5:
            risks.append("Transfermarkt kaynak kapsaması düşük olabilir.")

        if not risks:
            print("Otomatik risk eşiğine göre büyük problem görünmüyor.")
        else:
            for index, risk in enumerate(risks, start=1):
                print(f"{index}. {risk}")

    except Exception as exc:
        print("HATA:", exc)

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


if __name__ == "__main__":
    main()