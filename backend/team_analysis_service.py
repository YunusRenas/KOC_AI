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


def normalize_text(text):
    text = safe_text(text, "").lower().strip()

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


def takim_aliaslari_getir(takim_adi):
    takim = normalize_text(takim_adi)

    alias_map = {
        "liverpool": ["liverpool", "lfc", "liverpool fc"],
        "manchester city": ["manchester city", "man city", "city"],
        "man city": ["manchester city", "man city", "city"],
        "city": ["manchester city", "man city", "city"],
        "manchester united": ["manchester united", "man united", "man utd", "united"],
        "man united": ["manchester united", "man united", "man utd", "united"],
        "arsenal": ["arsenal"],
        "chelsea": ["chelsea"],
        "tottenham": ["tottenham", "spurs", "tottenham hotspur"],
        "newcastle": ["newcastle", "newcastle united"],
        "aston villa": ["aston villa", "villa"],
        "brighton": ["brighton", "brighton and hove albion"],
        "fenerbahce": ["fenerbahce", "fenerbahçe"],
        "fenerbahçe": ["fenerbahce", "fenerbahçe"],
        "galatasaray": ["galatasaray"],
        "besiktas": ["besiktas", "beşiktaş"],
        "beşiktaş": ["besiktas", "beşiktaş"]
    }

    if takim in alias_map:
        return alias_map[takim]

    return [takim_adi]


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
        team_where_expr = "t.name"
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
        team_where_expr = team_expr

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

    return select_sql, team_where_expr


# ============================================================
# TAKIM VERİSİ GETİRME
# ============================================================

def takim_oyuncularini_getir(
    takim_adi,
    season="2024/2025",
    competition="EPL",
    min_minutes=0,
    limit=100
):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        base_select, team_where_expr = oyuncu_select_sorgusu_olustur(cursor)

        aliases = takim_aliaslari_getir(takim_adi)

        where_parts = []
        params = []

        team_conditions = []

        for alias in aliases:
            team_conditions.append(f"LOWER({team_where_expr}) LIKE LOWER(%s)")
            params.append("%" + alias + "%")

        where_parts.append("(" + " OR ".join(team_conditions) + ")")

        if season is not None and str(season).strip() != "":
            where_parts.append("ps.season = %s")
            params.append(season)

        if competition is not None and str(competition).strip() != "":
            where_parts.append("ps.competition = %s")
            params.append(competition)

        where_parts.append("COALESCE(ps.minutes_played, 0) >= %s")
        params.append(min_minutes)

        params.append(limit)

        sql = (
            base_select
            + """
            WHERE """
            + " AND ".join(where_parts)
            + """
            ORDER BY ps.minutes_played DESC
            LIMIT %s;
            """
        )

        cursor.execute(sql, tuple(params))

        rows = cursor.fetchall()
        cursor.close()

        oyuncular = []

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

        return oyuncular

    except Exception as e:
        print("Takım oyuncuları alınırken hata oluştu:")
        print(repr(e))
        return []

    finally:
        conn.close()


# ============================================================
# TAKIM ÖZET HESAPLARI
# ============================================================

def takim_toplamlarini_hesapla(oyuncular):
    toplam = {
        "player_count": len(oyuncular),
        "minutes": 0,
        "goals": 0,
        "assists": 0,
        "xg": 0,
        "xa": 0,
        "shots": 0,
        "shots_on_target": 0,
        "key_passes": 0,
        "successful_dribbles": 0
    }

    for oyuncu in oyuncular:
        toplam["minutes"] += safe_float(oyuncu.get("minutes"))
        toplam["goals"] += safe_float(oyuncu.get("goals"))
        toplam["assists"] += safe_float(oyuncu.get("assists"))
        toplam["xg"] += safe_float(oyuncu.get("xg"))
        toplam["xa"] += safe_float(oyuncu.get("xa"))
        toplam["shots"] += safe_float(oyuncu.get("shots"))
        toplam["shots_on_target"] += safe_float(oyuncu.get("shots_on_target"))
        toplam["key_passes"] += safe_float(oyuncu.get("key_passes"))
        toplam["successful_dribbles"] += safe_float(oyuncu.get("successful_dribbles"))

    toplam["goal_minus_xg"] = toplam["goals"] - toplam["xg"]
    toplam["assist_minus_xa"] = toplam["assists"] - toplam["xa"]

    return toplam


def ilk_n_oyuncu(oyuncular, key, n=10):
    sirali = sorted(
        oyuncular,
        key=lambda x: safe_float(x.get(key)),
        reverse=True
    )

    return sirali[:n]


def takim_yorumu_olustur(toplam, oyuncular):
    yorumlar = []

    if toplam["player_count"] == 0:
        return "Takım için veri bulunamadı."

    if toplam["xg"] > 0:
        if toplam["goal_minus_xg"] >= 8:
            yorumlar.append("Takım gollerde xG değerinin belirgin üstünde. Bitiricilik iyi olabilir ama sürdürülebilirlik kontrol edilmeli.")
        elif toplam["goal_minus_xg"] <= -8:
            yorumlar.append("Takım xG değerinin altında gol üretmiş. Bitiricilik veya pozisyon kalitesi detaylı incelenmeli.")
        else:
            yorumlar.append("Takımın gol üretimi xG ile dengeli görünüyor.")

    yaraticilar = [
        oyuncu for oyuncu in oyuncular
        if safe_float(oyuncu.get("xa_90")) >= 0.18 and safe_float(oyuncu.get("minutes")) >= 700
    ]

    skorerler = [
        oyuncu for oyuncu in oyuncular
        if safe_float(oyuncu.get("xg_90")) >= 0.30 and safe_float(oyuncu.get("minutes")) >= 700
    ]

    if len(yaraticilar) == 0:
        yorumlar.append("xA/90 tarafında güçlü yaratıcı oyuncu sayısı sınırlı görünüyor.")
    else:
        yorumlar.append(f"Yaratıcılık tarafında {len(yaraticilar)} oyuncu güçlü sinyal veriyor.")

    if len(skorerler) == 0:
        yorumlar.append("xG/90 tarafında net skorer profil sayısı sınırlı görünüyor.")
    else:
        yorumlar.append(f"Skorerlik tarafında {len(skorerler)} oyuncu güçlü sinyal veriyor.")

    yasli_oyuncular = [
        oyuncu for oyuncu in oyuncular
        if safe_int(oyuncu.get("age")) >= 32 and safe_float(oyuncu.get("minutes")) >= 1000
    ]

    if len(yasli_oyuncular) > 0:
        yorumlar.append(f"32 yaş üstü ve yüksek dakika alan {len(yasli_oyuncular)} oyuncu var. Kadro yenileme planı gerekebilir.")

    if len(yorumlar) == 0:
        return "Takım verisi genel olarak dengeli görünüyor."

    return "\n".join([f"- {yorum}" for yorum in yorumlar])


# ============================================================
# RAPOR
# ============================================================

def takim_kadro_raporu_olustur(
    takim_adi,
    season="2024/2025",
    competition="EPL",
    min_minutes=0,
    top_n=10
):
    oyuncular = takim_oyuncularini_getir(
        takim_adi,
        season,
        competition,
        min_minutes,
        200
    )

    toplam = takim_toplamlarini_hesapla(oyuncular)

    sezon_text = safe_text(season, "Tüm sezonlar")
    lig_text = safe_text(competition, "Tüm ligler")

    rapor = f"""
========================================
      KOÇ AI TAKIM KADRO VE VERİ ÖZETİ
========================================

Takım Araması: {takim_adi}
Sezon: {sezon_text}
Lig: {lig_text}
Minimum Dakika: {min_minutes}
Bulunan Oyuncu Sayısı: {len(oyuncular)}

========================================
1. TAKIM TOPLAM VERİLERİ
========================================

Toplam Dakika: {int(toplam['minutes'])}
Toplam Gol: {int(toplam['goals'])}
Toplam Asist: {int(toplam['assists'])}
Toplam xG: {format_number(toplam['xg'])}
Toplam xA: {format_number(toplam['xa'])}

Gol - xG: {format_number(toplam['goal_minus_xg'])}
Asist - xA: {format_number(toplam['assist_minus_xa'])}

Toplam Şut: {int(toplam['shots'])}
İsabetli Şut: {int(toplam['shots_on_target'])}
Anahtar Pas: {int(toplam['key_passes'])}
Başarılı Dribbling: {int(toplam['successful_dribbles'])}

========================================
2. KADRO LİSTESİ
========================================
"""

    if len(oyuncular) == 0:
        rapor += """
Bu takım için oyuncu bulunamadı.

Deneyebileceğin şeyler:
- Takım adını kısa yaz: liverpool, arsenal, city
- Sezonu boş bırak
- Ligi boş bırak
- Minimum dakikayı 0 yap
"""
        return rapor

    for sira, oyuncu in enumerate(oyuncular[:top_n], start=1):
        rapor += f"""
{sira}. {oyuncu['full_name']}
Takım: {oyuncu['team']}
Yaş: {oyuncu['age']}
Mevki: {oyuncu['position']}
Veri: {oyuncu['season']} - {oyuncu['competition']}
Dakika: {int(oyuncu['minutes'])}
Gol: {int(oyuncu['goals'])}
Asist: {int(oyuncu['assists'])}
xG: {format_number(oyuncu['xg'])}
xA: {format_number(oyuncu['xa'])}
Gol/90: {format_number(oyuncu['goals_90'])}
Asist/90: {format_number(oyuncu['assists_90'])}
xG/90: {format_number(oyuncu['xg_90'])}
xA/90: {format_number(oyuncu['xa_90'])}
Gol Katkısı/90: {format_number(oyuncu['goal_contribution_90'])}
"""

    en_cok_dakika = ilk_n_oyuncu(oyuncular, "minutes", 5)
    en_cok_gol = ilk_n_oyuncu(oyuncular, "goals", 5)
    en_cok_asist = ilk_n_oyuncu(oyuncular, "assists", 5)
    en_yuksek_xg90 = ilk_n_oyuncu(oyuncular, "xg_90", 5)
    en_yuksek_xa90 = ilk_n_oyuncu(oyuncular, "xa_90", 5)
    en_yuksek_katki90 = ilk_n_oyuncu(oyuncular, "goal_contribution_90", 5)

    rapor += """

========================================
3. ÖNE ÇIKANLAR
========================================

En Çok Dakika Alanlar:
"""

    for oyuncu in en_cok_dakika:
        rapor += f"- {oyuncu['full_name']} | Dk: {int(oyuncu['minutes'])}\n"

    rapor += "\nEn Çok Gol Atanlar:\n"

    for oyuncu in en_cok_gol:
        rapor += f"- {oyuncu['full_name']} | Gol: {int(oyuncu['goals'])} | xG: {format_number(oyuncu['xg'])}\n"

    rapor += "\nEn Çok Asist Yapanlar:\n"

    for oyuncu in en_cok_asist:
        rapor += f"- {oyuncu['full_name']} | Asist: {int(oyuncu['assists'])} | xA: {format_number(oyuncu['xa'])}\n"

    rapor += "\nEn Yüksek xG/90:\n"

    for oyuncu in en_yuksek_xg90:
        rapor += f"- {oyuncu['full_name']} | xG/90: {format_number(oyuncu['xg_90'])}\n"

    rapor += "\nEn Yüksek xA/90:\n"

    for oyuncu in en_yuksek_xa90:
        rapor += f"- {oyuncu['full_name']} | xA/90: {format_number(oyuncu['xa_90'])}\n"

    rapor += "\nEn Yüksek Gol Katkısı/90:\n"

    for oyuncu in en_yuksek_katki90:
        rapor += f"- {oyuncu['full_name']} | Katkı/90: {format_number(oyuncu['goal_contribution_90'])}\n"

    rapor += f"""

========================================
4. KOÇ AI TAKIM YORUMU
========================================

{takim_yorumu_olustur(toplam, oyuncular)}

========================================
5. KULLANIM ÖNERİSİ
========================================

Bu raporu şu işler için kullanabilirsin:

- 27. menüde kısa liste oluştururken hedef takımın mevcut kadrosunu görmek
- Hangi oyuncuların kısa listeden otomatik çıkarıldığını anlamak
- Takımın skorer mi, yaratıcı mı, kanat mı ihtiyacı olduğunu yorumlamak
- 17. menüde detaylı transfer raporu üretmeden önce kadro ihtiyacını belirlemek
"""

    return rapor