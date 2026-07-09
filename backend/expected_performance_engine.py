from db import get_connection


def oyuncu_expected_performance_analizi(player_name, season="2024/2025", competition="EPL"):
    conn = get_connection()

    try:
        cursor = conn.cursor()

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

        if not sonuc:
            print("Oyuncu verisi bulunamadı.")
            print("Kontrol etmen gerekenler:")
            print("- Oyuncu adı doğru mu?")
            print("- Season doğru mu?")
            print("- Competition doğru mu?")
            return None

        (
            full_name,
            team_name,
            season,
            competition,
            appearances,
            minutes_played,
            goals,
            assists,
            xg,
            xa
        ) = sonuc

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
        else:
            goals_90 = 0
            assists_90 = 0
            xg_90 = 0
            xa_90 = 0

        gol_xg_farki = goals - xg
        asist_xa_farki = assists - xa

        print("\n======================================")
        print("KOÇ AI - xG / xA Performans Analizi")
        print("======================================")

        print(f"Oyuncu: {full_name}")
        print(f"Takım: {team_name}")
        print(f"Sezon: {season}")
        print(f"Lig: {competition}")

        print("\n--- Temel Veriler ---")
        print(f"Maç: {appearances}")
        print(f"Dakika: {minutes_played}")
        print(f"Gol: {goals}")
        print(f"Asist: {assists}")
        print(f"xG: {round(xg, 2)}")
        print(f"xA: {round(xa, 2)}")

        print("\n--- 90 Dakika Başına ---")
        print(f"Gol / 90: {round(goals_90, 2)}")
        print(f"Asist / 90: {round(assists_90, 2)}")
        print(f"xG / 90: {round(xg_90, 2)}")
        print(f"xA / 90: {round(xa_90, 2)}")

        print("\n--- Gol - xG Yorumu ---")
        print(f"Gol - xG farkı: {round(gol_xg_farki, 2)}")

        if gol_xg_farki >= 5:
            print("Yorum: Oyuncu xG değerinin belirgin üstünde gol atmış.")
            print("Bu durum elit bitiricilik göstergesi olabilir; ancak sürdürülebilirlik ayrıca izlenmelidir.")
        elif gol_xg_farki >= 2:
            print("Yorum: Oyuncu xG değerinin üstünde gol atmış.")
            print("Bitiriciliği iyi görünüyor fakat örneklem büyüklüğü kontrol edilmelidir.")
        elif gol_xg_farki <= -5:
            print("Yorum: Oyuncu xG değerinin belirgin altında gol atmış.")
            print("Pozisyona giriyor ama bitiricilikte ciddi verimsizlik var.")
        elif gol_xg_farki <= -2:
            print("Yorum: Oyuncu xG değerinin altında gol atmış.")
            print("Bitiricilikte düşüş veya şanssızlık olabilir.")
        else:
            print("Yorum: Oyuncunun gol sayısı xG değerine yakın.")
            print("Bitiricilik performansı beklenen seviyeye yakın.")

        print("\n--- xG Hacmi Yorumu ---")
        if xg_90 >= 0.55:
            print("Yorum: Çok yüksek xG/90. Oyuncu sürekli net gol pozisyonlarına giriyor.")
        elif xg_90 >= 0.35:
            print("Yorum: Güçlü xG/90. Hücum tehdidi yüksek.")
        elif xg_90 >= 0.18:
            print("Yorum: Orta seviye xG/90. Düzenli tehdit var ama elit değil.")
        else:
            print("Yorum: Düşük xG/90. Oyuncu çok fazla gol pozisyonuna girmiyor.")

        print("\n--- Asist - xA Yorumu ---")
        print(f"Asist - xA farkı: {round(asist_xa_farki, 2)}")

        if asist_xa_farki >= 4:
            print("Yorum: Asist sayısı xA değerinin oldukça üstünde.")
            print("Takım arkadaşları fırsatları çok iyi bitirmiş olabilir.")
        elif asist_xa_farki >= 2:
            print("Yorum: Asist sayısı xA değerinin üstünde.")
            print("Üretim iyi, fakat asist sayısı biraz pozitif sapmış olabilir.")
        elif asist_xa_farki <= -4:
            print("Yorum: xA yüksek ama asist sayısı düşük.")
            print("Oyuncu pozisyon hazırlıyor fakat takım arkadaşları bitiremiyor olabilir.")
        elif asist_xa_farki <= -2:
            print("Yorum: Oyuncunun xA değeri asistinden yüksek.")
            print("Yaratıcılığı skor katkısına tam yansımamış.")
        else:
            print("Yorum: Asist sayısı xA değerine yakın.")
            print("Yaratıcılık ile skor katkısı dengeli.")

        print("\n--- xA Hacmi Yorumu ---")
        if xa_90 >= 0.30:
            print("Yorum: Çok yüksek xA/90. Oyuncu elit seviyede şans yaratıyor.")
        elif xa_90 >= 0.18:
            print("Yorum: Güçlü xA/90. Oyuncunun pas/yaratıcılık etkisi yüksek.")
        elif xa_90 >= 0.10:
            print("Yorum: Orta seviye xA/90. Belirli ölçüde üretken.")
        else:
            print("Yorum: Düşük xA/90. Yaratıcılık katkısı sınırlı.")

        print("\n--- Genel KOÇ AI Değerlendirmesi ---")

        if xg_90 >= 0.35 and xa_90 >= 0.18:
            print("Profil: Hem gol tehdidi hem yaratıcılık taşıyan üst seviye hücum oyuncusu.")
        elif xg_90 >= 0.35:
            print("Profil: Ana özelliği gol tehdidi olan bitirici/hücum oyuncusu.")
        elif xa_90 >= 0.18:
            print("Profil: Ana özelliği yaratıcılık ve servis kalitesi olan oyuncu.")
        else:
            print("Profil: Hücum üretimi sınırlı veya daha tamamlayıcı rolde kullanılan oyuncu.")

        cursor.close()

        return {
            "player": full_name,
            "team": team_name,
            "season": season,
            "competition": competition,
            "goals": goals,
            "assists": assists,
            "xg": xg,
            "xa": xa,
            "goals_90": goals_90,
            "assists_90": assists_90,
            "xg_90": xg_90,
            "xa_90": xa_90,
            "goal_minus_xg": gol_xg_farki,
            "assist_minus_xa": asist_xa_farki
        }

    except Exception as e:
        print("xG/xA analizi yapılırken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()


if __name__ == "__main__":
    oyuncu_expected_performance_analizi(
        "Mohamed Salah",
        "2024/2025",
        "EPL"
    )