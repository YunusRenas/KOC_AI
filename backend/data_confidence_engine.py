from db import get_connection


def veri_guvenilirligi_hesapla(player_id):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM player_attributes
            WHERE player_id = %s;
        """, (player_id,))
        attribute_sayisi = cursor.fetchone()[0]

        cursor.execute("""
            SELECT minutes_played
            FROM player_stats
            WHERE player_id = %s
            LIMIT 1;
        """, (player_id,))
        stats = cursor.fetchone()
        dakika = stats[0] if stats else 0

        cursor.execute("""
            SELECT COUNT(*)
            FROM player_videos
            WHERE player_id = %s;
        """, (player_id,))
        video_sayisi = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM player_injuries
            WHERE player_id = %s;
        """, (player_id,))
        sakatlik_kaydi = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM ai_reports
            WHERE player_id = %s;
        """, (player_id,))
        rapor_sayisi = cursor.fetchone()[0]

        cursor.close()

    finally:
        conn.close()

    puan = 0
    eksikler = []

    if attribute_sayisi >= 30:
        puan += 30
    elif attribute_sayisi >= 15:
        puan += 20
    else:
        puan += 10
        eksikler.append("Oyuncunun attribute verisi az.")

    if dakika >= 2000:
        puan += 25
    elif dakika >= 1000:
        puan += 18
    else:
        puan += 8
        eksikler.append("Oyuncunun dakika verisi düşük.")

    if video_sayisi >= 3:
        puan += 20
    elif video_sayisi >= 1:
        puan += 10
    else:
        eksikler.append("Video analizi bulunmuyor.")

    if sakatlik_kaydi > 0:
        puan += 10
    else:
        eksikler.append("Sakatlık geçmişi kaydı yok.")

    if rapor_sayisi >= 3:
        puan += 15
    elif rapor_sayisi >= 1:
        puan += 8
    else:
        eksikler.append("AI raporu bulunmuyor.")

    puan = min(100, puan)

    if puan >= 85:
        yorum = "Veri güvenilirliği yüksek."
    elif puan >= 70:
        yorum = "Veri güvenilirliği iyi fakat bazı eksikler var."
    elif puan >= 50:
        yorum = "Veri güvenilirliği orta seviyede."
    else:
        yorum = "Veri güvenilirliği düşük. Rapor kesin karar için yeterli değil."

    return {
        "confidence_score": puan,
        "comment": yorum,
        "missing_points": eksikler
    }