from db import get_connection
import os
import json
import csv
import shutil
from datetime import datetime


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


def comparison_output_klasoru_getir():
    proje_klasoru = proje_klasoru_getir()

    output_klasoru = os.path.join(
        proje_klasoru,
        "outputs",
        "player_comparisons"
    )

    os.makedirs(output_klasoru, exist_ok=True)

    return output_klasoru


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
            ps.xg,
            ps.xa
        FROM player_stats ps
        JOIN players p ON ps.player_id = p.id
        {team_join}
    """

    return select_sql


# ============================================================
# VERİ GETİRME
# ============================================================

def oyuncu_verisi_getir(player_name, season="2024/2025", competition="EPL"):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        base_select = oyuncu_select_sorgusu_olustur(cursor)

        cursor.execute(
            base_select
            + """
            WHERE LOWER(TRIM(p.full_name)) = LOWER(TRIM(%s))
            AND ps.season = %s
            AND ps.competition = %s
            LIMIT 1;
            """,
            (player_name, season, competition)
        )

        sonuc = cursor.fetchone()

        if sonuc is None:
            cursor.execute(
                base_select
                + """
                WHERE LOWER(TRIM(p.full_name)) = LOWER(TRIM(%s))
                ORDER BY
                    CASE
                        WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                        ELSE 1
                    END,
                    ps.minutes_played DESC
                LIMIT 1;
                """,
                (player_name,)
            )

            sonuc = cursor.fetchone()

        if sonuc is None:
            cursor.execute(
                base_select
                + """
                WHERE LOWER(p.full_name) LIKE LOWER(%s)
                ORDER BY
                    CASE
                        WHEN ps.season = %s AND ps.competition = %s THEN 0
                        ELSE 1
                    END,
                    CASE
                        WHEN COALESCE(ps.xg, 0) > 0 OR COALESCE(ps.xa, 0) > 0 THEN 0
                        ELSE 1
                    END,
                    ps.minutes_played DESC
                LIMIT 1;
                """,
                (
                    "%" + player_name + "%",
                    season,
                    competition
                )
            )

            sonuc = cursor.fetchone()

        cursor.close()

        if sonuc is None:
            return None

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
        xg = safe_float(xg)
        xa = safe_float(xa)

        goals_90 = per90(goals, minutes)
        assists_90 = per90(assists, minutes)
        xg_90 = per90(xg, minutes)
        xa_90 = per90(xa, minutes)
        goal_contribution_90 = per90(goals + assists, minutes)

        return {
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
            "shots": shots,
            "shots_on_target": shots_on_target,
            "key_passes": key_passes,
            "successful_dribbles": successful_dribbles,
            "xg": xg,
            "xa": xa,

            "goals_90": goals_90,
            "assists_90": assists_90,
            "xg_90": xg_90,
            "xa_90": xa_90,
            "goal_contribution_90": goal_contribution_90,

            "goal_minus_xg": goals - xg,
            "assist_minus_xa": assists - xa
        }

    except Exception as e:
        print("Oyuncu karşılaştırma verisi alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


# ============================================================
# SKORLAMA
# ============================================================

def hucum_skoru_hesapla(veri):
    skor = 40

    minutes = safe_float(veri.get("minutes"))
    xg_90 = safe_float(veri.get("xg_90"))
    xa_90 = safe_float(veri.get("xa_90"))
    goals_90 = safe_float(veri.get("goals_90"))
    assists_90 = safe_float(veri.get("assists_90"))
    goal_contribution_90 = safe_float(veri.get("goal_contribution_90"))
    goal_minus_xg = safe_float(veri.get("goal_minus_xg"))

    if minutes >= 2500:
        skor += 10
    elif minutes >= 1500:
        skor += 7
    elif minutes >= 700:
        skor += 3
    else:
        skor -= 8

    if xg_90 >= 0.55:
        skor += 15
    elif xg_90 >= 0.35:
        skor += 10
    elif xg_90 >= 0.18:
        skor += 5

    if xa_90 >= 0.30:
        skor += 15
    elif xa_90 >= 0.18:
        skor += 10
    elif xa_90 >= 0.10:
        skor += 5

    if goals_90 >= 0.60:
        skor += 10
    elif goals_90 >= 0.35:
        skor += 7
    elif goals_90 >= 0.18:
        skor += 4

    if assists_90 >= 0.35:
        skor += 10
    elif assists_90 >= 0.20:
        skor += 7
    elif assists_90 >= 0.10:
        skor += 4

    if goal_contribution_90 >= 0.90:
        skor += 10
    elif goal_contribution_90 >= 0.60:
        skor += 7
    elif goal_contribution_90 >= 0.35:
        skor += 4

    if goal_minus_xg >= 8:
        skor -= 4
    elif goal_minus_xg <= -6:
        skor -= 6

    return round(clamp(skor), 2)


def fark_yorumu(metrik_adi, deger1, deger2, oyuncu1, oyuncu2, buyuk_iyi=True):
    deger1 = safe_float(deger1)
    deger2 = safe_float(deger2)

    fark = deger1 - deger2

    if abs(fark) < 0.01:
        return f"{metrik_adi}: İki oyuncu birbirine çok yakın."

    if buyuk_iyi:
        if fark > 0:
            return f"{metrik_adi}: {oyuncu1} daha önde."
        else:
            return f"{metrik_adi}: {oyuncu2} daha önde."

    if fark < 0:
        return f"{metrik_adi}: {oyuncu1} daha avantajlı."

    return f"{metrik_adi}: {oyuncu2} daha avantajlı."


def genel_kazanan_belirle(veri1, veri2, skor1, skor2):
    if abs(skor1 - skor2) < 3:
        return "İki oyuncu genel hücum profili açısından birbirine çok yakın."

    if skor1 > skor2:
        return f"Genel hücum profili açısından {veri1['full_name']} daha avantajlı görünüyor."

    return f"Genel hücum profili açısından {veri2['full_name']} daha avantajlı görünüyor."


def karar_metni_olustur(veri1, veri2, skor1, skor2):
    if abs(skor1 - skor2) < 3:
        return "Yakın seviye"

    if skor1 > skor2:
        return f"{veri1['full_name']} önde"

    return f"{veri2['full_name']} önde"


# ============================================================
# RAPOR
# ============================================================

def oyuncu_karsilastirma_raporu_olustur(
    oyuncu_adi_1,
    oyuncu_adi_2,
    season="2024/2025",
    competition="EPL"
):
    veri1 = oyuncu_verisi_getir(
        oyuncu_adi_1,
        season,
        competition
    )

    veri2 = oyuncu_verisi_getir(
        oyuncu_adi_2,
        season,
        competition
    )

    if veri1 is None and veri2 is None:
        return "İki oyuncu da veri tabanında bulunamadı."

    if veri1 is None:
        return f"{oyuncu_adi_1} veri tabanında bulunamadı."

    if veri2 is None:
        return f"{oyuncu_adi_2} veri tabanında bulunamadı."

    skor1 = hucum_skoru_hesapla(veri1)
    skor2 = hucum_skoru_hesapla(veri2)

    kazanan_yorumu = genel_kazanan_belirle(
        veri1,
        veri2,
        skor1,
        skor2
    )

    karar_metni = karar_metni_olustur(
        veri1,
        veri2,
        skor1,
        skor2
    )

    rapor = f"""
========================================
      KOÇ AI OYUNCU KARŞILAŞTIRMA RAPORU v2
========================================

1. Oyuncu: {veri1['full_name']}
Takım: {veri1['team']}
Yaş: {veri1['age']}
Mevki: {veri1['position']}
Veri: {veri1['season']} - {veri1['competition']}

2. Oyuncu: {veri2['full_name']}
Takım: {veri2['team']}
Yaş: {veri2['age']}
Mevki: {veri2['position']}
Veri: {veri2['season']} - {veri2['competition']}

========================================
1. TEMEL KARŞILAŞTIRMA
========================================

Dakika:
- {veri1['full_name']}: {int(veri1['minutes'])}
- {veri2['full_name']}: {int(veri2['minutes'])}

Gol:
- {veri1['full_name']}: {int(veri1['goals'])}
- {veri2['full_name']}: {int(veri2['goals'])}

Asist:
- {veri1['full_name']}: {int(veri1['assists'])}
- {veri2['full_name']}: {int(veri2['assists'])}

xG:
- {veri1['full_name']}: {round(veri1['xg'], 2)}
- {veri2['full_name']}: {round(veri2['xg'], 2)}

xA:
- {veri1['full_name']}: {round(veri1['xa'], 2)}
- {veri2['full_name']}: {round(veri2['xa'], 2)}

========================================
2. 90 DAKİKA BAŞINA KARŞILAŞTIRMA
========================================

Gol / 90:
- {veri1['full_name']}: {round(veri1['goals_90'], 2)}
- {veri2['full_name']}: {round(veri2['goals_90'], 2)}

Asist / 90:
- {veri1['full_name']}: {round(veri1['assists_90'], 2)}
- {veri2['full_name']}: {round(veri2['assists_90'], 2)}

xG / 90:
- {veri1['full_name']}: {round(veri1['xg_90'], 2)}
- {veri2['full_name']}: {round(veri2['xg_90'], 2)}

xA / 90:
- {veri1['full_name']}: {round(veri1['xa_90'], 2)}
- {veri2['full_name']}: {round(veri2['xa_90'], 2)}

Gol Katkısı / 90:
- {veri1['full_name']}: {round(veri1['goal_contribution_90'], 2)}
- {veri2['full_name']}: {round(veri2['goal_contribution_90'], 2)}

========================================
3. BİTİRİCİLİK VE YARATICILIK
========================================

Gol - xG:
- {veri1['full_name']}: {round(veri1['goal_minus_xg'], 2)}
- {veri2['full_name']}: {round(veri2['goal_minus_xg'], 2)}

Asist - xA:
- {veri1['full_name']}: {round(veri1['assist_minus_xa'], 2)}
- {veri2['full_name']}: {round(veri2['assist_minus_xa'], 2)}

Yorum:
- {fark_yorumu('xG/90', veri1['xg_90'], veri2['xg_90'], veri1['full_name'], veri2['full_name'])}
- {fark_yorumu('xA/90', veri1['xa_90'], veri2['xa_90'], veri1['full_name'], veri2['full_name'])}
- {fark_yorumu('Gol katkısı/90', veri1['goal_contribution_90'], veri2['goal_contribution_90'], veri1['full_name'], veri2['full_name'])}

========================================
4. GENEL HÜCUM SKORU
========================================

{veri1['full_name']} Hücum Skoru: %{skor1}
{veri2['full_name']} Hücum Skoru: %{skor2}

KOÇ AI Yorumu:
{kazanan_yorumu}

========================================
5. KARAR
========================================

Karar Özeti: {karar_metni}
"""

    if abs(skor1 - skor2) < 3:
        rapor += """
Bu iki oyuncu arasında genel hücum verisi açısından çok net fark yok.
Karar için yaş, maaş, bonservis, sakatlık geçmişi, lig adaptasyonu ve taktik uyum ayrıca incelenmeli.
"""
    elif skor1 > skor2:
        rapor += f"""
Mevcut hücum verilerine göre {veri1['full_name']} daha güçlü aday görünüyor.
Ancak transfer kararı için maliyet, yaş, sakatlık geçmişi ve hedef sistem uyumu ayrıca değerlendirilmelidir.
"""
    else:
        rapor += f"""
Mevcut hücum verilerine göre {veri2['full_name']} daha güçlü aday görünüyor.
Ancak transfer kararı için maliyet, yaş, sakatlık geçmişi ve hedef sistem uyumu ayrıca değerlendirilmelidir.
"""

    return rapor


# ============================================================
# RAPORDAN BİLGİ ÇIKARMA
# ============================================================

def rapordan_satir_degeri_al(rapor_metni, baslik):
    if rapor_metni is None:
        return None

    satirlar = str(rapor_metni).splitlines()

    for satir in satirlar:
        temiz_satir = satir.strip()

        if temiz_satir.startswith(baslik + ":"):
            parcalar = temiz_satir.split(":", 1)

            if len(parcalar) == 2:
                return parcalar[1].strip()

    return None


def rapordan_hucum_skoru_al(rapor_metni, oyuncu_adi):
    if rapor_metni is None:
        return None

    satirlar = str(rapor_metni).splitlines()

    aranan_baslangic = oyuncu_adi + " Hücum Skoru:"

    for satir in satirlar:
        temiz = satir.strip()

        if temiz.startswith(aranan_baslangic):
            deger = temiz.split(":", 1)[1].strip()
            deger = deger.replace("%", "")

            try:
                return float(deger)
            except:
                return None

    return None


def rapordan_karar_ozeti_al(rapor_metni):
    return rapordan_satir_degeri_al(
        rapor_metni,
        "Karar Özeti"
    )


# ============================================================
# RAPOR KAYDETME / ARŞİV
# ============================================================

def comparison_report_id_olustur(oyuncu_adi_1, oyuncu_adi_2, season, competition, tarih):
    return (
        dosya_adi_temizle(oyuncu_adi_1)
        + "_vs_"
        + dosya_adi_temizle(oyuncu_adi_2)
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


def latest_comparison_kopyala(txt_dosya_yolu):
    output_klasoru = comparison_output_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_player_comparison.txt"
    )

    shutil.copyfile(
        txt_dosya_yolu,
        latest_yolu
    )

    return latest_yolu


def comparison_index_csv_guncelle(metadata):
    output_klasoru = comparison_output_klasoru_getir()

    index_yolu = os.path.join(
        output_klasoru,
        "player_comparison_index.csv"
    )

    alanlar = [
        "created_at",
        "comparison_id",
        "player_1",
        "player_2",
        "data_season",
        "data_league",
        "player_1_score",
        "player_2_score",
        "decision_summary",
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
                "comparison_id": metadata.get("comparison_id"),
                "player_1": metadata.get("player_1"),
                "player_2": metadata.get("player_2"),
                "data_season": metadata.get("data_season"),
                "data_league": metadata.get("data_league"),
                "player_1_score": metadata.get("player_1_score"),
                "player_2_score": metadata.get("player_2_score"),
                "decision_summary": metadata.get("decision_summary"),
                "txt_path": metadata.get("txt_path"),
                "json_path": metadata.get("json_path")
            }
        )

    return index_yolu


def oyuncu_karsilastirma_raporunu_kaydet(
    rapor_metni,
    oyuncu_adi_1,
    oyuncu_adi_2,
    season="2024/2025",
    competition="EPL"
):
    try:
        output_klasoru = comparison_output_klasoru_getir()

        tarih = datetime.now().strftime("%Y%m%d_%H%M%S")
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        comparison_id = comparison_report_id_olustur(
            oyuncu_adi_1,
            oyuncu_adi_2,
            season,
            competition,
            tarih
        )

        txt_dosya_yolu = os.path.join(
            output_klasoru,
            comparison_id + ".txt"
        )

        json_dosya_yolu = os.path.join(
            output_klasoru,
            comparison_id + ".json"
        )

        txt_rapor_kaydet(
            rapor_metni,
            txt_dosya_yolu
        )

        oyuncu_1_score = rapordan_hucum_skoru_al(
            rapor_metni,
            oyuncu_adi_1
        )

        oyuncu_2_score = rapordan_hucum_skoru_al(
            rapor_metni,
            oyuncu_adi_2
        )

        decision_summary = rapordan_karar_ozeti_al(
            rapor_metni
        )

        metadata = {
            "created_at": created_at,
            "comparison_id": comparison_id,
            "player_1": oyuncu_adi_1,
            "player_2": oyuncu_adi_2,
            "data_season": season,
            "data_league": competition,
            "player_1_score": oyuncu_1_score,
            "player_2_score": oyuncu_2_score,
            "decision_summary": decision_summary,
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

        latest_yolu = latest_comparison_kopyala(
            txt_dosya_yolu
        )

        index_yolu = comparison_index_csv_guncelle(
            metadata
        )

        print("\nKarşılaştırma raporu dosyaya kaydedildi:")
        print(txt_dosya_yolu)

        print("\nKarşılaştırma metadata dosyası oluşturuldu:")
        print(json_dosya_yolu)

        print("\nSon karşılaştırma kopyası oluşturuldu:")
        print(latest_yolu)

        print("\nKarşılaştırma index dosyası güncellendi:")
        print(index_yolu)

        return txt_dosya_yolu

    except Exception as e:
        print("Karşılaştırma raporu kaydedilirken hata oluştu:")
        print(repr(e))
        return None


# ============================================================
# RAPOR LİSTELEME VE OKUMA
# ============================================================

def son_oyuncu_karsilastirma_raporlarini_listele(limit=10):
    output_klasoru = comparison_output_klasoru_getir()

    index_yolu = os.path.join(
        output_klasoru,
        "player_comparison_index.csv"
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
        print("Oyuncu karşılaştırma raporları listelenirken hata oluştu:")
        print(repr(e))
        return []


def oyuncu_karsilastirma_raporu_oku(dosya_yolu):
    try:
        with open(dosya_yolu, "r", encoding="utf-8") as dosya:
            return dosya.read()

    except Exception as e:
        print("Oyuncu karşılaştırma raporu okunurken hata oluştu:")
        print(repr(e))
        return None


def son_oyuncu_karsilastirma_raporunu_oku():
    output_klasoru = comparison_output_klasoru_getir()

    latest_yolu = os.path.join(
        output_klasoru,
        "latest_player_comparison.txt"
    )

    if not os.path.exists(latest_yolu):
        return None

    return oyuncu_karsilastirma_raporu_oku(latest_yolu)