from potential_engine import potansiyel_hesapla
from player_profile_engine import oyuncu_degerlerini_getir
from db import get_connection


def oyuncu_yasini_getir(player_id):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT age
            FROM players
            WHERE id = %s;
        """, (player_id,))

        sonuc = cursor.fetchone()
        cursor.close()

        if sonuc is None:
            return 25

        return sonuc[0] or 25

    finally:
        conn.close()


def gelisim_simulasyonu_yap(player_id):
    oyuncu = oyuncu_degerlerini_getir(player_id)
    yas = oyuncu_yasini_getir(player_id)
    potansiyel = potansiyel_hesapla(player_id)["potential_score"]

    teknik = oyuncu.get("technique", 50)
    karar = oyuncu.get("decision_making", 50)
    dayaniklilik = oyuncu.get("stamina", 50)
    liderlik = oyuncu.get("leadership", 50)

    mevcut_seviye = round(
        teknik * 0.35 +
        karar * 0.25 +
        dayaniklilik * 0.20 +
        liderlik * 0.20,
        2
    )

    if yas <= 18:
        yillik_artis = 4
    elif yas <= 21:
        yillik_artis = 3
    elif yas <= 24:
        yillik_artis = 2
    elif yas <= 28:
        yillik_artis = 1
    else:
        yillik_artis = -1

    yillar = []
    seviye = mevcut_seviye

    for i in range(4):
        yil = 2026 + i

        if i > 0:
            seviye += yillik_artis

        if seviye > potansiyel:
            seviye = potansiyel

        yillar.append({
            "year": yil,
            "level": round(seviye, 2)
        })

    if potansiyel >= 88:
        yorum = "Oyuncunun üst düzey seviyeye ulaşma ihtimali yüksek."
    elif potansiyel >= 78:
        yorum = "Oyuncu düzenli gelişimle önemli seviyeye çıkabilir."
    elif potansiyel >= 68:
        yorum = "Oyuncunun gelişimi takip edilmeli."
    else:
        yorum = "Gelişim tavanı sınırlı görünüyor."

    return {
        "current_level": mevcut_seviye,
        "potential_score": potansiyel,
        "projection": yillar,
        "comment": yorum
    }
