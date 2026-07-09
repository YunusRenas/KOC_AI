from db import get_connection


def yeni_oyuncu_ekle(
    full_name,
    age,
    nationality_id,
    height_cm,
    weight_kg,
    preferred_foot,
    primary_position,
    secondary_position,
    current_team_id,
    shirt_number,
    market_value_eur
):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        INSERT INTO players
        (
            full_name,
            age,
            nationality_id,
            height_cm,
            weight_kg,
            preferred_foot,
            primary_position,
            secondary_position,
            current_team_id,
            shirt_number,
            market_value_eur,
            data_reliability_score
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
        """

        cursor.execute(
            sorgu,
            (
                full_name,
                age,
                nationality_id,
                height_cm,
                weight_kg,
                preferred_foot,
                primary_position,
                secondary_position,
                current_team_id,
                shirt_number,
                market_value_eur,
                50
            )
        )

        yeni_id = cursor.fetchone()[0]

        conn.commit()
        cursor.close()

        return yeni_id

    except Exception as e:
        conn.rollback()
        print("Oyuncu eklenirken hata oluştu:")
        print(repr(e))
        return None

    finally:
        conn.close()