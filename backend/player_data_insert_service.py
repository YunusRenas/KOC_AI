from db import get_connection


def oyuncu_istatistik_ekle(player_id, season, competition, appearances, starts,
                           minutes_played, goals, assists, shots, shots_on_target,
                           key_passes, successful_dribbles, pass_accuracy,
                           tackles, interceptions, clearances, aerial_duels_won, xg, xa):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        INSERT INTO player_stats
        (
            player_id, season, competition, appearances, starts,
            minutes_played, goals, assists, shots, shots_on_target,
            key_passes, successful_dribbles, pass_accuracy,
            tackles, interceptions, clearances, aerial_duels_won, xg, xa
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """

        cursor.execute(sorgu, (
            player_id, season, competition, appearances, starts,
            minutes_played, goals, assists, shots, shots_on_target,
            key_passes, successful_dribbles, pass_accuracy,
            tackles, interceptions, clearances, aerial_duels_won, xg, xa
        ))

        conn.commit()
        cursor.close()
        print("Oyuncu istatistikleri eklendi.")

    except Exception as e:
        conn.rollback()
        print("İstatistik eklenirken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()


def oyuncu_attribute_ekle(player_id, attribute_code, attribute_value):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        INSERT INTO player_attributes (player_id, attribute_id, attribute_value)
        SELECT %s, id, %s
        FROM attributes
        WHERE attribute_code = %s
        ON CONFLICT (player_id, attribute_id)
        DO UPDATE SET 
            attribute_value = EXCLUDED.attribute_value,
            updated_at = CURRENT_TIMESTAMP;
        """

        cursor.execute(sorgu, (player_id, attribute_value, attribute_code))

        conn.commit()
        cursor.close()

    except Exception as e:
        conn.rollback()
        print(f"{attribute_code} eklenirken hata oluştu:")
        print(repr(e))

    finally:
        conn.close()