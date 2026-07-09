from db import get_connection


def ai_raporu_kaydet(player_id, rapor_bilgisi):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        INSERT INTO ai_reports
        (
            player_id,
            report_type,
            strengths,
            weaknesses,
            tactical_fit,
            transfer_risk,
            development_plan,
            final_recommendation,
            scout_score,
            ai_confidence_score
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """

        cursor.execute(
            sorgu,
            (
                player_id,
                "Scout Raporu",
                rapor_bilgisi["guclu_yonler"],
                rapor_bilgisi["zayif_yonler"],
                rapor_bilgisi["taktik_uygunluk"],
                rapor_bilgisi["transfer_riski"],
                rapor_bilgisi["gelisim_plani"],
                rapor_bilgisi["son_oneri"],
                rapor_bilgisi["scout_puani"],
                rapor_bilgisi["ai_guven_puani"]
            )
        )

        conn.commit()
        cursor.close()

        print("Rapor veritabanına kaydedildi.")

    except Exception as e:
        conn.rollback()
        print("Rapor kaydedilirken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


def ai_raporlarini_listele():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        SELECT 
            r.id,
            p.full_name,
            r.report_type,
            r.scout_score,
            r.ai_confidence_score,
            r.created_at
        FROM ai_reports r
        JOIN players p ON r.player_id = p.id
        ORDER BY r.created_at DESC;
        """

        cursor.execute(sorgu)
        raporlar = cursor.fetchall()

        cursor.close()
        return raporlar

    finally:
        conn.close()


def ai_rapor_detay_getir(rapor_id):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        SELECT 
            r.id,
            p.full_name,
            r.report_type,
            r.strengths,
            r.weaknesses,
            r.tactical_fit,
            r.transfer_risk,
            r.development_plan,
            r.final_recommendation,
            r.scout_score,
            r.ai_confidence_score,
            r.created_at
        FROM ai_reports r
        JOIN players p ON r.player_id = p.id
        WHERE r.id = %s;
        """

        cursor.execute(sorgu, (rapor_id,))
        rapor = cursor.fetchone()

        cursor.close()
        return rapor

    finally:
        conn.close()

def akilli_raporu_kaydet(player_id, full_report, scout_score=0, ai_confidence_score=50):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        INSERT INTO ai_reports
        (
            player_id,
            report_type,
            full_report,
            scout_score,
            ai_confidence_score
        )
        VALUES (%s, %s, %s, %s, %s);
        """

        cursor.execute(
            sorgu,
            (
                player_id,
                "Akıllı KOÇ Raporu",
                full_report,
                scout_score,
                ai_confidence_score
            )
        )

        conn.commit()
        cursor.close()

        print("Akıllı KOÇ raporu veritabanına kaydedildi.")

    except Exception as e:
        conn.rollback()
        print("Akıllı rapor kaydedilirken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()