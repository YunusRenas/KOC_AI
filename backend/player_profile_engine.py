from db import get_connection


# ============================================================
# GENEL YARDIMCI FONKSİYONLAR
# ============================================================

def safe_float(value, default=0):
    if value is None:
        return default

    try:
        return float(value)
    except:
        return default


def safe_int(value, default=0):
    if value is None:
        return default

    try:
        return int(value)
    except:
        return default


def safe_text(value, default="Unknown"):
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


def clamp(value, min_value=0, max_value=100):
    value = safe_float(value)

    if value < min_value:
        return min_value

    if value > max_value:
        return max_value

    return value


def metrik_skoru(deger, hedef, agirlik):
    deger = safe_float(deger)
    hedef = safe_float(hedef)

    if hedef <= 0:
        return 0

    oran = deger / hedef

    if oran >= 1:
        return agirlik

    if oran <= 0:
        return 0

    return oran * agirlik


def dakika_skoru(dakika, hedef_dakika, agirlik):
    dakika = safe_float(dakika)
    hedef_dakika = safe_float(hedef_dakika)

    if hedef_dakika <= 0:
        return 0

    oran = dakika / hedef_dakika

    if oran >= 1:
        return agirlik

    if oran <= 0:
        return 0

    return oran * agirlik


# ============================================================
# OYUNCU ROL VERİSİ
# ============================================================

def oyuncu_rol_verisi_getir(player_id):
    """
    Oyuncunun rol analizi için en uygun sezon istatistiklerini getirir.
    Öncelik xG/xA verisi olan kayıttadır.
    """

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                p.full_name,
                p.age,
                p.position,
                p.secondary_position,
                ps.season,
                ps.competition,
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
            WHERE ps.player_id = %s
            ORDER BY
                CASE
                    WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                    ELSE 1
                END,
                ps.minutes_played DESC
            LIMIT 1;
            """,
            (player_id,)
        )

        sonuc = cursor.fetchone()
        cursor.close()

        if sonuc is None:
            return None

        (
            full_name,
            age,
            position,
            secondary_position,
            season,
            competition,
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
        ) = sonuc

        minutes = safe_float(minutes)
        goals = safe_float(goals)
        assists = safe_float(assists)
        shots = safe_float(shots)
        shots_on_target = safe_float(shots_on_target)
        key_passes = safe_float(key_passes)
        successful_dribbles = safe_float(successful_dribbles)
        pass_accuracy = safe_float(pass_accuracy)
        tackles = safe_float(tackles)
        interceptions = safe_float(interceptions)
        clearances = safe_float(clearances)
        aerial_duels_won = safe_float(aerial_duels_won)
        xg = safe_float(xg)
        xa = safe_float(xa)

        return {
            "full_name": safe_text(full_name),
            "age": safe_int(age, 0),
            "position": safe_text(position),
            "secondary_position": safe_text(secondary_position),
            "season": safe_text(season),
            "competition": safe_text(competition),

            "minutes": minutes,
            "goals": goals,
            "assists": assists,
            "shots": shots,
            "shots_on_target": shots_on_target,
            "key_passes": key_passes,
            "successful_dribbles": successful_dribbles,
            "pass_accuracy": pass_accuracy,
            "tackles": tackles,
            "interceptions": interceptions,
            "clearances": clearances,
            "aerial_duels_won": aerial_duels_won,
            "xg": xg,
            "xa": xa,

            "goals_90": per90(goals, minutes),
            "assists_90": per90(assists, minutes),
            "shots_90": per90(shots, minutes),
            "shots_on_target_90": per90(shots_on_target, minutes),
            "key_passes_90": per90(key_passes, minutes),
            "successful_dribbles_90": per90(successful_dribbles, minutes),
            "tackles_90": per90(tackles, minutes),
            "interceptions_90": per90(interceptions, minutes),
            "clearances_90": per90(clearances, minutes),
            "aerial_duels_won_90": per90(aerial_duels_won, minutes),
            "xg_90": per90(xg, minutes),
            "xa_90": per90(xa, minutes),
            "goal_contribution_90": per90(goals + assists, minutes)
        }

    except Exception as e:
        print("Oyuncu rol verisi alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


# ============================================================
# ROL PROFİLLERİ
# ============================================================

ROLE_PROFILES = [
    {
        "role_name": "Inside Forward",
        "turkish_name": "İçe Kat Eden Forvet Kanat",
        "description": "Kanattan merkeze kat ederek gol tehdidi yaratan, şut ve skor katkısı yüksek hücum oyuncusu.",
        "minutes_target": 900,
        "metrics": [
            {"key": "xg_90", "target": 0.30, "weight": 25},
            {"key": "goals_90", "target": 0.25, "weight": 25},
            {"key": "goal_contribution_90", "target": 0.45, "weight": 25},
            {"key": "xa_90", "target": 0.08, "weight": 10},
            {"key": "shots_90", "target": 2.00, "weight": 5}
        ]
    },
    {
        "role_name": "Inverted Winger",
        "turkish_name": "İçe Kat Eden Kanat",
        "description": "Kanattan merkeze girerek şut, pas ve yaratıcı aksiyon üreten oyuncu.",
        "minutes_target": 900,
        "metrics": [
            {"key": "xg_90", "target": 0.25, "weight": 22},
            {"key": "xa_90", "target": 0.16, "weight": 22},
            {"key": "goals_90", "target": 0.20, "weight": 18},
            {"key": "assists_90", "target": 0.12, "weight": 13},
            {"key": "goal_contribution_90", "target": 0.40, "weight": 20},
            {"key": "successful_dribbles_90", "target": 1.20, "weight": 5}
        ]
    },
    {
        "role_name": "Complete Forward",
        "turkish_name": "Komple Forvet",
        "description": "Gol, asist, bağlantı oyunu ve hücum sürekliliğiyle çok yönlü katkı veren ileri uç oyuncusu.",
        "minutes_target": 900,
        "metrics": [
            {"key": "xg_90", "target": 0.35, "weight": 25},
            {"key": "goals_90", "target": 0.30, "weight": 20},
            {"key": "xa_90", "target": 0.14, "weight": 20},
            {"key": "assists_90", "target": 0.12, "weight": 15},
            {"key": "goal_contribution_90", "target": 0.55, "weight": 20}
        ]
    },
    {
        "role_name": "Advanced Forward",
        "turkish_name": "İleri Uç Forvet",
        "description": "Savunma arkasına koşu, pozisyona girme ve bitiricilik üzerinden gol tehdidi oluşturan oyuncu.",
        "minutes_target": 800,
        "metrics": [
            {"key": "xg_90", "target": 0.40, "weight": 35},
            {"key": "goals_90", "target": 0.35, "weight": 30},
            {"key": "shots_90", "target": 2.20, "weight": 10},
            {"key": "goal_contribution_90", "target": 0.50, "weight": 20},
            {"key": "shots_on_target_90", "target": 1.00, "weight": 5}
        ]
    },
    {
        "role_name": "Advanced Playmaker",
        "turkish_name": "İleri Oyun Kurucu",
        "description": "Hücum bölgesinde pas, vizyon, asist ve yaratıcılıkla oyunu yönlendiren oyuncu.",
        "minutes_target": 900,
        "metrics": [
            {"key": "xa_90", "target": 0.22, "weight": 30},
            {"key": "assists_90", "target": 0.18, "weight": 25},
            {"key": "key_passes_90", "target": 1.00, "weight": 10},
            {"key": "goal_contribution_90", "target": 0.35, "weight": 20},
            {"key": "xg_90", "target": 0.12, "weight": 5}
        ]
    },
    {
        "role_name": "Creative Winger",
        "turkish_name": "Yaratıcı Kanat",
        "description": "Kanatta servis, asist, pozisyon hazırlama ve bire bir aksiyonlarla fark yaratan oyuncu.",
        "minutes_target": 800,
        "metrics": [
            {"key": "xa_90", "target": 0.20, "weight": 30},
            {"key": "assists_90", "target": 0.16, "weight": 25},
            {"key": "key_passes_90", "target": 1.00, "weight": 10},
            {"key": "successful_dribbles_90", "target": 1.20, "weight": 10},
            {"key": "goal_contribution_90", "target": 0.35, "weight": 20},
            {"key": "xg_90", "target": 0.12, "weight": 5}
        ]
    },
    {
        "role_name": "Pressing Forward",
        "turkish_name": "Pres Forvet",
        "description": "Önde baskı, tempo, hücum sürekliliği ve skor katkısını birleştiren forvet profili.",
        "minutes_target": 1200,
        "metrics": [
            {"key": "goal_contribution_90", "target": 0.35, "weight": 25},
            {"key": "xg_90", "target": 0.25, "weight": 20},
            {"key": "goals_90", "target": 0.20, "weight": 15},
            {"key": "xa_90", "target": 0.08, "weight": 10},
            {"key": "tackles_90", "target": 0.80, "weight": 5},
            {"key": "interceptions_90", "target": 0.40, "weight": 5}
        ]
    },
    {
        "role_name": "Shadow Striker",
        "turkish_name": "Gölge Forvet",
        "description": "Orta saha ile forvet arasında oynayıp ceza sahasına koşu, gol ve asist katkısı veren oyuncu.",
        "minutes_target": 800,
        "metrics": [
            {"key": "xg_90", "target": 0.25, "weight": 25},
            {"key": "goals_90", "target": 0.20, "weight": 20},
            {"key": "xa_90", "target": 0.12, "weight": 15},
            {"key": "assists_90", "target": 0.10, "weight": 10},
            {"key": "goal_contribution_90", "target": 0.40, "weight": 25}
        ]
    },
    {
        "role_name": "Box To Box Midfielder",
        "turkish_name": "Çift Yönlü Orta Saha",
        "description": "Hem hücum hem savunma katkısı veren, geniş alanda aktif orta saha profili.",
        "minutes_target": 1000,
        "metrics": [
            {"key": "goal_contribution_90", "target": 0.18, "weight": 15},
            {"key": "xa_90", "target": 0.08, "weight": 10},
            {"key": "tackles_90", "target": 1.50, "weight": 20},
            {"key": "interceptions_90", "target": 1.00, "weight": 20},
            {"key": "pass_accuracy", "target": 75.00, "weight": 5},
            {"key": "minutes", "target": 1800.00, "weight": 10}
        ]
    },
    {
        "role_name": "Ball Winning Midfielder",
        "turkish_name": "Top Kazanan Orta Saha",
        "description": "Top kapma, araya girme, mücadele ve savunma katkısıyla öne çıkan orta saha oyuncusu.",
        "minutes_target": 900,
        "metrics": [
            {"key": "tackles_90", "target": 2.00, "weight": 35},
            {"key": "interceptions_90", "target": 1.40, "weight": 30},
            {"key": "clearances_90", "target": 1.00, "weight": 10},
            {"key": "aerial_duels_won_90", "target": 1.00, "weight": 10},
            {"key": "pass_accuracy", "target": 72.00, "weight": 5}
        ]
    }
]


# ============================================================
# ROL SKORLAMA
# ============================================================

def rol_skoru_hesapla(veri, rol_profili):
    skor = 10

    skor += dakika_skoru(
        veri.get("minutes", 0),
        rol_profili.get("minutes_target", 900),
        10
    )

    for metrik in rol_profili["metrics"]:
        key = metrik["key"]
        target = metrik["target"]
        weight = metrik["weight"]

        skor += metrik_skoru(
            veri.get(key, 0),
            target,
            weight
        )

    return round(clamp(skor), 2)


def rol_yorumu_olustur(role_name, skor, veri):
    if skor >= 90:
        seviye = "çok güçlü"
    elif skor >= 80:
        seviye = "güçlü"
    elif skor >= 70:
        seviye = "olumlu"
    elif skor >= 60:
        seviye = "izlenebilir"
    else:
        seviye = "sınırlı"

    yorum = f"{role_name} rolü için {seviye} uyum sinyali veriyor."

    if veri.get("goal_contribution_90", 0) >= 0.70:
        yorum += " 90 dakika başına gol katkısı çok yüksek."
    elif veri.get("goal_contribution_90", 0) >= 0.40:
        yorum += " 90 dakika başına gol katkısı iyi seviyede."

    if veri.get("xg_90", 0) >= 0.35:
        yorum += " xG/90 değeri güçlü gol tehdidi gösteriyor."

    if veri.get("xa_90", 0) >= 0.18:
        yorum += " xA/90 değeri yaratıcılık tarafında güçlü sinyal veriyor."

    if veri.get("minutes", 0) >= 2500:
        yorum += " Yüksek dakika alması veri güvenilirliğini artırıyor."

    return yorum


def oyuncu_rol_uyumunu_hesapla(player_id):
    veri = oyuncu_rol_verisi_getir(player_id)

    if veri is None:
        return []

    roller = []

    for rol_profili in ROLE_PROFILES:
        skor = rol_skoru_hesapla(veri, rol_profili)

        roller.append(
            {
                "role_name": rol_profili["role_name"],
                "fit_score": skor,
                "knowledge": {
                    "turkish_name": rol_profili["turkish_name"],
                    "description": rol_profili["description"]
                },
                "comment": rol_yorumu_olustur(
                    rol_profili["role_name"],
                    skor,
                    veri
                ),
                "season": veri["season"],
                "competition": veri["competition"]
            }
        )

    roller = sorted(
        roller,
        key=lambda x: x["fit_score"],
        reverse=True
    )

    return roller[:5]


# ============================================================
# GERİYE UYUMLULUK FONKSİYONU
# ============================================================

def oyuncu_degerlerini_getir(player_id):
    """
    Eski motorlarla uyumluluk için korunur.

    potential_engine.py ve bazı eski analiz motorları bu fonksiyonu bekliyor.
    Yeni rol analiz sistemi oyuncu_rol_verisi_getir kullanır ama eski sistemler
    bozulmasın diye oyuncu_degerlerini_getir fonksiyonu da güncel veriyle çalışır.
    """

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT *
            FROM players
            WHERE id = %s
            LIMIT 1;
            """,
            (player_id,)
        )

        player_row = cursor.fetchone()
        column_names = [desc[0] for desc in cursor.description]

        cursor.close()

        if player_row is None:
            player_data = {}
        else:
            player_data = dict(zip(column_names, player_row))

    except Exception as e:
        print("Oyuncu temel bilgileri alınırken hata oluştu:")
        print(repr(e))
        player_data = {}

    finally:
        conn.close()

    stats = oyuncu_rol_verisi_getir(player_id)

    if stats is None and len(player_data) == 0:
        return None

    if stats is None:
        stats = {}

    def get_player_value(keys, default=None):
        for key in keys:
            if key in player_data and player_data[key] is not None:
                return player_data[key]
        return default

    age = get_player_value(
        ["age", "yas"],
        stats.get("age", 25)
    )

    market_value = get_player_value(
        ["market_value", "market_value_eur", "value", "piyasa_degeri"],
        0
    )

    position = get_player_value(
        ["position", "primary_position", "mevki"],
        stats.get("position", "Unknown")
    )

    secondary_position = get_player_value(
        ["secondary_position", "second_position", "ikinci_mevki"],
        stats.get("secondary_position", "None")
    )

    technical_avg = safe_float(
        get_player_value(
            ["technical_avg", "technical_average", "technical", "teknik_ortalama"],
            50
        )
    )

    physical_avg = safe_float(
        get_player_value(
            ["physical_avg", "physical_average", "physical", "fizik_ortalama"],
            50
        )
    )

    mental_avg = safe_float(
        get_player_value(
            ["mental_avg", "mental_average", "mental", "mental_ortalama"],
            50
        )
    )

    potential = safe_float(
        get_player_value(
            ["potential", "potential_score", "potansiyel"],
            50
        )
    )

    injury_risk = safe_float(
        get_player_value(
            ["injury_risk", "sakatlik_riski"],
            50
        )
    )

    minutes = safe_float(stats.get("minutes", 0))
    goals = safe_float(stats.get("goals", 0))
    assists = safe_float(stats.get("assists", 0))
    xg = safe_float(stats.get("xg", 0))
    xa = safe_float(stats.get("xa", 0))

    return {
        "id": player_id,

        "full_name": get_player_value(
            ["full_name", "name", "player_name"],
            stats.get("full_name", "Unknown")
        ),

        "age": safe_float(age),
        "position": position,
        "secondary_position": secondary_position,
        "market_value": safe_float(market_value),

        "technical_avg": technical_avg,
        "technical_average": technical_avg,
        "technical": technical_avg,
        "technical_score": technical_avg,

        "physical_avg": physical_avg,
        "physical_average": physical_avg,
        "physical": physical_avg,
        "physical_score": physical_avg,

        "mental_avg": mental_avg,
        "mental_average": mental_avg,
        "mental": mental_avg,
        "mental_score": mental_avg,

        "potential": potential,
        "potential_score": potential,
        "injury_risk": injury_risk,

        "season": stats.get("season"),
        "competition": stats.get("competition"),

        "minutes": minutes,
        "minutes_played": minutes,
        "goals": goals,
        "assists": assists,
        "xg": xg,
        "xa": xa,

        "goals_90": safe_float(stats.get("goals_90", 0)),
        "assists_90": safe_float(stats.get("assists_90", 0)),
        "xg_90": safe_float(stats.get("xg_90", 0)),
        "xa_90": safe_float(stats.get("xa_90", 0)),
        "goal_contribution_90": safe_float(stats.get("goal_contribution_90", 0)),

        "shots": safe_float(stats.get("shots", 0)),
        "shots_on_target": safe_float(stats.get("shots_on_target", 0)),
        "shots_90": safe_float(stats.get("shots_90", 0)),
        "shots_on_target_90": safe_float(stats.get("shots_on_target_90", 0)),

        "key_passes": safe_float(stats.get("key_passes", 0)),
        "key_passes_90": safe_float(stats.get("key_passes_90", 0)),

        "successful_dribbles": safe_float(stats.get("successful_dribbles", 0)),
        "successful_dribbles_90": safe_float(stats.get("successful_dribbles_90", 0)),

        "pass_accuracy": safe_float(stats.get("pass_accuracy", 0)),

        "tackles": safe_float(stats.get("tackles", 0)),
        "tackles_90": safe_float(stats.get("tackles_90", 0)),

        "interceptions": safe_float(stats.get("interceptions", 0)),
        "interceptions_90": safe_float(stats.get("interceptions_90", 0)),

        "clearances": safe_float(stats.get("clearances", 0)),
        "clearances_90": safe_float(stats.get("clearances_90", 0)),

        "aerial_duels_won": safe_float(stats.get("aerial_duels_won", 0)),
        "aerial_duels_won_90": safe_float(stats.get("aerial_duels_won_90", 0)),

        "pace": safe_float(get_player_value(["pace"], 50)),
        "acceleration": safe_float(get_player_value(["acceleration"], 50)),
        "stamina": safe_float(get_player_value(["stamina"], 50)),
        "strength": safe_float(get_player_value(["strength"], 50)),
        "pressing": safe_float(get_player_value(["pressing"], 50)),
        "decision_making": safe_float(get_player_value(["decision_making"], 50))
    }