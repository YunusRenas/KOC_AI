from db import get_connection


# ============================================================
# KOÇ AI - POZİSYON SINIFLANDIRMA MOTORU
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
# POZİSYON HARİTALAMA
# ============================================================

def pozisyon_metninden_grup_bul(position_text):
    text = normalize_text(position_text)

    if text == "":
        return "unknown"

    goalkeeper_terms = [
        "gk",
        "goalkeeper",
        "keeper",
        "kaleci"
    ]

    center_back_terms = [
        "cb",
        "dc",
        "center back",
        "centre back",
        "stoper",
        "central defender",
        "ball playing defender"
    ]

    full_back_terms = [
        "lb",
        "rb",
        "lwb",
        "rwb",
        "left back",
        "right back",
        "wing back",
        "bek",
        "full back",
        "fullback"
    ]

    defensive_midfielder_terms = [
        "dm",
        "cdm",
        "defensive midfielder",
        "on libero",
        "ön libero",
        "anchor",
        "half back",
        "regista"
    ]

    central_midfielder_terms = [
        "cm",
        "mc",
        "central midfielder",
        "merkez orta saha",
        "box to box",
        "mezzala",
        "deep lying playmaker"
    ]

    attacking_midfielder_terms = [
        "am",
        "cam",
        "om",
        "attacking midfielder",
        "ofansif orta saha",
        "10 numara",
        "advanced playmaker",
        "shadow striker"
    ]

    winger_terms = [
        "lw",
        "rw",
        "lm",
        "rm",
        "winger",
        "kanat",
        "inside forward",
        "inverted winger",
        "wide midfielder"
    ]

    striker_terms = [
        "st",
        "cf",
        "fw",
        "striker",
        "forward",
        "forvet",
        "santrafor",
        "complete forward",
        "advanced forward",
        "poacher",
        "target forward"
    ]

    term_groups = [
        ("goalkeeper", goalkeeper_terms),
        ("center_back", center_back_terms),
        ("full_back", full_back_terms),
        ("defensive_midfielder", defensive_midfielder_terms),
        ("central_midfielder", central_midfielder_terms),
        ("attacking_midfielder", attacking_midfielder_terms),
        ("winger", winger_terms),
        ("striker", striker_terms)
    ]

    for group_name, terms in term_groups:
        for term in terms:
            if term in text:
                return group_name

    return "unknown"


def pozisyon_grubu_aciklama_getir(position_group):
    descriptions = {
        "goalkeeper": "Kaleci",
        "center_back": "Stoper",
        "full_back": "Bek / Kanat bek",
        "defensive_midfielder": "Ön libero / 6 numara",
        "central_midfielder": "Merkez orta saha / 8 numara",
        "attacking_midfielder": "Ofansif orta saha / 10 numara",
        "winger": "Kanat oyuncusu",
        "striker": "Forvet / Santrafor",
        "unknown": "Bilinmeyen pozisyon"
    }

    return descriptions.get(position_group, "Bilinmeyen pozisyon")


# ============================================================
# OYUNCU POZİSYON VERİSİ GETİRME
# ============================================================

def player_positions_verisi_getir(cursor, player_id):
    if not tablo_var_mi(cursor, "player_positions"):
        return None

    cursor.execute(
        """
        SELECT
            primary_position,
            secondary_position,
            position_group,
            role_name,
            preferred_foot
        FROM player_positions
        WHERE player_id = %s
        LIMIT 1;
        """,
        (player_id,)
    )

    row = cursor.fetchone()

    if row is None:
        return None

    return {
        "primary_position": safe_text(row[0], ""),
        "secondary_position": safe_text(row[1], ""),
        "position_group": safe_text(row[2], ""),
        "role_name": safe_text(row[3], ""),
        "preferred_foot": safe_text(row[4], "")
    }


def players_tablo_pozisyon_verisi_getir(cursor, player_id):
    player_columns = tablo_kolonlarini_getir(cursor, "players")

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

    secondary_expr = ilk_uygun_kolon_expr(
        "p",
        player_columns,
        [
            "secondary_position",
            "second_position",
            "ikinci_mevki"
        ],
        "NULL"
    )

    foot_expr = ilk_uygun_kolon_expr(
        "p",
        player_columns,
        [
            "preferred_foot",
            "dominant_foot",
            "foot"
        ],
        "NULL"
    )

    sql = f"""
        SELECT
            {position_expr} AS primary_position,
            {secondary_expr} AS secondary_position,
            {foot_expr} AS preferred_foot
        FROM players p
        WHERE p.id = %s
        LIMIT 1;
    """

    cursor.execute(sql, (player_id,))

    row = cursor.fetchone()

    if row is None:
        return None

    return {
        "primary_position": safe_text(row[0], ""),
        "secondary_position": safe_text(row[1], ""),
        "preferred_foot": safe_text(row[2], "")
    }


def oyuncu_istatistik_verisi_getir(cursor, player_id, season=None, competition=None):
    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT
            season,
            competition,
            appearances,
            minutes_played,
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
        FROM player_stats
        WHERE """ + " AND ".join(where_parts) + """
        ORDER BY
            minutes_played DESC NULLS LAST
        LIMIT 1;
    """

    cursor.execute(sql, tuple(params))

    row = cursor.fetchone()

    if row is None:
        return None

    minutes = safe_float(row[3])

    return {
        "season": safe_text(row[0]),
        "competition": safe_text(row[1]),
        "appearances": safe_int(row[2]),
        "minutes": minutes,
        "goals": safe_float(row[4]),
        "assists": safe_float(row[5]),
        "shots": safe_float(row[6]),
        "shots_on_target": safe_float(row[7]),
        "key_passes": safe_float(row[8]),
        "successful_dribbles": safe_float(row[9]),
        "pass_accuracy": safe_float(row[10]),
        "tackles": safe_float(row[11]),
        "interceptions": safe_float(row[12]),
        "clearances": safe_float(row[13]),
        "aerial_duels_won": safe_float(row[14]),
        "xg": safe_float(row[15]),
        "xa": safe_float(row[16]),
        "goals_90": per90(row[4], minutes),
        "assists_90": per90(row[5], minutes),
        "shots_90": per90(row[6], minutes),
        "key_passes_90": per90(row[8], minutes),
        "dribbles_90": per90(row[9], minutes),
        "tackles_90": per90(row[11], minutes),
        "interceptions_90": per90(row[12], minutes),
        "clearances_90": per90(row[13], minutes),
        "aerial_duels_90": per90(row[14], minutes),
        "xg_90": per90(row[15], minutes),
        "xa_90": per90(row[16], minutes)
    }


def kaleci_verisi_var_mi(cursor, player_id, season=None, competition=None):
    if not tablo_var_mi(cursor, "goalkeeper_stats"):
        return False

    where_parts = ["player_id = %s"]
    params = [player_id]

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    sql = """
        SELECT COUNT(*)
        FROM goalkeeper_stats
        WHERE """ + " AND ".join(where_parts) + """;
    """

    cursor.execute(sql, tuple(params))
    row = cursor.fetchone()

    if row is None:
        return False

    return safe_int(row[0]) > 0


# ============================================================
# İSTATİSTİKTEN POZİSYON TAHMİNİ
# ============================================================

def istatistikten_pozisyon_tahmin_et(stats, has_goalkeeper_data=False):
    if has_goalkeeper_data:
        return {
            "position_group": "goalkeeper",
            "confidence": 90,
            "method": "goalkeeper_stats",
            "reason": "Oyuncu için goalkeeper_stats kaydı bulundu."
        }

    if stats is None:
        return {
            "position_group": "unknown",
            "confidence": 0,
            "method": "no_data",
            "reason": "Oyuncu için istatistik verisi bulunamadı."
        }

    minutes = safe_float(stats.get("minutes"))

    if minutes <= 0:
        return {
            "position_group": "unknown",
            "confidence": 0,
            "method": "no_minutes",
            "reason": "Oyuncu için dakika verisi bulunamadı."
        }

    goals_90 = safe_float(stats.get("goals_90"))
    xg_90 = safe_float(stats.get("xg_90"))
    xa_90 = safe_float(stats.get("xa_90"))
    key_passes_90 = safe_float(stats.get("key_passes_90"))
    dribbles_90 = safe_float(stats.get("dribbles_90"))
    tackles_90 = safe_float(stats.get("tackles_90"))
    interceptions_90 = safe_float(stats.get("interceptions_90"))
    clearances_90 = safe_float(stats.get("clearances_90"))
    aerial_duels_90 = safe_float(stats.get("aerial_duels_90"))
    pass_accuracy = safe_float(stats.get("pass_accuracy"))

    score_map = {
        "center_back": 0,
        "full_back": 0,
        "defensive_midfielder": 0,
        "central_midfielder": 0,
        "attacking_midfielder": 0,
        "winger": 0,
        "striker": 0
    }

    # Stoper sinyalleri
    score_map["center_back"] += clearances_90 * 22
    score_map["center_back"] += aerial_duels_90 * 15
    score_map["center_back"] += interceptions_90 * 8
    score_map["center_back"] -= goals_90 * 8
    score_map["center_back"] -= xa_90 * 5

    # Bek sinyalleri
    score_map["full_back"] += tackles_90 * 10
    score_map["full_back"] += interceptions_90 * 8
    score_map["full_back"] += xa_90 * 25
    score_map["full_back"] += key_passes_90 * 6
    score_map["full_back"] += dribbles_90 * 4

    # Ön libero sinyalleri
    score_map["defensive_midfielder"] += tackles_90 * 12
    score_map["defensive_midfielder"] += interceptions_90 * 14
    score_map["defensive_midfielder"] += pass_accuracy * 0.08
    score_map["defensive_midfielder"] -= goals_90 * 5

    # Merkez orta saha sinyalleri
    score_map["central_midfielder"] += pass_accuracy * 0.09
    score_map["central_midfielder"] += key_passes_90 * 7
    score_map["central_midfielder"] += tackles_90 * 6
    score_map["central_midfielder"] += interceptions_90 * 6
    score_map["central_midfielder"] += xa_90 * 10

    # Ofansif orta saha sinyalleri
    score_map["attacking_midfielder"] += key_passes_90 * 14
    score_map["attacking_midfielder"] += xa_90 * 35
    score_map["attacking_midfielder"] += dribbles_90 * 5
    score_map["attacking_midfielder"] += goals_90 * 8
    score_map["attacking_midfielder"] += xg_90 * 5

    # Kanat sinyalleri
    score_map["winger"] += dribbles_90 * 10
    score_map["winger"] += xa_90 * 24
    score_map["winger"] += xg_90 * 18
    score_map["winger"] += goals_90 * 10
    score_map["winger"] += key_passes_90 * 8

    # Forvet sinyalleri
    score_map["striker"] += goals_90 * 30
    score_map["striker"] += xg_90 * 35
    score_map["striker"] += safe_float(stats.get("shots_90")) * 5
    score_map["striker"] += aerial_duels_90 * 4
    score_map["striker"] -= tackles_90 * 3

    best_group = "unknown"
    best_score = -999

    for group, score in score_map.items():
        if score > best_score:
            best_score = score
            best_group = group

    sorted_scores = sorted(
        score_map.items(),
        key=lambda x: x[1],
        reverse=True
    )

    second_score = 0

    if len(sorted_scores) > 1:
        second_score = sorted_scores[1][1]

    difference = best_score - second_score

    confidence = 40

    if minutes >= 2500:
        confidence += 20
    elif minutes >= 1000:
        confidence += 12
    elif minutes >= 500:
        confidence += 5

    if difference >= 10:
        confidence += 20
    elif difference >= 5:
        confidence += 10

    if best_score <= 0:
        confidence = 20
        best_group = "unknown"

    if confidence > 85:
        confidence = 85

    reason = (
        "Pozisyon açık veriyle bulunamadı. "
        "Oyuncunun gol, xG, xA, pas, dribbling, tackle, interception, clearance ve hava topu sinyallerinden tahmin yapıldı."
    )

    return {
        "position_group": best_group,
        "confidence": confidence,
        "method": "statistical_inference",
        "reason": reason,
        "score_map": score_map
    }


# ============================================================
# ANA SINIFLANDIRMA
# ============================================================

def oyuncu_pozisyon_siniflandir(player_name, season=None, competition=None, update_table=False):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        oyuncu = oyuncu_bul(cursor, player_name)

        if oyuncu is None:
            cursor.close()
            conn.close()

            return {
                "found": False,
                "player_id": None,
                "full_name": player_name,
                "position_group": "unknown",
                "confidence": 0,
                "method": "player_not_found",
                "reason": "Oyuncu veritabanında bulunamadı.",
                "primary_position": "",
                "secondary_position": "",
                "role_name": "",
                "preferred_foot": ""
            }

        player_id = oyuncu["id"]

        explicit_position = player_positions_verisi_getir(cursor, player_id)

        if explicit_position is not None and safe_text(explicit_position.get("position_group"), "") != "":
            position_group = safe_text(explicit_position.get("position_group"), "unknown")

            sonuc = {
                "found": True,
                "player_id": player_id,
                "full_name": oyuncu["full_name"],
                "position_group": position_group,
                "position_description": pozisyon_grubu_aciklama_getir(position_group),
                "confidence": 100,
                "method": "player_positions",
                "reason": "Pozisyon bilgisi player_positions tablosundan alındı.",
                "primary_position": safe_text(explicit_position.get("primary_position"), ""),
                "secondary_position": safe_text(explicit_position.get("secondary_position"), ""),
                "role_name": safe_text(explicit_position.get("role_name"), ""),
                "preferred_foot": safe_text(explicit_position.get("preferred_foot"), "")
            }

            cursor.close()
            conn.close()

            return sonuc

        players_position = players_tablo_pozisyon_verisi_getir(cursor, player_id)

        primary_position = ""
        secondary_position = ""
        preferred_foot = ""

        if players_position is not None:
            primary_position = safe_text(players_position.get("primary_position"), "")
            secondary_position = safe_text(players_position.get("secondary_position"), "")
            preferred_foot = safe_text(players_position.get("preferred_foot"), "")

        position_text = primary_position + " " + secondary_position
        mapped_group = pozisyon_metninden_grup_bul(position_text)

        if mapped_group != "unknown":
            sonuc = {
                "found": True,
                "player_id": player_id,
                "full_name": oyuncu["full_name"],
                "position_group": mapped_group,
                "position_description": pozisyon_grubu_aciklama_getir(mapped_group),
                "confidence": 85,
                "method": "players_table_position",
                "reason": "Pozisyon bilgisi players tablosundaki pozisyon kolonlarından çıkarıldı.",
                "primary_position": primary_position,
                "secondary_position": secondary_position,
                "role_name": "",
                "preferred_foot": preferred_foot
            }

            if update_table:
                player_positions_guncelle(cursor, sonuc)
                conn.commit()

            cursor.close()
            conn.close()

            return sonuc

        stats = oyuncu_istatistik_verisi_getir(
            cursor,
            player_id,
            season,
            competition
        )

        has_gk_data = kaleci_verisi_var_mi(
            cursor,
            player_id,
            season,
            competition
        )

        tahmin = istatistikten_pozisyon_tahmin_et(
            stats,
            has_gk_data
        )

        sonuc = {
            "found": True,
            "player_id": player_id,
            "full_name": oyuncu["full_name"],
            "position_group": tahmin["position_group"],
            "position_description": pozisyon_grubu_aciklama_getir(tahmin["position_group"]),
            "confidence": tahmin["confidence"],
            "method": tahmin["method"],
            "reason": tahmin["reason"],
            "primary_position": primary_position,
            "secondary_position": secondary_position,
            "role_name": "",
            "preferred_foot": preferred_foot,
            "score_map": tahmin.get("score_map", {})
        }

        if update_table and sonuc["position_group"] != "unknown":
            player_positions_guncelle(cursor, sonuc)
            conn.commit()

        cursor.close()
        conn.close()

        return sonuc

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "found": False,
            "player_id": None,
            "full_name": player_name,
            "position_group": "unknown",
            "confidence": 0,
            "method": "error",
            "reason": "Pozisyon sınıflandırma sırasında hata oluştu: " + repr(e),
            "primary_position": "",
            "secondary_position": "",
            "role_name": "",
            "preferred_foot": ""
        }


def player_positions_guncelle(cursor, sonuc):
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
            sonuc.get("player_id"),
            safe_text(sonuc.get("primary_position"), ""),
            safe_text(sonuc.get("secondary_position"), ""),
            safe_text(sonuc.get("position_group"), "unknown"),
            safe_text(sonuc.get("role_name"), ""),
            safe_text(sonuc.get("preferred_foot"), "")
        )
    )


# ============================================================
# RAPORLAR
# ============================================================

def oyuncu_pozisyon_siniflandirma_raporu_olustur(player_name, season=None, competition=None):
    sonuc = oyuncu_pozisyon_siniflandir(
        player_name,
        season,
        competition,
        update_table=False
    )

    rapor = f"""
========================================
      KOÇ AI POZİSYON SINIFLANDIRMA RAPORU
========================================

Aranan Oyuncu: {player_name}
Bulunan Oyuncu: {safe_text(sonuc.get('full_name'))}
Oyuncu ID: {safe_text(sonuc.get('player_id'))}

Sezon Filtresi: {safe_text(season, 'Tüm sezonlar')}
Lig Filtresi: {safe_text(competition, 'Tüm ligler')}

========================================
1. SINIFLANDIRMA SONUCU
========================================

Pozisyon Grubu: {safe_text(sonuc.get('position_group'))}
Pozisyon Açıklaması: {safe_text(sonuc.get('position_description'))}
Güven Skoru: %{safe_text(sonuc.get('confidence'))}
Yöntem: {safe_text(sonuc.get('method'))}

Birincil Pozisyon: {safe_text(sonuc.get('primary_position'), 'Yok')}
İkincil Pozisyon: {safe_text(sonuc.get('secondary_position'), 'Yok')}
Rol Adı: {safe_text(sonuc.get('role_name'), 'Yok')}
Tercih Edilen Ayak: {safe_text(sonuc.get('preferred_foot'), 'Yok')}

========================================
2. AÇIKLAMA
========================================

{safe_text(sonuc.get('reason'))}
"""

    score_map = sonuc.get("score_map", {})

    if score_map is not None and len(score_map) > 0:
        rapor += """

========================================
3. İSTATİSTİKSEL TAHMİN SKORLARI
========================================
"""

        sorted_scores = sorted(
            score_map.items(),
            key=lambda x: x[1],
            reverse=True
        )

        for group, score in sorted_scores:
            rapor += f"- {group}: {round(score, 2)}\n"

    rapor += """

========================================
4. KOÇ AI NOTU
========================================

Bu sınıflandırma bundan sonraki analizlerde kullanılacak.

Örneğin:
- goalkeeper ise kaleci analiz motoru
- center_back veya full_back ise savunma analiz motoru
- defensive_midfielder / central_midfielder / attacking_midfielder ise orta saha analiz motoru
- winger / striker ise hücum analiz motoru

Veri güveni düşükse oyuncunun player_positions.csv dosyasına manuel pozisyon bilgisini girmek en doğru yoldur.
"""

    return rapor


# ============================================================
# TOPLU SINIFLANDIRMA
# ============================================================

def tum_oyunculari_pozisyon_siniflandir_ve_guncelle(limit=1000, season=None, competition=None):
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

        updated_count = 0
        unknown_count = 0
        error_count = 0

        detaylar = []

        for row in players:
            player_id = row[0]
            full_name = row[1]

            sonuc = oyuncu_pozisyon_siniflandir(
                full_name,
                season,
                competition,
                update_table=True
            )

            if sonuc.get("position_group") == "unknown":
                unknown_count += 1
            elif sonuc.get("method") == "error":
                error_count += 1
            else:
                updated_count += 1

            detaylar.append(
                {
                    "full_name": full_name,
                    "position_group": sonuc.get("position_group"),
                    "confidence": sonuc.get("confidence"),
                    "method": sonuc.get("method")
                }
            )

        rapor = f"""
========================================
      KOÇ AI TOPLU POZİSYON SINIFLANDIRMA
========================================

İşlenen Oyuncu Sayısı: {len(players)}
Güncellenen / Sınıflandırılan: {updated_count}
Unknown Kalan: {unknown_count}
Hata: {error_count}

Sezon Filtresi: {safe_text(season, 'Tüm sezonlar')}
Lig Filtresi: {safe_text(competition, 'Tüm ligler')}

========================================
1. İLK 50 SONUÇ
========================================
"""

        for item in detaylar[:50]:
            rapor += (
                f"- {item['full_name']} | "
                f"{item['position_group']} | "
                f"Güven: %{item['confidence']} | "
                f"Yöntem: {item['method']}\n"
            )

        if len(detaylar) > 50:
            rapor += f"\nToplam {len(detaylar)} oyuncu işlendi. İlk 50 sonuç gösterildi.\n"

        rapor += """

========================================
2. KOÇ AI NOTU
========================================

Toplu sınıflandırma player_positions tablosunu günceller.
Eğer bazı oyuncular unknown kaldıysa:
- 57. menü ile player_positions.csv dosyasına manuel pozisyon ekle.
- Sonra tekrar import et.
- Sonra 58 toplu sınıflandırmayı tekrar çalıştır.
"""

        return rapor

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return f"""
========================================
      KOÇ AI TOPLU POZİSYON SINIFLANDIRMA
========================================

Toplu sınıflandırma sırasında hata oluştu:

{repr(e)}
"""


# ============================================================
# MENÜ ANA FONKSİYONU
# ============================================================

def pozisyon_siniflandirma_sistemi_calistir(
    islem,
    player_name=None,
    season=None,
    competition=None,
    limit=1000
):
    islem = safe_text(islem, "")

    if islem == "1":
        return oyuncu_pozisyon_siniflandirma_raporu_olustur(
            player_name,
            season,
            competition
        )

    if islem == "2":
        return tum_oyunculari_pozisyon_siniflandir_ve_guncelle(
            limit,
            season,
            competition
        )

    return """
Geçersiz seçim.

1 - Tek oyuncu pozisyon sınıflandırma raporu
2 - Tüm oyuncuları sınıflandır ve player_positions tablosunu güncelle
"""