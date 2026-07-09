def deger_al(oyuncu, alan, varsayilan=0):
    deger = oyuncu.get(alan)

    if deger is None:
        return varsayilan

    return float(deger)


def ortalama_hesapla(degerler):
    temiz_degerler = [d for d in degerler if d is not None]

    if len(temiz_degerler) == 0:
        return 50

    return sum(temiz_degerler) / len(temiz_degerler)


def scout_raporu_olustur(oyuncu):
    dakika = deger_al(oyuncu, "minutes_played")
    gol = deger_al(oyuncu, "goals")
    asist = deger_al(oyuncu, "assists")

    gol_katkisi = gol + asist

    if dakika > 0:
        doksan_dakika_katki = (gol_katkisi / dakika) * 90
    else:
        doksan_dakika_katki = 0

    teknik_ortalama = ortalama_hesapla([
        oyuncu.get("technique"),
        oyuncu.get("first_touch"),
        oyuncu.get("passing"),
        oyuncu.get("vision"),
        oyuncu.get("dribbling"),
        oyuncu.get("finishing")
    ])

    fizik_ortalama = ortalama_hesapla([
        oyuncu.get("pace"),
        oyuncu.get("acceleration"),
        oyuncu.get("stamina"),
        oyuncu.get("strength")
    ])

    mental_ortalama = ortalama_hesapla([
        oyuncu.get("decision_making"),
        oyuncu.get("consistency"),
        oyuncu.get("leadership"),
        oyuncu.get("mentality")
    ])

    potansiyel = deger_al(oyuncu, "potential", 50)
    sakatlik_riski = deger_al(oyuncu, "injury_risk", 50)

    performans_puani = min(
        100,
        (doksan_dakika_katki * 100) + min(dakika / 2500 * 20, 20)
    )

    scout_puani = (
        potansiyel * 0.25 +
        teknik_ortalama * 0.25 +
        performans_puani * 0.20 +
        mental_ortalama * 0.15 +
        fizik_ortalama * 0.10 +
        (100 - sakatlik_riski) * 0.05
    )

    scout_puani = round(scout_puani, 2)

    if scout_puani >= 80:
        son_oneri = "Çok yüksek potansiyelli oyuncu. Mutlaka detaylı izleme listesine alınmalı."
        transfer_riski = "Düşük-orta risk. Oyuncu profili güçlü fakat maliyet ve süreklilik kontrol edilmeli."
    elif scout_puani >= 70:
        son_oneri = "İyi seviyede oyuncu. Takım ihtiyacına göre transfer listesine alınabilir."
        transfer_riski = "Orta risk. Daha fazla maç ve video analizi önerilir."
    elif scout_puani >= 60:
        son_oneri = "Gelişim potansiyeli var fakat daha fazla veri ve video analizi gerekli."
        transfer_riski = "Orta-yüksek risk. Karar vermeden önce detaylı izleme yapılmalı."
    else:
        son_oneri = "Şu an için riskli profil. Daha fazla takip edilmeden transfer önerilmez."
        transfer_riski = "Yüksek risk. Mevcut veriler transfer için yeterli değil."

    guclu_yonler = []
    zayif_yonler = []

    if teknik_ortalama >= 80:
        guclu_yonler.append("Teknik kapasitesi yüksek.")
    else:
        zayif_yonler.append("Teknik istikrarı daha detaylı incelenmeli.")

    if fizik_ortalama >= 80:
        guclu_yonler.append("Fiziksel seviyesi güçlü.")
    else:
        zayif_yonler.append("Fiziksel kapasitesi üst seviye için kontrol edilmeli.")

    if mental_ortalama >= 80:
        guclu_yonler.append("Mental özellikleri güçlü.")
    else:
        zayif_yonler.append("Karar verme ve süreklilik gelişime açık olabilir.")

    if doksan_dakika_katki >= 0.50:
        guclu_yonler.append("90 dakika başına gol katkısı olumlu.")
    else:
        zayif_yonler.append("Hücum üretkenliği daha yüksek olmalı.")

    if sakatlik_riski >= 50:
        zayif_yonler.append("Sakatlık riski dikkatle incelenmeli.")

    if len(guclu_yonler) == 0:
        guclu_yonler.append("Belirgin güçlü yön için daha fazla veri gerekli.")

    if len(zayif_yonler) == 0:
        zayif_yonler.append("Belirgin zayıf yön tespit edilmedi.")

    taktik_uygunluk = (
        f"{oyuncu.get('primary_position')} mevkisinde değerlendirilebilir. "
        f"Teknik ortalaması {round(teknik_ortalama, 2)}, "
        f"fizik ortalaması {round(fizik_ortalama, 2)}, "
        f"mental ortalaması {round(mental_ortalama, 2)}."
    )

    gelisim_plani = (
        "Oyuncu için en az 3 maç video analizi yapılmalı. "
        "Topla aksiyonlar, topsuz koşular, pres davranışı, karar verme kalitesi "
        "ve savunma katkısı detaylı incelenmeli."
    )

    ai_guven_puani = oyuncu.get("data_reliability_score") or 50

    rapor_metni = f"""
==============================
        KOÇ AI SCOUT RAPORU
==============================

Oyuncu: {oyuncu.get("full_name")}
Yaş: {oyuncu.get("age")}
Takım: {oyuncu.get("team_name")}
Lig: {oyuncu.get("league_name")}
Mevki: {oyuncu.get("primary_position")}
İkinci Mevki: {oyuncu.get("secondary_position")}
Ayak: {oyuncu.get("preferred_foot")}
Piyasa Değeri: {oyuncu.get("market_value_eur")} EUR

--- Temel İstatistikler ---
Sezon: {oyuncu.get("season")}
Turnuva/Lig: {oyuncu.get("competition")}
Maç: {oyuncu.get("appearances")}
İlk 11: {oyuncu.get("starts")}
Dakika: {oyuncu.get("minutes_played")}
Gol: {oyuncu.get("goals")}
Asist: {oyuncu.get("assists")}
Gol + Asist: {gol_katkisi}
90 Dakika Başına Gol Katkısı: {round(doksan_dakika_katki, 2)}

--- Hücum Verileri ---
Şut: {oyuncu.get("shots")}
İsabetli Şut: {oyuncu.get("shots_on_target")}
Kilit Pas: {oyuncu.get("key_passes")}
Başarılı Dripling: {oyuncu.get("successful_dribbles")}
xG: {oyuncu.get("xg")}
xA: {oyuncu.get("xa")}

--- Pas ve Savunma Verileri ---
Pas Başarısı: %{oyuncu.get("pass_accuracy")}
Top Kapma: {oyuncu.get("tackles")}
Araya Girme: {oyuncu.get("interceptions")}
Uzaklaştırma: {oyuncu.get("clearances")}
Kazanılan Hava Topu: {oyuncu.get("aerial_duels_won")}

--- Scout Değerlendirmesi ---
Teknik Ortalama: {round(teknik_ortalama, 2)}
Fizik Ortalama: {round(fizik_ortalama, 2)}
Mental Ortalama: {round(mental_ortalama, 2)}
Potansiyel: {potansiyel}
Sakatlık Riski: {sakatlik_riski}

--- Güçlü Yönler ---
{chr(10).join("- " + madde for madde in guclu_yonler)}

--- Zayıf Yönler ---
{chr(10).join("- " + madde for madde in zayif_yonler)}

--- Taktik Uygunluk ---
{taktik_uygunluk}

--- Transfer Riski ---
{transfer_riski}

--- Gelişim Planı ---
{gelisim_plani}

--- Sonuç ---
Scout Puanı: {scout_puani}/100
KOÇ Yorumu: {son_oneri}

Veri Güvenilirliği: {ai_guven_puani}/100
==============================
"""

    return {
        "rapor_metni": rapor_metni,
        "guclu_yonler": "\n".join(guclu_yonler),
        "zayif_yonler": "\n".join(zayif_yonler),
        "taktik_uygunluk": taktik_uygunluk,
        "transfer_riski": transfer_riski,
        "gelisim_plani": gelisim_plani,
        "son_oneri": son_oneri,
        "scout_puani": scout_puani,
        "ai_guven_puani": ai_guven_puani
    }