from db import get_connection


def seviye_yorumu(deger, esik_dusuk, esik_orta, esik_yuksek):
    if deger >= esik_yuksek:
        return "çok yüksek"
    elif deger >= esik_orta:
        return "yüksek"
    elif deger >= esik_dusuk:
        return "orta"
    else:
        return "düşük"


def profesyonel_oyuncu_raporu_verisi_getir(player_name, season="2024/2025", competition="EPL"):
    """
    Bu fonksiyon ekrana uzun rapor basmaz.
    Transfer fit report gibi başka motorların kullanması için oyuncunun xG/xA verisini döndürür.

    Akıllı çalışma mantığı:
    1. Önce istenen sezon ve ligde oyuncuyu arar.
    2. Eğer o kayıtta anlamlı xG/xA yoksa, oyuncunun başka sezon/lig xG/xA verisini arar.
    3. Hiç xG/xA verisi yoksa None döndürür.
    """

    conn = get_connection()

    try:
        cursor = conn.cursor()

        def satiri_sozluge_cevir(sonuc):
            (
                full_name,
                team_name,
                bulunan_season,
                bulunan_competition,
                appearances,
                minutes_played,
                goals,
                assists,
                xg,
                xa
            ) = sonuc

            appearances = appearances or 0
            minutes_played = minutes_played or 0
            goals = goals or 0
            assists = assists or 0
            xg = float(xg or 0)
            xa = float(xa or 0)

            if minutes_played > 0:
                goals_90 = goals / minutes_played * 90
                assists_90 = assists / minutes_played * 90
                xg_90 = xg / minutes_played * 90
                xa_90 = xa / minutes_played * 90
                goal_contribution_90 = (goals + assists) / minutes_played * 90
            else:
                goals_90 = 0
                assists_90 = 0
                xg_90 = 0
                xa_90 = 0
                goal_contribution_90 = 0

            goal_minus_xg = goals - xg
            assist_minus_xa = assists - xa

            if xg_90 >= 0.35 and xa_90 >= 0.18:
                profile = "Hem gol tehdidi hem yaratıcılık taşıyan üst seviye hücum profili."
            elif xg_90 >= 0.35:
                profile = "Ana gücü gol tehdidi olan bitirici hücum profili."
            elif xa_90 >= 0.18:
                profile = "Ana gücü yaratıcılık ve servis kalitesi olan oyuncu profili."
            elif goal_contribution_90 >= 0.45:
                profile = "Skor katkısı iyi fakat xG/xA üretimi dikkatli incelenmeli."
            else:
                profile = "Hücum üretimi sınırlı veya tamamlayıcı rolde kullanılan oyuncu profili."

            return {
                "player": full_name,
                "team": team_name,
                "season": bulunan_season,
                "competition": bulunan_competition,
                "appearances": appearances,
                "minutes": minutes_played,
                "goals": goals,
                "assists": assists,
                "xg": xg,
                "xa": xa,
                "goals_90": goals_90,
                "assists_90": assists_90,
                "xg_90": xg_90,
                "xa_90": xa_90,
                "goal_contribution_90": goal_contribution_90,
                "goal_minus_xg": goal_minus_xg,
                "assist_minus_xa": assist_minus_xa,
                "profile": profile
            }

        # 1. Önce istenen sezon ve ligde ara
        cursor.execute(
            """
            SELECT
                p.full_name,
                t.name AS team_name,
                ps.season,
                ps.competition,
                ps.appearances,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.xg,
                ps.xa
            FROM player_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON p.current_team_id = t.id
            WHERE LOWER(TRIM(p.full_name)) = LOWER(TRIM(%s))
            AND ps.season = %s
            AND ps.competition = %s
            LIMIT 1;
            """,
            (player_name, season, competition)
        )

        sonuc = cursor.fetchone()

        if sonuc:
            veri = satiri_sozluge_cevir(sonuc)

            if veri["xg"] > 0 or veri["xa"] > 0:
                veri["data_note"] = "İstenen sezon ve lig verisi kullanıldı."
                cursor.close()
                return veri

        # 2. İstenen ligde anlamlı xG/xA yoksa, oyuncunun başka xG/xA kaydını ara
        cursor.execute(
            """
            SELECT
                p.full_name,
                t.name AS team_name,
                ps.season,
                ps.competition,
                ps.appearances,
                ps.minutes_played,
                ps.goals,
                ps.assists,
                ps.xg,
                ps.xa
            FROM player_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON p.current_team_id = t.id
            WHERE LOWER(TRIM(p.full_name)) = LOWER(TRIM(%s))
            AND (
                COALESCE(ps.xg, 0) > 0
                OR COALESCE(ps.xa, 0) > 0
            )
            ORDER BY
                CASE
                    WHEN ps.season = %s AND ps.competition = %s THEN 0
                    ELSE 1
                END,
                ps.minutes_played DESC
            LIMIT 1;
            """,
            (player_name, season, competition)
        )

        sonuc = cursor.fetchone()

        if not sonuc:
            cursor.close()
            return None

        veri = satiri_sozluge_cevir(sonuc)
        veri["data_note"] = "İstenen sezon/ligde veri bulunamadı; oyuncunun mevcut en uygun xG/xA kaydı kullanıldı."

        cursor.close()
        return veri

    except Exception as e:
        print("Profesyonel oyuncu rapor verisi alınırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


def profesyonel_oyuncu_raporu(player_name, season="2024/2025", competition="EPL"):
    """
    Bu fonksiyon ekrana uzun profesyonel oyuncu raporu basar.
    main.py menüsünden çağırdığımız rapor fonksiyonu budur.
    """

    veri = profesyonel_oyuncu_raporu_verisi_getir(
        player_name,
        season,
        competition
    )

    if veri is None:
        print("Oyuncu verisi bulunamadı.")
        print("Oyuncu adı, sezon veya lig bilgisini kontrol et.")
        return None

    full_name = veri["player"]
    team_name = veri["team"]
    season = veri["season"]
    competition = veri["competition"]
    appearances = veri["appearances"]
    minutes_played = veri["minutes"]
    goals = veri["goals"]
    assists = veri["assists"]
    xg = veri["xg"]
    xa = veri["xa"]
    goals_90 = veri["goals_90"]
    assists_90 = veri["assists_90"]
    xg_90 = veri["xg_90"]
    xa_90 = veri["xa_90"]
    goal_contribution_90 = veri["goal_contribution_90"]
    goal_minus_xg = veri["goal_minus_xg"]
    assist_minus_xa = veri["assist_minus_xa"]
    profile = veri["profile"]

    xg_seviyesi = seviye_yorumu(
        xg_90,
        esik_dusuk=0.15,
        esik_orta=0.35,
        esik_yuksek=0.55
    )

    xa_seviyesi = seviye_yorumu(
        xa_90,
        esik_dusuk=0.08,
        esik_orta=0.18,
        esik_yuksek=0.30
    )

    katki_seviyesi = seviye_yorumu(
        goal_contribution_90,
        esik_dusuk=0.20,
        esik_orta=0.45,
        esik_yuksek=0.75
    )

    print("\n=================================================")
    print("KOÇ AI - Profesyonel Oyuncu Performans Raporu")
    print("=================================================")

    print(f"\nOyuncu: {full_name}")
    print(f"Takım: {team_name}")
    print(f"Sezon: {season}")
    print(f"Lig: {competition}")

    print("\n1) Genel Kullanım Verisi")
    print("--------------------------------")
    print(f"Maç sayısı: {appearances}")
    print(f"Dakika: {minutes_played}")

    if minutes_played >= 2500:
        print("Kullanım yorumu: Oyuncu takımında ana oyuncu seviyesinde süre almış.")
    elif minutes_played >= 1500:
        print("Kullanım yorumu: Oyuncu düzenli rotasyon / ilk 11 adayı seviyesinde kullanılmış.")
    elif minutes_played >= 700:
        print("Kullanım yorumu: Oyuncu sınırlı ama anlamlı süre almış.")
    else:
        print("Kullanım yorumu: Oyuncunun örneklem süresi düşük. Analiz dikkatli yorumlanmalı.")

    print("\n2) Skor Katkısı")
    print("--------------------------------")
    print(f"Gol: {goals}")
    print(f"Asist: {assists}")
    print(f"Gol + Asist: {goals + assists}")
    print(f"Gol / 90: {round(goals_90, 2)}")
    print(f"Asist / 90: {round(assists_90, 2)}")
    print(f"Gol katkısı / 90: {round(goal_contribution_90, 2)}")
    print(f"Skor katkısı seviyesi: {katki_seviyesi}")

    print("\n3) Beklenen Performans")
    print("--------------------------------")
    print(f"xG: {round(xg, 2)}")
    print(f"xA: {round(xa, 2)}")
    print(f"xG / 90: {round(xg_90, 2)}")
    print(f"xA / 90: {round(xa_90, 2)}")
    print(f"xG seviyesi: {xg_seviyesi}")
    print(f"xA seviyesi: {xa_seviyesi}")

    print("\n4) Bitiricilik Analizi")
    print("--------------------------------")
    print(f"Gol - xG farkı: {round(goal_minus_xg, 2)}")

    if goal_minus_xg >= 5:
        print("Yorum: Oyuncu xG değerinin çok üstünde gol atmış.")
        print("Bu durum güçlü bitiricilik göstergesi olabilir; sürdürülebilirlik ayrıca izlenmelidir.")
    elif goal_minus_xg >= 2:
        print("Yorum: Oyuncu xG değerinin üstünde gol atmış. Bitiricilik pozitif görünüyor.")
    elif goal_minus_xg <= -5:
        print("Yorum: Oyuncu ciddi şekilde xG altında kalmış. Pozisyona giriyor ama bitiremiyor.")
    elif goal_minus_xg <= -2:
        print("Yorum: Oyuncu xG altında kalmış. Bitiricilik, form veya şans faktörü incelenmeli.")
    else:
        print("Yorum: Oyuncunun gol sayısı xG değerine yakın. Bitiricilik beklenen seviyede.")

    print("\n5) Yaratıcılık Analizi")
    print("--------------------------------")
    print(f"Asist - xA farkı: {round(assist_minus_xa, 2)}")

    if assist_minus_xa >= 4:
        print("Yorum: Asist sayısı xA değerinin çok üstünde.")
        print("Takım arkadaşları fırsatları çok iyi bitirmiş olabilir.")
    elif assist_minus_xa >= 2:
        print("Yorum: Asist sayısı xA değerinin üstünde. Skor katkısı pozitif sapmış olabilir.")
    elif assist_minus_xa <= -4:
        print("Yorum: xA yüksek ama asist düşük.")
        print("Oyuncu pozisyon hazırlıyor fakat takım arkadaşları bitiremiyor olabilir.")
    elif assist_minus_xa <= -2:
        print("Yorum: Oyuncunun yaratıcılığı asist sayısına tam yansımamış.")
    else:
        print("Yorum: Asist sayısı xA değerine yakın. Yaratıcılık ve skor katkısı dengeli.")

    print("\n6) Oyuncu Profil Yorumu")
    print("--------------------------------")
    print(profile)

    print("\n7) Transfer / Sistem Açısından Ön Değerlendirme")
    print("--------------------------------")

    risk_puani = 0

    if minutes_played < 1000:
        risk_puani += 2

    if goal_minus_xg >= 5:
        risk_puani += 1

    if xg_90 < 0.15 and xa_90 < 0.08:
        risk_puani += 2

    if risk_puani >= 4:
        print("Ön risk seviyesi: Yüksek")
        print("Açıklama: Oyuncu transfer edilmeden önce daha fazla maç, rol ve sistem analizi yapılmalı.")
    elif risk_puani >= 2:
        print("Ön risk seviyesi: Orta")
        print("Açıklama: Oyuncuda olumlu göstergeler var fakat bazı veriler dikkatli incelenmeli.")
    else:
        print("Ön risk seviyesi: Düşük")
        print("Açıklama: Oyuncunun veri profili daha güvenli görünüyor.")

    print("\n8) KOÇ AI Kısa Sonuç")
    print("--------------------------------")

    if xg_90 >= 0.35 and goal_contribution_90 >= 0.45:
        print("Sonuç: Oyuncu hücum katkısı açısından güçlü bir aday.")
    elif xa_90 >= 0.18:
        print("Sonuç: Oyuncu yaratıcılık ve oyun kurulum katkısı açısından dikkat çekiyor.")
    elif minutes_played < 1000:
        print("Sonuç: Oyuncu için veri örneklemi düşük. Kesin karar için daha fazla veri gerekli.")
    else:
        print("Sonuç: Oyuncu izlenebilir fakat sistem uyumu ve rol analiziyle birlikte değerlendirilmelidir.")

    return veri


if __name__ == "__main__":
    profesyonel_oyuncu_raporu(
        "Mohamed Salah",
        "2024/2025",
        "EPL"
    )