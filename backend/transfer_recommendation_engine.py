from db import get_connection
from player_profile_engine import oyuncu_rol_uyumunu_hesapla


def aday_oyunculari_getir(max_yas, max_piyasa_degeri):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        sorgu = """
        SELECT 
            id,
            full_name,
            age,
            primary_position,
            market_value_eur
        FROM players
        WHERE age <= %s
        AND market_value_eur <= %s
        ORDER BY age ASC;
        """

        cursor.execute(sorgu, (max_yas, max_piyasa_degeri))
        oyuncular = cursor.fetchall()

        cursor.close()
        return oyuncular

    finally:
        conn.close()


def transfer_onerisi_getir(istenen_rol, max_yas, max_piyasa_degeri):
    adaylar = aday_oyunculari_getir(max_yas, max_piyasa_degeri)

    sonuclar = []

    for oyuncu in adaylar:
        player_id = oyuncu[0]
        full_name = oyuncu[1]
        age = oyuncu[2]
        position = oyuncu[3]
        market_value = oyuncu[4]

        roller = oyuncu_rol_uyumunu_hesapla(player_id)

        rol_uyum_puani = 0

        for rol in roller:
            if rol["role_name"].lower() == istenen_rol.lower():
                rol_uyum_puani = rol["fit_score"]

        if rol_uyum_puani > 0:
            sonuclar.append({
                "player_id": player_id,
                "full_name": full_name,
                "age": age,
                "position": position,
                "market_value": market_value,
                "role_fit_score": rol_uyum_puani
            })

    sonuclar.sort(key=lambda x: x["role_fit_score"], reverse=True)

    return sonuclar[:5]