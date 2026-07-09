from db import get_connection
from potential_engine import potansiyel_hesapla
from data_confidence_engine import veri_guvenilirligi_hesapla


def transfer_riski_hesapla(player_id):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT age, market_value_eur
            FROM players
            WHERE id = %s;
        """, (player_id,))

        oyuncu = cursor.fetchone()

        cursor.execute("""
            SELECT COUNT(*)
            FROM player_injuries
            WHERE player_id = %s;
        """, (player_id,))

        sakatlik_sayisi = cursor.fetchone()[0]

        cursor.close()

    finally:
        conn.close()

    age = oyuncu[0] or 25
    market_value = oyuncu[1] or 0

    potansiyel = potansiyel_hesapla(player_id)
    guven = veri_guvenilirligi_hesapla(player_id)

    risk_puani = 0
    riskler = []
    olumlu_noktalar = []

    if age <= 23:
        risk_puani += 5
        olumlu_noktalar.append("Oyuncu genç ve gelişim potansiyeli taşıyor.")
    elif age <= 28:
        risk_puani += 12
    elif age <= 32:
        risk_puani += 22
        riskler.append("Oyuncu yaş olarak uzun vadeli yatırım için dikkatle değerlendirilmeli.")
    else:
        risk_puani += 35
        riskler.append("Yaş faktörü yüksek risk oluşturuyor.")

    if market_value <= 5_000_000:
        risk_puani += 5
        olumlu_noktalar.append("Piyasa değeri düşük/orta seviyede, mali risk sınırlı.")
    elif market_value <= 20_000_000:
        risk_puani += 12
    elif market_value <= 50_000_000:
        risk_puani += 22
        riskler.append("Piyasa değeri yüksek, maliyet dikkatle incelenmeli.")
    else:
        risk_puani += 32
        riskler.append("Çok yüksek piyasa değeri ciddi mali risk oluşturuyor.")

    if sakatlik_sayisi == 0:
        olumlu_noktalar.append("Kayıtlı sakatlık geçmişi bulunmuyor.")
    elif sakatlik_sayisi <= 2:
        risk_puani += 10
        riskler.append("Bazı sakatlık kayıtları var.")
    else:
        risk_puani += 25
        riskler.append("Sakatlık geçmişi önemli risk oluşturuyor.")

    if guven["confidence_score"] < 50:
        risk_puani += 20
        riskler.append("Veri güvenilirliği düşük.")
    elif guven["confidence_score"] < 70:
        risk_puani += 10
        riskler.append("Veri güvenilirliği orta seviyede.")
    else:
        olumlu_noktalar.append("Veri güvenilirliği yeterli seviyede.")

    if potansiyel["potential_score"] >= 85:
        risk_puani -= 10
        olumlu_noktalar.append("Yüksek potansiyel riski azaltıyor.")
    elif potansiyel["potential_score"] < 65:
        risk_puani += 10
        riskler.append("Potansiyel seviyesi sınırlı görünüyor.")

    risk_puani = max(0, min(100, round(risk_puani, 2)))

    if risk_puani <= 30:
        sonuc = "Düşük riskli transfer."
    elif risk_puani <= 55:
        sonuc = "Orta riskli transfer."
    elif risk_puani <= 75:
        sonuc = "Yüksek riskli transfer."
    else:
        sonuc = "Çok yüksek riskli transfer."

    if len(riskler) == 0:
        riskler.append("Belirgin büyük risk görünmüyor.")

    return {
        "risk_score": risk_puani,
        "result": sonuc,
        "risks": riskler,
        "positives": olumlu_noktalar
    }