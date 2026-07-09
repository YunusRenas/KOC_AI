from scout_engine import scout_raporu_olustur
from player_profile_engine import oyuncu_rol_uyumunu_hesapla
from similar_player_engine import benzer_oyunculari_bul


def akilli_rapor_olustur(oyuncu):
    scout = scout_raporu_olustur(oyuncu)
    roller = oyuncu_rol_uyumunu_hesapla(oyuncu["id"])
    benzerler = benzer_oyunculari_bul(oyuncu["id"])

    rapor = f"""
========================================
        KOÇ AI AKILLI RAPOR
========================================

{scout["rapor_metni"]}

========================================
        OYUNCU ROL ANALİZİ
========================================
"""

    for sira, rol in enumerate(roller, start=1):
        rapor += f"\n{sira}. {rol['role_name']} (%{rol['fit_score']})\n"

        bilgi = rol.get("knowledge")

        if bilgi:
            rapor += f"Türkçe Rol: {bilgi['turkish_name']}\n"
            rapor += f"Açıklama: {bilgi['description']}\n"
            rapor += f"Neden Önemli: {bilgi['strength_explanation']}\n"
            rapor += f"Risk: {bilgi['risk_explanation']}\n"

    rapor += """
========================================
        BENZER OYUNCULAR
========================================
"""

    if len(benzerler) == 0:
        rapor += "\nKarşılaştırılacak oyuncu bulunamadı.\n"
    else:
        for sira, oyuncu_benzer in enumerate(benzerler, start=1):
            rapor += (
                f"\n{sira}. {oyuncu_benzer['full_name']} "
                f"(%{oyuncu_benzer['similarity_score']})\n"
            )

            if "comment" in oyuncu_benzer:
                rapor += f"Yorum: {oyuncu_benzer['comment']}\n"

    rapor += """
========================================
        KOÇ AI GENEL SONUÇ
========================================
"""

    if len(roller) > 0:
        en_iyi_rol = roller[0]
        rapor += (
            f"\nBu oyuncunun en güçlü rol profili "
            f"{en_iyi_rol['role_name']} olarak görünüyor. "
            f"Rol uyum skoru %{en_iyi_rol['fit_score']}.\n"
        )

    if len(benzerler) > 0:
        en_benzer = benzerler[0]
        rapor += (
            f"\nVeri tabanındaki en benzer oyuncu "
            f"{en_benzer['full_name']} (%{en_benzer['similarity_score']}).\n"
        )

    rapor += "\nBu rapor mevcut veriyle oluşturulmuştur. Eksik veri varsa canlı izleme ve video analizi önerilir.\n"

    return rapor