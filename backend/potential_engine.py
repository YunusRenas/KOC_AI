from player_profile_engine import oyuncu_degerlerini_getir
from db import get_connection


def potansiyel_hesapla(player_id):
    oyuncu = oyuncu_degerlerini_getir(player_id)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT age
            FROM players
            WHERE id = %s
        """, (player_id,))

        yas = cursor.fetchone()[0]
        cursor.close()

    finally:
        conn.close()

    teknik = oyuncu.get("technique", 50)
    vizyon = oyuncu.get("vision", 50)
    karar = oyuncu.get("decision_making", 50)
    liderlik = oyuncu.get("leadership", 50)
    dayaniklilik = oyuncu.get("stamina", 50)

    potansiyel = (
        teknik * 0.30 +
        vizyon * 0.20 +
        karar * 0.20 +
        liderlik * 0.10 +
        dayaniklilik * 0.20
    )

    if yas <= 18:
        potansiyel += 15
    elif yas <= 21:
        potansiyel += 10
    elif yas <= 24:
        potansiyel += 5
    elif yas >= 30:
        potansiyel -= 10

    potansiyel = max(0, min(100, round(potansiyel, 2)))

    if potansiyel >= 90:
        yorum = "Dünya yıldızı potansiyeli."
    elif potansiyel >= 80:
        yorum = "Üst düzey Avrupa oyuncusu potansiyeli."
    elif potansiyel >= 70:
        yorum = "Kaliteli bir profesyonel oyuncu olabilir."
    elif potansiyel >= 60:
        yorum = "Gelişimi takip edilmeli."
    else:
        yorum = "Potansiyel sınırlı görünüyor."

    return {
        "potential_score": potansiyel,
        "comment": yorum
    }