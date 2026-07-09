from db import get_connection
import os
import json
import csv
import shutil
from datetime import datetime


# ============================================================
# GENEL YARDIMCI FONKSİYONLAR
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


def clamp(value, min_value=0, max_value=100):
    value = safe_float(value)

    if value < min_value:
        return min_value

    if value > max_value:
        return max_value

    return value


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


def shortlist_output_klasoru_getir():
    proje_klasoru = proje_klasoru_getir()

    output_klasoru = os.path.join(
        proje_klasoru,
        "outputs",
        "shortlists"
    )

    os.makedirs(output_klasoru, exist_ok=True)

    return output_klasoru


# ============================================================
# TAKIM EŞLEŞTİRME / HEDEF TAKIMI HARİÇ TUTMA
# ============================================================

TEAM_ALIAS_GROUPS = [
    ["liverpool", "lfc"],
    ["manchester city", "man city", "city"],
    ["manchester united", "man united", "man utd", "united"],
    ["arsenal"],
    ["chelsea"],
    ["tottenham", "spurs", "tottenham hotspur"],
    ["newcastle", "newcastle united"],
    ["aston villa", "villa"],
    ["brighton", "brighton and hove albion"],
    ["fenerbahce", "fenerbahçe"],
    ["galatasaray"],
    ["besiktas", "beşiktaş"],
    ["goztepe", "göztepe"]
]


def takim_adi_eslesiyor(takim_1, takim_2):
    """
    Hedef takım ile oyuncunun mevcut takımını eşleştirir.
    Amaç: Liverpool için arama yapılırken Liverpool oyuncularını kısa listeden çıkarmak.
    """

    t1 = normalize_text(takim_1)
    t2 = normalize_text(takim_2)

    if t1 == "" or t2 == "":
        return False

    if t1 == t2:
        return True

    for grup in TEAM_ALIAS_GROUPS:
        temiz_grup = [normalize_text(x) for x in grup]

        if t1 in temiz_grup and t2 in temiz_grup:
            return True

    # Güvenli kısmi eşleşme
    # Örn: "Liverpool FC" - "liverpool"
    if len(t1) >= 6 and len(t2) >= 6:
        if t1 in t2 or t2 in t1:
            return True

    return False


# ============================================================
# VERİTABANI KOLON KONTROLÜ
# ============================================================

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

    if "current_team_id" in player_columns:
        team_join = "LEFT JOIN teams t ON p.current_team_id = t.id"
        team_expr = "t.name"
    else:
        team_join = ""
        team_expr = "NULL"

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
# PROFİLLER
# ============================================================

ROLE_TARGETS = {
    "attacker": {
        "display_name": "Hücumcu / Skorer",
        "xg_90": 0.30,
        "xa_90": 0.08,
        "goal_contribution_90": 0.40,
        "goals_90": 0.25,
        "assists_90": 0.08
    },
    "creator": {
        "display_name": "Yaratıcı Oyuncu",
        "xg_90": 0.12,
        "xa_90": 0.18,
        "goal_contribution_90": 0.30,
        "goals_90": 0.10,
        "assists_90": 0.16
    },
    "winger": {
        "display_name": "Kanat Oyuncusu",
        "xg_90": 0.18,
        "xa_90": 0.16,
        "goal_contribution_90": 0.32,
        "goals_90": 0.16,
        "assists_90": 0.12
    },
    "forward": {
        "display_name": "Forvet",
        "xg_90": 0.35,
        "xa_90": 0.06,
        "goal_contribution_90": 0.42,
        "goals_90": 0.30,
        "assists_90": 0.06
    },
    "balanced": {
        "display_name": "Dengeli Hücum Profili",
        "xg_90": 0.20,
        "xa_90": 0.12,
        "goal_contribution_90": 0.30,
        "goals_90": 0.16,
        "assists_90": 0.10
    }
}


def rol_profili_bul(rol_tipi):
    rol_tipi = normalize_text(rol_tipi)

    if rol_tipi in ROLE_TARGETS:
        return rol_tipi, ROLE_TARGETS[rol_tipi]

    aliases = {
        "hucumcu": "attacker",
        "hücumcu": "attacker",
        "skorer": "attacker",
        "golcu": "forward",
        "forvet": "forward",
        "kanat": "winger",
        "wing": "winger",
        "winger": "winger",
        "yaratici": "creator",
        "yaratıcı": "creator",
        "creator": "creator",
        "oyun kurucu": "creator",
        "balanced": "balanced",
        "dengeli": "balanced"
    }

    for alias, key in aliases.items():
        if normalize_text(alias) == rol_tipi:
            return key, ROLE_TARGETS[key]

    return "balanced", ROLE_TARGETS["balanced"]


def taktik_bonuslari_hesapla(taktik_adi, aday):
    taktik = normalize_text(taktik_adi)

    puan = 0
    notlar = []

    minutes = safe_float(aday.get("minutes"))
    xg_90 = safe_float(aday.get("xg_90"))
    xa_90 = safe_float(aday.get("xa_90"))
    contribution_90 = safe_float(aday.get("goal_contribution_90"))

    if "gegen" in taktik or "press" in taktik or "pres" in taktik:
        if minutes >= 2000:
            puan += 4
            notlar.append("Yüksek dakika yükü, yoğun pres/tempo sistemi için olumlu.")
        if contribution_90 >= 0.45:
            puan += 5
            notlar.append("Gol katkısı, geçiş ve pres sonrası hücumlar için güçlü sinyal veriyor.")

    elif "possession" in taktik or "pas" in taktik or "topa sahip" in taktik:
        if xa_90 >= 0.16:
            puan += 6
            notlar.append("xA/90 değeri topa sahip olma oyununda yaratıcı katkı sunabilir.")
        if contribution_90 >= 0.35:
            puan += 3
            notlar.append("Skor katkısı pozisyon oyunu için destekleyici.")

    elif "counter" in taktik or "kontra" in taktik or "gecis" in taktik or "geçiş" in taktik:
        if xg_90 >= 0.25:
            puan += 5
            notlar.append("xG/90 değeri hızlı geçişlerde bitirici tehdit gösterebilir.")
        if contribution_90 >= 0.40:
            puan += 5
            notlar.append("Gol katkısı/90 geçiş oyunu için uygun.")

    elif "wing" in taktik or "kanat" in taktik:
        if xa_90 >= 0.16:
            puan += 6
            notlar.append("xA/90 kanat oyunu için servis kalitesi sinyali veriyor.")
        if xg_90 >= 0.18:
            puan += 3
            notlar.append("Kanattan içe kat ederek gol tehdidi oluşturabilir.")

    elif "low" in taktik or "block" in taktik or "blok" in taktik:
        if contribution_90 >= 0.25:
            puan += 5
            notlar.append("Sınırlı fırsatları skor katkısına çevirebilme sinyali var.")

    return puan, notlar


def takim_bonuslari_hesapla(takim_adi, aday):
    takim = normalize_text(takim_adi)

    puan = 0
    notlar = []

    xg_90 = safe_float(aday.get("xg_90"))
    xa_90 = safe_float(aday.get("xa_90"))
    contribution_90 = safe_float(aday.get("goal_contribution_90"))

    if "liverpool" in takim:
        if contribution_90 >= 0.40:
            puan += 5
            notlar.append("Liverpool profili için yüksek skor katkısı olumlu.")
        if xg_90 >= 0.25 and xa_90 >= 0.10:
            puan += 5
            notlar.append("Hem gol tehdidi hem yaratıcılık Liverpool hücum yapısına uyabilir.")

    elif "manchester city" in takim or "man city" in takim or takim == "city":
        if xa_90 >= 0.16:
            puan += 6
            notlar.append("Manchester City profili için yaratıcılık ve servis kalitesi olumlu.")
        if contribution_90 >= 0.30:
            puan += 3
            notlar.append("Pozisyon oyununda skor katkısı sunabilir.")

    elif "arsenal" in takim:
        if xg_90 >= 0.20 and xa_90 >= 0.12:
            puan += 6
            notlar.append("Arsenal profili için çok yönlü hücum katkısı olumlu.")
        if contribution_90 >= 0.35:
            puan += 4
            notlar.append("Dinamik hücum yapısına katkı verebilir.")

    elif "fenerbahce" in takim or "fenerbahçe" in takim:
        if contribution_90 >= 0.35:
            puan += 5
            notlar.append("Fenerbahçe gibi dominant takım için skor katkısı olumlu.")

    elif "galatasaray" in takim:
        if contribution_90 >= 0.35:
            puan += 5
            notlar.append("Galatasaray profili için büyük takım skor katkısı beklentisine uyabilir.")

    elif "besiktas" in takim or "beşiktaş" in takim:
        if contribution_90 >= 0.30:
            puan += 5
            notlar.append("Beşiktaş için tempo ve skor katkısı açısından izlenebilir.")

    return puan, notlar


# ============================================================
# ADAY VERİLERİ
# ============================================================

def adaylari_getir(
    season="2024/2025",
    competition="EPL",
    min_minutes=700,
    source_limit=2000
):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        base_select = oyuncu_select_sorgusu_olustur(cursor)

        cursor.execute(
            base_select
            + """
            WHERE ps.season = %s
            AND ps.competition = %s
            AND COALESCE(ps.minutes_played, 0) >= %s
            ORDER BY
                CASE
                    WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                    ELSE 1
                END,
                ps.minutes_played DESC
            LIMIT %s;
            """,
            (
                season,
                competition,
                min_minutes,
                source_limit
            )
        )

        rows = cursor.fetchall()
        cursor.close()

        adaylar = []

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

            adaylar.append(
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

        return adaylar

    except Exception as e:
        print("Adaylar alınırken hata oluştu:")
        print(repr(e))
        return []

    finally:
        conn.close()


# ============================================================
# SKORLAMA
# ============================================================

def metrik_hedef_skoru(deger, hedef, agirlik):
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


def aday_skorla(aday, hedef_takim, hedef_taktik, rol_tipi):
    rol_key, rol_profili = rol_profili_bul(rol_tipi)

    skor = 35
    nedenler = []
    riskler = []

    minutes = safe_float(aday.get("minutes"))
    age = safe_int(aday.get("age"))
    xg_90 = safe_float(aday.get("xg_90"))
    xa_90 = safe_float(aday.get("xa_90"))
    goals_90 = safe_float(aday.get("goals_90"))
    assists_90 = safe_float(aday.get("assists_90"))
    contribution_90 = safe_float(aday.get("goal_contribution_90"))
    goal_minus_xg = safe_float(aday.get("goal_minus_xg"))

    if minutes >= 2500:
        skor += 10
        nedenler.append("Yüksek dakika almış, veri güvenilirliği güçlü.")
    elif minutes >= 1500:
        skor += 7
        nedenler.append("Dakika örneklemi yeterli.")
    elif minutes >= 700:
        skor += 3
        nedenler.append("Dakika örneklemi kabul edilebilir.")
    else:
        skor -= 8
        riskler.append("Dakika örneklemi düşük.")

    skor += metrik_hedef_skoru(xg_90, rol_profili["xg_90"], 14)
    skor += metrik_hedef_skoru(xa_90, rol_profili["xa_90"], 14)
    skor += metrik_hedef_skoru(goals_90, rol_profili["goals_90"], 10)
    skor += metrik_hedef_skoru(assists_90, rol_profili["assists_90"], 8)
    skor += metrik_hedef_skoru(contribution_90, rol_profili["goal_contribution_90"], 16)

    if xg_90 >= rol_profili["xg_90"]:
        nedenler.append(f"xG/90 rol ihtiyacına uygun: {round(xg_90, 2)}.")
    else:
        riskler.append(f"xG/90 rol hedefinin altında olabilir: {round(xg_90, 2)}.")

    if xa_90 >= rol_profili["xa_90"]:
        nedenler.append(f"xA/90 rol ihtiyacına uygun: {round(xa_90, 2)}.")
    else:
        riskler.append(f"xA/90 rol hedefinin altında olabilir: {round(xa_90, 2)}.")

    if contribution_90 >= rol_profili["goal_contribution_90"]:
        nedenler.append(f"Gol katkısı/90 güçlü: {round(contribution_90, 2)}.")
    else:
        riskler.append(f"Gol katkısı/90 takip edilmeli: {round(contribution_90, 2)}.")

    taktik_bonus, taktik_notlari = taktik_bonuslari_hesapla(
        hedef_taktik,
        aday
    )

    takim_bonus, takim_notlari = takim_bonuslari_hesapla(
        hedef_takim,
        aday
    )

    skor += taktik_bonus
    skor += takim_bonus

    for not_item in taktik_notlari:
        nedenler.append(not_item)

    for not_item in takim_notlari:
        nedenler.append(not_item)

    if age > 0:
        if age <= 23:
            skor += 5
            nedenler.append("Yaş profili gelişim ve yeniden satış açısından olumlu.")
        elif age <= 28:
            skor += 3
            nedenler.append("Yaş profili prime dönem için uygun.")
        elif age >= 32:
            skor -= 8
            riskler.append("Yaş faktörü transfer riskini artırabilir.")

    if goal_minus_xg >= 7:
        skor -= 4
        riskler.append("Gol sayısı xG değerinin oldukça üstünde, sürdürülebilirlik kontrol edilmeli.")
    elif goal_minus_xg <= -5:
        skor -= 5
        riskler.append("Oyuncu xG değerinin altında gol üretmiş, bitiricilik incelenmeli.")

    skor = round(clamp(skor), 2)

    if skor >= 85:
        seviye = "Çok güçlü aday"
    elif skor >= 75:
        seviye = "Güçlü aday"
    elif skor >= 65:
        seviye = "İzlenebilir aday"
    elif skor >= 50:
        seviye = "Fırsat / düşük maliyet adayı"
    else:
        seviye = "Zayıf aday"

    return {
        "score": skor,
        "level": seviye,
        "role_key": rol_key,
        "role_display": rol_profili["display_name"],
        "reasons": nedenler,
        "risks": riskler
    }


def kisa_liste_olustur(
    hedef_takim,
    hedef_taktik,
    rol_tipi="balanced",
    season="2024/2025",
    competition="EPL",
    min_minutes=700,
    top_n=10
):
    adaylar = adaylari_getir(
        season,
        competition,
        min_minutes
    )

    skorlanmis_adaylar = []
    hedef_takimdan_cikarilan_sayi = 0

    for aday in adaylar:
        aday_takimi = aday.get("team")

        if takim_adi_eslesiyor(aday_takimi, hedef_takim):
            hedef_takimdan_cikarilan_sayi += 1
            continue

        skor = aday_skorla(
            aday,
            hedef_takim,
            hedef_taktik,
            rol_tipi
        )

        aday_kopya = dict(aday)
        aday_kopya["shortlist_score"] = skor["score"]
        aday_kopya["shortlist_level"] = skor["level"]
        aday_kopya["role_display"] = skor["role_display"]
        aday_kopya["reasons"] = skor["reasons"]
        aday_kopya["risks"] = skor["risks"]

        skorlanmis_adaylar.append(aday_kopya)

    skorlanmis_adaylar = sorted(
        skorlanmis_adaylar,
        key=lambda x: x["shortlist_score"],
        reverse=True
    )

    return {
        "candidates": skorlanmis_adaylar[:top_n],
        "excluded_target_team_count": hedef_takimdan_cikarilan_sayi
    }


# ============================================================
# RAPOR
# ============================================================

def transfer_kisa_liste_raporu_olustur(
    hedef_takim,
    hedef_taktik,
    rol_tipi="balanced",
    season="2024/2025",
    competition="EPL",
    min_minutes=700,
    top_n=10
):
    rol_key, rol_profili = rol_profili_bul(rol_tipi)

    sonuc = kisa_liste_olustur(
        hedef_takim,
        hedef_taktik,
        rol_tipi,
        season,
        competition,
        min_minutes,
        top_n
    )

    adaylar = sonuc["candidates"]
    excluded_count = sonuc["excluded_target_team_count"]

    rapor = f"""
========================================
      KOÇ AI TRANSFER KISA LİSTE RAPORU
========================================

Hedef Takım: {hedef_takim}
Hedef Taktik: {hedef_taktik}
Aranan Rol: {rol_profili['display_name']}
Veri Sezonu: {season}
Veri Ligi: {competition}
Minimum Dakika: {min_minutes}
Aday Sayısı: {len(adaylar)}
Hedef Takım Oyuncuları: Hariç tutuldu
Hariç Tutulan Hedef Takım Oyuncusu Sayısı: {excluded_count}

========================================
1. KISA LİSTE SONUÇLARI
========================================
"""

    if len(adaylar) == 0:
        rapor += """
Bu kriterlere uygun oyuncu bulunamadı.
Minimum dakika, lig veya sezon kriterini gevşetmeyi deneyebilirsin.
"""
        return rapor

    for sira, aday in enumerate(adaylar, start=1):
        rapor += f"""
{sira}. Oyuncu: {aday['full_name']}
Takım: {aday['team']}
Yaş: {aday['age']}
Mevki: {aday['position']}
Veri: {aday['season']} - {aday['competition']}
Kısa Liste Skoru: %{aday['shortlist_score']}
Seviye: {aday['shortlist_level']}
Rol Profili: {aday['role_display']}

Temel Veriler:
- Dakika: {int(aday['minutes'])}
- Gol: {int(aday['goals'])}
- Asist: {int(aday['assists'])}
- xG: {round(aday['xg'], 2)}
- xA: {round(aday['xa'], 2)}

90 Dakika Verileri:
- Gol / 90: {round(aday['goals_90'], 2)}
- Asist / 90: {round(aday['assists_90'], 2)}
- xG / 90: {round(aday['xg_90'], 2)}
- xA / 90: {round(aday['xa_90'], 2)}
- Gol Katkısı / 90: {round(aday['goal_contribution_90'], 2)}

Güçlü Nedenler:
"""

        if len(aday["reasons"]) == 0:
            rapor += "- Belirgin güçlü neden bulunamadı.\n"
        else:
            for neden in aday["reasons"][:5]:
                rapor += f"- {neden}\n"

        rapor += "\nRiskler / Kontrol Edilecekler:\n"

        if len(aday["risks"]) == 0:
            rapor += "- Belirgin risk görünmüyor. Video analiziyle doğrulanmalı.\n"
        else:
            for risk in aday["risks"][:5]:
                rapor += f"- {risk}\n"

        rapor += "\n----------------------------------------\n"

    en_iyi = adaylar[0]

    rapor += f"""
========================================
2. KOÇ AI ÖNERİSİ
========================================

En yüksek skorlu aday: {en_iyi['full_name']}
Skor: %{en_iyi['shortlist_score']}
Takım: {en_iyi['team']}
Rol Profili: {en_iyi['role_display']}

KOÇ AI Yorumu:
Bu kısa liste, mevcut veri tabanındaki oyuncuların hedef takım, hedef taktik,
aranan rol, xG/xA, gol-asist katkısı, dakika ve temel risk sinyallerine göre
sıralanmasıyla oluşturulmuştur.

Önemli Not:
Hedef takımın mevcut oyuncuları kısa listeye dahil edilmemiştir.
Örneğin Liverpool için arama yapılıyorsa Liverpool oyuncuları otomatik çıkarılır.

Not:
Bu sonuç doğrudan transfer kararı değildir. Son karar için oyuncu maliyeti,
sakatlık geçmişi, maaş beklentisi, karakter analizi, lig adaptasyonu ve video
scout raporu ayrıca değerlendirilmelidir.
"""

    return rapor


# ============================================================
# RAPOR ARŞİVLEME
# ============================================================

def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        temiz = satir.strip()

        if temiz.startswith(baslik + ":"):
            parcalar = temiz.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


def shortlist_report_id_olustur(hedef_takim, hedef_taktik, rol_tipi, season, competition, tarih):
    return (
        dosya_adi_temizle(hedef_takim)
        + "_"
        + dosya_adi_temizle(hedef_taktik)
        + "_"
        + dosya_adi_temizle(rol_tipi)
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


def latest_shortlist_kopyala(txt_dosya_yolu):
    output_klasoru = shortlist_output_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_shortlist_report.txt"
    )

    shutil.copyfile(
        txt_dosya_yolu,
        latest_yolu
    )

    return latest_yolu


def shortlist_index_csv_guncelle(metadata):
    output_klasoru = shortlist_output_klasoru_getir()

    index_yolu = os.path.join(
        output_klasoru,
        "shortlist_report_index.csv"
    )

    alanlar = [
        "created_at",
        "shortlist_id",
        "target_team",
        "target_tactic",
        "role_type",
        "data_season",
        "data_league",
        "best_candidate",
        "best_score",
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
                "shortlist_id": metadata.get("shortlist_id"),
                "target_team": metadata.get("target_team"),
                "target_tactic": metadata.get("target_tactic"),
                "role_type": metadata.get("role_type"),
                "data_season": metadata.get("data_season"),
                "data_league": metadata.get("data_league"),
                "best_candidate": metadata.get("best_candidate"),
                "best_score": metadata.get("best_score"),
                "txt_path": metadata.get("txt_path"),
                "json_path": metadata.get("json_path")
            }
        )

    return index_yolu


def transfer_kisa_liste_raporunu_kaydet(
    rapor_metni,
    hedef_takim,
    hedef_taktik,
    rol_tipi="balanced",
    season="2024/2025",
    competition="EPL"
):
    try:
        output_klasoru = shortlist_output_klasoru_getir()

        tarih = datetime.now().strftime("%Y%m%d_%H%M%S")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        shortlist_id = shortlist_report_id_olustur(
            hedef_takim,
            hedef_taktik,
            rol_tipi,
            season,
            competition,
            tarih
        )

        txt_dosya_yolu = os.path.join(
            output_klasoru,
            shortlist_id + ".txt"
        )

        json_dosya_yolu = os.path.join(
            output_klasoru,
            shortlist_id + ".json"
        )

        txt_rapor_kaydet(
            rapor_metni,
            txt_dosya_yolu
        )

        best_candidate = rapordan_satir_degeri_al(
            rapor_metni,
            "En yüksek skorlu aday"
        )

        best_score = rapordan_satir_degeri_al(
            rapor_metni,
            "Skor"
        )

        metadata = {
            "created_at": created_at,
            "shortlist_id": shortlist_id,
            "target_team": hedef_takim,
            "target_tactic": hedef_taktik,
            "role_type": rol_tipi,
            "data_season": season,
            "data_league": competition,
            "best_candidate": best_candidate,
            "best_score": best_score,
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

        latest_yolu = latest_shortlist_kopyala(
            txt_dosya_yolu
        )

        index_yolu = shortlist_index_csv_guncelle(
            metadata
        )

        print("\nKısa liste raporu dosyaya kaydedildi:")
        print(txt_dosya_yolu)

        print("\nKısa liste metadata dosyası oluşturuldu:")
        print(json_dosya_yolu)

        print("\nSon kısa liste kopyası oluşturuldu:")
        print(latest_yolu)

        print("\nKısa liste index dosyası güncellendi:")
        print(index_yolu)

        return txt_dosya_yolu

    except Exception as e:
        print("Kısa liste raporu kaydedilirken hata oluştu:")
        print(repr(e))
        return None


def son_kisa_liste_raporlarini_listele(limit=10):
    output_klasoru = shortlist_output_klasoru_getir()

    index_yolu = os.path.join(
        output_klasoru,
        "shortlist_report_index.csv"
    )

    if not os.path.exists(index_yolu):
        return []

    raporlar = []

    try:
        with open(index_yolu, "r", encoding="utf-8-sig", newline="") as csvfile:
            reader = csv.DictReader(csvfile)

            for row in reader:
                raporlar.append(row)

        raporlar = list(reversed(raporlar))

        return raporlar[:limit]

    except Exception as e:
        print("Kısa liste raporları listelenirken hata oluştu:")
        print(repr(e))
        return []


def kisa_liste_raporu_oku(dosya_yolu):
    try:
        with open(dosya_yolu, "r", encoding="utf-8") as dosya:
            return dosya.read()

    except Exception as e:
        print("Kısa liste raporu okunurken hata oluştu:")
        print(repr(e))
        return None


def son_kisa_liste_raporunu_oku():
    output_klasoru = shortlist_output_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_shortlist_report.txt"
    )

    if not os.path.exists(latest_yolu):
        return None

    return kisa_liste_raporu_oku(latest_yolu)