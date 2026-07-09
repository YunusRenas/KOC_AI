from db import get_connection


# ============================================================
# YARDIMCI FONKSİYONLAR
# ============================================================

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


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def per90(value, minutes):
    minutes = safe_float(minutes)

    if minutes <= 0:
        return 0

    return safe_float(value) / minutes * 90


def format_number(value, digit=2):
    try:
        return round(float(value), digit)
    except:
        return 0


# ============================================================
# VERİTABANI KOLON KONTROLÜ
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

    sonuc = cursor.fetchone()

    if sonuc is None:
        return False

    return bool(sonuc[0])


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

    sonuc = cursor.fetchall()

    kolonlar = set()

    for row in sonuc:
        kolonlar.add(row[0])

    return kolonlar


def ilk_uygun_kolon_expr(alias, kolonlar, adaylar, default_sql):
    for aday in adaylar:
        if aday in kolonlar:
            return f"{alias}.{aday}"

    return default_sql


def oyuncu_select_sorgusu_olustur(cursor):
    player_columns = tablo_kolonlarini_getir(cursor, "players")
    teams_exists = tablo_var_mi(cursor, "teams")

    age_expr = ilk_uygun_kolon_expr(
        "p",
        player_columns,
        ["age", "yas"],
        "NULL"
    )

    position_expr = ilk_uygun_kolon_expr(
        "p",
        player_columns,
        [
            "position",
            "primary_position",
            "main_position",
            "mevki",
            "pos"
        ],
        "NULL"
    )

    if "current_team_id" in player_columns and teams_exists:
        team_join = "LEFT JOIN teams t ON p.current_team_id = t.id"
        team_expr = "t.name"
    else:
        team_join = ""
        team_expr = ilk_uygun_kolon_expr(
            "p",
            player_columns,
            [
                "team",
                "team_name",
                "club",
                "club_name",
                "current_team"
            ],
            "NULL"
        )

    select_sql = f"""
        SELECT
            p.id,
            p.full_name,
            {age_expr} AS age,
            {position_expr} AS position,
            {team_expr} AS team_name,
            ps.season,
            ps.competition,
            ps.appearances,
            ps.minutes_played,
            ps.goals,
            ps.assists,
            ps.shots,
            ps.shots_on_target,
            ps.key_passes,
            ps.successful_dribbles,
            ps.pass_accuracy,
            ps.tackles,
            ps.interceptions,
            ps.clearances,
            ps.aerial_duels_won,
            ps.xg,
            ps.xa
        FROM player_stats ps
        JOIN players p ON ps.player_id = p.id
        {team_join}
    """

    return select_sql


# ============================================================
# OYUNCU ARAMA
# ============================================================

def oyuncu_arama_sonuclari_getir(
    arama_metni,
    season=None,
    competition=None,
    limit=10
):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        base_select = oyuncu_select_sorgusu_olustur(cursor)

        def sorgula(filtre_kullan=True):
            params = []
            where_parts = []

            where_parts.append("LOWER(p.full_name) LIKE LOWER(%s)")
            params.append("%" + arama_metni + "%")

            if filtre_kullan and season is not None and str(season).strip() != "":
                where_parts.append("ps.season = %s")
                params.append(season)

            if filtre_kullan and competition is not None and str(competition).strip() != "":
                where_parts.append("ps.competition = %s")
                params.append(competition)

            params.append(arama_metni)
            params.append(limit * 8)

            sql = (
                base_select
                + """
                WHERE """
                + " AND ".join(where_parts)
                + """
                ORDER BY
                    CASE
                        WHEN LOWER(TRIM(p.full_name)) = LOWER(TRIM(%s)) THEN 0
                        ELSE 1
                    END,
                    CASE
                        WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                        ELSE 1
                    END,
                    ps.minutes_played DESC
                LIMIT %s;
                """
            )

            cursor.execute(sql, tuple(params))
            return cursor.fetchall()

        rows = sorgula(filtre_kullan=True)
        filtre_notu = "İstenen filtrelerle arama yapıldı."

        if len(rows) == 0 and (
            season is not None or competition is not None
        ):
            rows = sorgula(filtre_kullan=False)
            filtre_notu = "İstenen sezon/lig filtresinde sonuç bulunamadı; genel arama sonucu gösteriliyor."

        cursor.close()

        oyuncular = []
        eklenen_player_id = set()

        for row in rows:
            (
                player_id,
                full_name,
                age,
                position,
                team_name,
                found_season,
                found_competition,
                appearances,
                minutes,
                goals,
                assists,
                shots,
                shots_on_target,
                key_passes,
                successful_dribbles,
                pass_accuracy,
                tackles,
                interceptions,
                clearances,
                aerial_duels_won,
                xg,
                xa
            ) = row

            if player_id in eklenen_player_id:
                continue

            eklenen_player_id.add(player_id)

            minutes = safe_float(minutes)
            goals = safe_float(goals)
            assists = safe_float(assists)
            xg = safe_float(xg)
            xa = safe_float(xa)

            oyuncular.append(
                {
                    "id": player_id,
                    "full_name": safe_text(full_name),
                    "age": safe_int(age, 0),
                    "position": safe_text(position, "Unknown"),
                    "team": safe_text(team_name),
                    "season": safe_text(found_season),
                    "competition": safe_text(found_competition),
                    "appearances": safe_int(appearances, 0),
                    "minutes": minutes,
                    "goals": goals,
                    "assists": assists,
                    "shots": safe_float(shots),
                    "shots_on_target": safe_float(shots_on_target),
                    "key_passes": safe_float(key_passes),
                    "successful_dribbles": safe_float(successful_dribbles),
                    "pass_accuracy": safe_float(pass_accuracy),
                    "tackles": safe_float(tackles),
                    "interceptions": safe_float(interceptions),
                    "clearances": safe_float(clearances),
                    "aerial_duels_won": safe_float(aerial_duels_won),
                    "xg": xg,
                    "xa": xa,
                    "goals_90": per90(goals, minutes),
                    "assists_90": per90(assists, minutes),
                    "xg_90": per90(xg, minutes),
                    "xa_90": per90(xa, minutes),
                    "goal_contribution_90": per90(goals + assists, minutes),
                    "goal_minus_xg": goals - xg,
                    "assist_minus_xa": assists - xa
                }
            )

            if len(oyuncular) >= limit:
                break

        return {
            "players": oyuncular,
            "note": filtre_notu
        }

    except Exception as e:
        print("Oyuncu arama yapılırken hata oluştu:")
        print(repr(e))
        return {
            "players": [],
            "note": "Arama sırasında hata oluştu."
        }

    finally:
        conn.close()


# ============================================================
# OYUNCUNUN TÜM VERİ KAYITLARI
# ============================================================

def oyuncu_istatistik_kayitlarini_getir(player_id, limit=5):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                season,
                competition,
                appearances,
                minutes_played,
                goals,
                assists,
                xg,
                xa
            FROM player_stats
            WHERE player_id = %s
            ORDER BY
                CASE
                    WHEN COALESCE(xg, 0) > 0 OR COALESCE(xa, 0) > 0 THEN 0
                    ELSE 1
                END,
                minutes_played DESC
            LIMIT %s;
            """,
            (player_id, limit)
        )

        rows = cursor.fetchall()
        cursor.close()

        kayitlar = []

        for row in rows:
            (
                season,
                competition,
                appearances,
                minutes,
                goals,
                assists,
                xg,
                xa
            ) = row

            minutes = safe_float(minutes)
            goals = safe_float(goals)
            assists = safe_float(assists)
            xg = safe_float(xg)
            xa = safe_float(xa)

            kayitlar.append(
                {
                    "season": safe_text(season),
                    "competition": safe_text(competition),
                    "appearances": safe_int(appearances, 0),
                    "minutes": minutes,
                    "goals": goals,
                    "assists": assists,
                    "xg": xg,
                    "xa": xa,
                    "goals_90": per90(goals, minutes),
                    "assists_90": per90(assists, minutes),
                    "xg_90": per90(xg, minutes),
                    "xa_90": per90(xa, minutes),
                    "goal_contribution_90": per90(goals + assists, minutes)
                }
            )

        return kayitlar

    except Exception as e:
        print("Oyuncu istatistik kayıtları alınırken hata oluştu:")
        print(repr(e))
        return []

    finally:
        conn.close()


# ============================================================
# YORUM OLUŞTURMA
# ============================================================

def oyuncu_kisa_yorum_olustur(oyuncu):
    xg_90 = safe_float(oyuncu.get("xg_90"))
    xa_90 = safe_float(oyuncu.get("xa_90"))
    contribution_90 = safe_float(oyuncu.get("goal_contribution_90"))
    minutes = safe_float(oyuncu.get("minutes"))

    yorumlar = []

    if minutes >= 2500:
        yorumlar.append("yüksek dakika almış ve veri güvenilirliği güçlü")
    elif minutes >= 1000:
        yorumlar.append("yeterli dakika örneklemine sahip")
    else:
        yorumlar.append("dakika örneklemi sınırlı olabilir")

    if xg_90 >= 0.35:
        yorumlar.append("güçlü gol tehdidi taşıyor")
    elif xg_90 >= 0.18:
        yorumlar.append("orta seviye gol tehdidi var")

    if xa_90 >= 0.18:
        yorumlar.append("yaratıcılık tarafı güçlü")
    elif xa_90 >= 0.10:
        yorumlar.append("yaratıcılık katkısı izlenebilir")

    if contribution_90 >= 0.70:
        yorumlar.append("elit skor katkısı profiline yakın")
    elif contribution_90 >= 0.40:
        yorumlar.append("iyi skor katkısı üretiyor")

    if len(yorumlar) == 0:
        return "Oyuncu için net profil yorumu üretmek için veri sınırlı."

    return ", ".join(yorumlar) + "."


# ============================================================
# RAPOR
# ============================================================

def oyuncu_arama_raporu_olustur(
    arama_metni,
    season=None,
    competition=None,
    limit=10
):
    arama_metni = safe_text(arama_metni, "")

    if arama_metni == "":
        return "Arama metni boş olamaz."

    sonuc = oyuncu_arama_sonuclari_getir(
        arama_metni,
        season,
        competition,
        limit
    )

    oyuncular = sonuc["players"]
    not_metni = sonuc["note"]

    sezon_text = safe_text(season, "Tüm sezonlar")
    lig_text = safe_text(competition, "Tüm ligler")

    rapor = f"""
========================================
      KOÇ AI OYUNCU ARAMA VE VERİ ÖZETİ
========================================

Arama Metni: {arama_metni}
Sezon Filtresi: {sezon_text}
Lig Filtresi: {lig_text}
Sonuç Sayısı: {len(oyuncular)}
Not: {not_metni}

========================================
1. ARAMA SONUÇLARI
========================================
"""

    if len(oyuncular) == 0:
        rapor += """
Oyuncu bulunamadı.

Deneyebileceğin şeyler:
- Sadece soyadı yaz: salah, haaland, palmer
- Sezon ve lig filtresini boş bırak
- Oyuncu adını daha kısa yaz
"""
        return rapor

    for sira, oyuncu in enumerate(oyuncular, start=1):
        rapor += f"""
{sira}. Oyuncu: {oyuncu['full_name']}
ID: {oyuncu['id']}
Takım: {oyuncu['team']}
Yaş: {oyuncu['age']}
Mevki: {oyuncu['position']}
En Uygun Veri: {oyuncu['season']} - {oyuncu['competition']}

Temel Veriler:
- Maç: {oyuncu['appearances']}
- Dakika: {int(oyuncu['minutes'])}
- Gol: {int(oyuncu['goals'])}
- Asist: {int(oyuncu['assists'])}
- xG: {format_number(oyuncu['xg'])}
- xA: {format_number(oyuncu['xa'])}

90 Dakika Verileri:
- Gol / 90: {format_number(oyuncu['goals_90'])}
- Asist / 90: {format_number(oyuncu['assists_90'])}
- xG / 90: {format_number(oyuncu['xg_90'])}
- xA / 90: {format_number(oyuncu['xa_90'])}
- Gol Katkısı / 90: {format_number(oyuncu['goal_contribution_90'])}

Profil Yorumu:
- {oyuncu_kisa_yorum_olustur(oyuncu)}

Kullanım:
- 17, 24 veya diğer menülerde oyuncu adını şöyle yaz:
  {oyuncu['full_name']}
"""

        kayitlar = oyuncu_istatistik_kayitlarini_getir(
            oyuncu["id"],
            limit=3
        )

        if len(kayitlar) > 1:
            rapor += "\nDiğer Veri Kayıtları:\n"

            for kayit in kayitlar:
                rapor += (
                    f"- {kayit['season']} / {kayit['competition']} | "
                    f"Dk: {int(kayit['minutes'])} | "
                    f"G: {int(kayit['goals'])} | "
                    f"A: {int(kayit['assists'])} | "
                    f"xG: {format_number(kayit['xg'])} | "
                    f"xA: {format_number(kayit['xa'])}\n"
                )

        rapor += "\n----------------------------------------\n"

    en_iyi = oyuncular[0]

    rapor += f"""
========================================
2. KOÇ AI ÖNERİSİ
========================================

En iyi eşleşme: {en_iyi['full_name']}
Takım: {en_iyi['team']}
Veri: {en_iyi['season']} - {en_iyi['competition']}

Bu oyuncuyu analiz etmek için:
- Transfer raporu: 17
- Oyuncu karşılaştırma: 24
- Kısa liste sistemi: 27
"""

    return rapor