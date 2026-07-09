import os
print(os.getcwd())
print(os.listdir())
import sys
import os

sys.path.append(os.path.dirname(__file__))

from player_service import oyuncu_ara
from scout_engine import scout_raporu_olustur
from ai_report_service import (
    ai_raporu_kaydet,
    ai_raporlarini_listele,
    ai_rapor_detay_getir,
    akilli_raporu_kaydet
)
from player_profile_engine import oyuncu_rol_uyumunu_hesapla
from similar_player_engine import benzer_oyunculari_bul
from team_fit_engine import takim_uyumunu_hesapla
from player_insert_service import yeni_oyuncu_ekle
from player_data_insert_service import oyuncu_istatistik_ekle, oyuncu_attribute_ekle
from smart_report_engine import akilli_rapor_olustur
from potential_engine import potansiyel_hesapla
from data_confidence_engine import veri_guvenilirligi_hesapla
from transfer_recommendation_engine import transfer_onerisi_getir
from tactical_fit_engine import taktik_uyum_hesapla
from transfer_risk_engine import transfer_riski_hesapla
from development_simulation_engine import gelisim_simulasyonu_yap
from csv_import_engine import csv_oyunculari_ice_aktar
from transfer_fit_report_engine import transfer_uygunluk_raporu_olustur
from league_fit_engine import lig_uyumu_hesapla
from country_adaptation_engine import ulke_adaptasyon_riski_hesapla
from expected_performance_engine import oyuncu_expected_performance_analizi
from professional_player_report_engine import profesyonel_oyuncu_raporu
from report_export_service import (
    transfer_raporunu_dosyaya_kaydet,
    son_transfer_raporlarini_listele,
    son_transfer_raporunu_oku,
    transfer_raporu_oku
)
from player_comparison_engine import (
    oyuncu_karsilastirma_raporu_olustur,
    oyuncu_karsilastirma_raporunu_kaydet,
    son_oyuncu_karsilastirma_raporlarini_listele,
    son_oyuncu_karsilastirma_raporunu_oku,
    oyuncu_karsilastirma_raporu_oku
)
from shortlist_engine import (
    transfer_kisa_liste_raporu_olustur,
    transfer_kisa_liste_raporunu_kaydet,
    son_kisa_liste_raporlarini_listele,
    son_kisa_liste_raporunu_oku,
    kisa_liste_raporu_oku,
    kisa_liste_olustur
)
from system_health_service import sistem_saglik_raporu_olustur
from archive_maintenance_service import arsiv_bakim_ve_onarim_yap
from player_search_service import oyuncu_arama_raporu_olustur
from shortlist_candidate_service import (
    son_kisa_liste_bilgisi_getir,
    son_kisa_liste_aday_ozeti_olustur
)
from team_analysis_service import takim_kadro_raporu_olustur
from team_need_service import takim_ihtiyac_analizi_raporu_olustur
from auto_shortlist_service import (
    takim_ihtiyacina_gore_kisa_liste_raporu_olustur,
    otomatik_rol_belirle
)
from auto_candidate_review_service import (
    otomatik_aday_inceleme_raporu_olustur,
    otomatik_aday_inceleme_raporunu_kaydet
)
from auto_review_archive_service import (
    auto_review_raporlarini_listele,
    auto_review_raporu_oku,
    son_auto_review_raporunu_oku
)
from global_archive_search_service import arsiv_arama_raporu_olustur
from archive_search_open_service import (
    arsivde_ara_ve_sonuclari_getir,
    arama_sonuc_listesi_olustur,
    secilen_arsiv_raporunu_ac
)
from player_decision_center_service import oyuncu_karar_merkezi_raporu_olustur
from player_decision_archive_service import (
    oyuncu_karar_merkezi_raporu_olustur_ve_kaydet,
    oyuncu_karar_merkezi_raporlarini_listele,
    oyuncu_karar_merkezi_raporu_oku,
    son_oyuncu_karar_merkezi_raporunu_oku
)
from player_decision_archive_service import (
    oyuncu_karar_merkezi_raporu_olustur_ve_kaydet,
    oyuncu_karar_merkezi_raporlarini_listele,
    oyuncu_karar_merkezi_raporu_oku,
    son_oyuncu_karar_merkezi_raporunu_oku
)
from archive_dashboard_service import arsiv_dashboard_raporu_olustur
from advanced_archive_maintenance_service import gelismis_arsiv_bakim_ve_onarim_yap
from system_test_service import sistem_genel_test_raporu_olustur
from workflow_guide_service import menu_rehberi_raporu_olustur
from football_data_model_v2_service import futbolcu_veri_modeli_v2_kur_ve_kontrol_et
from football_data_import_v2_service import futbolcu_v2_import_sistemi_calistir
from position_classification_service import pozisyon_siniflandirma_sistemi_calistir
from position_weight_analysis_service import pozisyon_agirlik_analiz_sistemi_calistir
from data_quality_v2_service import veri_guven_sistemi_v2_calistir
from injury_risk_engine import sakatlik_risk_sistemi_calistir
from financial_value_engine import maliyet_deger_sistemi_calistir
from goalkeeper_analysis_engine import kaleci_analiz_sistemi_calistir
from defender_analysis_engine import defans_analiz_sistemi_calistir
from midfielder_analysis_engine import orta_saha_analiz_sistemi_calistir
from attacker_analysis_engine import hucum_analiz_sistemi_calistir
from scout_decision_engine import scout_karar_sistemi_calistir
from final_player_report_engine import final_futbolcu_rapor_sistemi_calistir
from football_intelligence_test_service import futbol_zeka_test_sistemi_calistir
from dashboard_data_service import (
    dashboard_tam_veri_getir,
    en_iyi_transfer_adaylari_getir,
    riskli_adaylar_getir,
    veri_eksigi_olan_oyuncular_getir,
    pozisyon_dagilimi_getir,
    karar_dagilimi_getir,
    son_final_raporlari_getir
)
from ai_coach_chat_service import (
    ai_koc_sohbet_et,
    ai_koc_ornek_sorular_getir
)
from ai_coach_chat_service import ai_koc_sohbet_sistemi_calistir
def yeni_scout_raporu_olustur():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    rapor_bilgisi = scout_raporu_olustur(oyuncu)
    print("\n")
    print(rapor_bilgisi["rapor_metni"])

    ai_raporu_kaydet(
        player_id=oyuncu["id"],
        rapor_bilgisi=rapor_bilgisi
    )


def raporlari_listele():
    raporlar = ai_raporlarini_listele()

    if len(raporlar) == 0:
        print("Henüz kayıtlı rapor yok.")
        return

    print("\n--- KAYITLI RAPORLAR ---\n")

    for rapor in raporlar:
        print(
            f"ID: {rapor[0]} | "
            f"Oyuncu: {rapor[1]} | "
            f"Tür: {rapor[2]} | "
            f"Scout Puanı: {rapor[3]} | "
            f"Güven: {rapor[4]} | "
            f"Tarih: {rapor[5]}"
        )


def rapor_detayi_goster():
    rapor_id = input("Rapor ID giriniz: ")
    rapor = ai_rapor_detay_getir(rapor_id)

    if rapor is None:
        print("Rapor bulunamadı.")
        return

    print("\n--- RAPOR DETAYI ---\n")
    print("Rapor ID:", rapor[0])
    print("Oyuncu:", rapor[1])
    print("Rapor Türü:", rapor[2])

    print("\nGüçlü Yönler:")
    print(rapor[3])

    print("\nZayıf Yönler:")
    print(rapor[4])

    print("\nTaktik Uygunluk:")
    print(rapor[5])

    print("\nTransfer Riski:")
    print(rapor[6])

    print("\nGelişim Planı:")
    print(rapor[7])

    print("\nSon Öneri:")
    print(rapor[8])

    print("\nScout Puanı:", rapor[9])
    print("AI Güven Puanı:", rapor[10])
    print("Oluşturulma Tarihi:", rapor[11])


def oyuncu_rol_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    roller = oyuncu_rol_uyumunu_hesapla(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Rol Analizi ---\n")

    for sira, rol in enumerate(roller, start=1):
        print(f"{sira}. {rol['role_name']} (%{rol['fit_score']})")

        bilgi = rol.get("knowledge")

        if bilgi:
            print(f"   Türkçe Rol: {bilgi['turkish_name']}")
            print(f"   Açıklama: {bilgi['description']}")
            print(f"   Neden önemli: {bilgi['strength_explanation']}")
            print(f"   Risk: {bilgi['risk_explanation']}")
        else:
            print("   Bu rol için henüz bilgi tabanı açıklaması yok.")

        print()


def benzer_oyuncu_analizi():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuclar = benzer_oyunculari_bul(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Benzer Oyuncular ---\n")

    if len(sonuclar) == 0:
        print("Karşılaştırılacak başka oyuncu bulunamadı.")
        return

    for sira, sonuc in enumerate(sonuclar, start=1):
        print(
            f"{sira}. {sonuc['full_name']} "
            f"(%{sonuc['similarity_score']})"
        )

        if "comment" in sonuc:
            print(f"   Yorum: {sonuc['comment']}")
        else:
            print("   Yorum: Yorum bulunamadı.")


def takim_uygunluk_analizi():
    oyuncu_adi = input("Oyuncu adı: ")
    takim_adi = input("Takım adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = takim_uyumunu_hesapla(oyuncu["id"], takim_adi)

    if sonuc is None:
        print("Takım veya takım oyun stili bulunamadı.")
        return

    print(f"\n--- {oyuncu['full_name']} → {sonuc['takim_adi']} Takım Uyumu ---\n")
    print(f"Uyum Puanı: %{sonuc['uyum_puani']}")
    print(f"Sonuç: {sonuc['sonuc']}")

    print("\nGüçlü Uyum Nedenleri:")
    for madde in sonuc["guclu_nedenler"]:
        print("-", madde)

    print("\nBonuslar:")
    for madde in sonuc["bonuslar"]:
        print("-", madde)

    print("\nRiskler:")
    for madde in sonuc["riskler"]:
        print("-", madde)


def yeni_oyuncu_tam_ekleme_ekrani():
    print("\n--- Yeni Oyuncu Ekle ---\n")

    full_name = input("Ad Soyad: ")
    age = int(input("Yaş: "))
    nationality_id = int(input("Uyruk ID: "))
    height_cm = int(input("Boy cm: "))
    weight_kg = int(input("Kilo kg: "))
    preferred_foot = input("Ayak Left/Right/Both: ")
    primary_position = input("Ana mevki: ")
    secondary_position = input("İkinci mevki: ")
    current_team_id = int(input("Takım ID: "))
    shirt_number = int(input("Forma numarası: "))
    market_value_eur = int(input("Piyasa değeri EUR: "))

    player_id = yeni_oyuncu_ekle(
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
    )

    if player_id is None:
        print("Oyuncu eklenemedi.")
        return

    print(f"Oyuncu eklendi. ID: {player_id}")

    istatistik_ekle = input("Bu oyuncuya istatistik eklemek ister misin? (e/h): ")



    if istatistik_ekle.lower() == "e":
        season = input("Sezon: ")
        competition = input("Lig/Turnuva: ")
        appearances = int(input("Maç sayısı: "))
        starts = int(input("İlk 11: "))
        minutes_played = int(input("Dakika: "))
        goals = int(input("Gol: "))
        assists = int(input("Asist: "))
        shots = int(input("Şut: "))
        shots_on_target = int(input("İsabetli şut: "))
        key_passes = int(input("Kilit pas: "))
        successful_dribbles = int(input("Başarılı dribbling: "))
        pass_accuracy = float(input("Pas başarısı: "))
        tackles = int(input("Top kapma: "))
        interceptions = int(input("Araya girme: "))
        clearances = int(input("Uzaklaştırma: "))
        aerial_duels_won = int(input("Kazanılan hava topu: "))
        xg = float(input("xG: "))
        xa = float(input("xA: "))

        oyuncu_istatistik_ekle(
            player_id, season, competition, appearances, starts,
            minutes_played, goals, assists, shots, shots_on_target,
            key_passes, successful_dribbles, pass_accuracy,
            tackles, interceptions, clearances, aerial_duels_won, xg, xa
        )

    attribute_ekle = input("Bu oyuncuya attribute değerleri eklemek ister misin? (e/h): ")

    if attribute_ekle.lower() == "e":
        temel_attribute_kodlari = [
            "pace", "acceleration", "stamina", "strength",
            "technique", "first_touch", "passing", "vision",
            "dribbling", "finishing", "shooting",
            "decision_making", "leadership",
            "tackling", "pressing", "positioning"
        ]

        for kod in temel_attribute_kodlari:
            deger = float(input(f"{kod} değeri (0-100): "))
            oyuncu_attribute_ekle(player_id, kod, deger)

        print("Oyuncu attribute değerleri eklendi.")


def akilli_koc_raporu():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    rapor = akilli_rapor_olustur(oyuncu)
    print(rapor)

    kaydet = input("Bu akıllı rapor kaydedilsin mi? (e/h): ")

    if kaydet.lower() == "e":
        akilli_raporu_kaydet(
            player_id=oyuncu["id"],
            full_report=rapor,
            scout_score=0,
            ai_confidence_score=oyuncu.get("data_reliability_score") or 50
        )


def potansiyel_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = potansiyel_hesapla(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Potansiyel Analizi ---\n")
    print(f"Potansiyel Puanı: %{sonuc['potential_score']}")
    print(f"Yorum: {sonuc['comment']}")


def veri_guvenilirligi_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = veri_guvenilirligi_hesapla(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Veri Güvenilirliği ---\n")
    print(f"Güvenilirlik Puanı: %{sonuc['confidence_score']}")
    print(f"Yorum: {sonuc['comment']}")

    print("\nEksik Noktalar:")
    for madde in sonuc["missing_points"]:
        print("-", madde)

def transfer_onerisi_ekrani():
    print("\n--- Transfer Öneri Motoru ---\n")

    istenen_rol = input("İstenen rol: ")
    max_yas = int(input("Maksimum yaş: "))
    max_piyasa_degeri = int(input("Maksimum piyasa değeri EUR: "))

    oneriler = transfer_onerisi_getir(
        istenen_rol,
        max_yas,
        max_piyasa_degeri
    )

    if len(oneriler) == 0:
        print("Uygun oyuncu bulunamadı.")
        return

    print("\n--- Transfer Önerileri ---\n")

    for sira, oyuncu in enumerate(oneriler, start=1):
        print(f"{sira}. {oyuncu['full_name']}")
        print(f"   Yaş: {oyuncu['age']}")
        print(f"   Mevki: {oyuncu['position']}")
        print(f"   Piyasa Değeri: {oyuncu['market_value']} EUR")
        print(f"   Rol Uyumu: %{oyuncu['role_fit_score']}")
        print()
def taktik_uyum_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    print("\nTaktikler:")
    print("- 4-3-3 possession")
    print("- gegenpress")
    print("- counter attack")
    print("- low block")
    print("- wing play")

    taktik_adi = input("\nTaktik adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = taktik_uyum_hesapla(oyuncu["id"], taktik_adi)

    if sonuc is None:
        print("Taktik sistemi bulunamadı.")
        return

    print(f"\n--- {oyuncu['full_name']} Taktik Uyum Analizi ---\n")
    print(f"Taktik: {sonuc['taktik']}")
    print(f"Açıklama: {sonuc['description']}")
    print(f"Uyum Puanı: %{sonuc['fit_score']}")
    print(f"Yorum: {sonuc['comment']}")

    print("\nGüçlü Yönler:")
    for madde in sonuc["strengths"]:
        print("-", madde)

    print("\nEksikler/Riskler:")
    for madde in sonuc["weaknesses"]:
        print("-", madde)

def transfer_risk_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = transfer_riski_hesapla(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Transfer Risk Analizi ---\n")
    print(f"Risk Puanı: %{sonuc['risk_score']}")
    print(f"Sonuç: {sonuc['result']}")

    print("\nOlumlu Noktalar:")
    for madde in sonuc["positives"]:
        print("-", madde)

    print("\nRiskler:")
    for madde in sonuc["risks"]:
        print("-", madde)

def oyuncu_gelisim_simulasyonu():
    oyuncu_adi = input("Oyuncu adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = gelisim_simulasyonu_yap(oyuncu["id"])

    print(f"\n--- {oyuncu['full_name']} Gelişim Simülasyonu ---\n")
    print(f"Mevcut Seviye: %{sonuc['current_level']}")
    print(f"Potansiyel: %{sonuc['potential_score']}")
    print(f"Yorum: {sonuc['comment']}")

    print("\nTahmini Gelişim:")
    for satir in sonuc["projection"]:
        print(f"{satir['year']}: %{satir['level']}")

def csv_oyuncu_aktar():
    dosya_yolu = input(
        "CSV dosya yolu (örnek: ../data/players_import.csv): "
    )

    sonuc = csv_oyunculari_ice_aktar(dosya_yolu)

    print("\n--- CSV Aktarım Sonucu ---")
    print(sonuc["message"])

def transfer_uygunluk_raporu_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    takim_adi = input("Hedef takım adı: ")

    print("\nTaktikler:")
    print("- 4-3-3 possession")
    print("- gegenpress")
    print("- counter attack")
    print("- low block")
    print("- wing play")

    taktik_adi = input("\nHedef taktik adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    rapor = transfer_uygunluk_raporu_olustur(
        oyuncu,
        takim_adi,
        taktik_adi
    )

    print(rapor)

def lig_uyum_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")

    print("\nLigler:")
    print("- Premier League")
    print("- La Liga")
    print("- Serie A")
    print("- Bundesliga")
    print("- Super Lig")

    lig_adi = input("\nHedef lig adı: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = lig_uyumu_hesapla(oyuncu["id"], lig_adi)

    if sonuc is None:
        print("Lig profili bulunamadı.")
        return

    print(f"\n--- {oyuncu['full_name']} Lig Uyum Analizi ---\n")
    print(f"Lig: {sonuc['league_name']}")
    print(f"Açıklama: {sonuc['description']}")
    print(f"Uyum Puanı: %{sonuc['fit_score']}")
    print(f"Yorum: {sonuc['comment']}")

    print("\nGüçlü Yönler:")
    for madde in sonuc["strengths"]:
        print("-", madde)

    print("\nRiskler:")
    for madde in sonuc["risks"]:
        print("-", madde)

def ulke_adaptasyon_analizi_yap():
    oyuncu_adi = input("Oyuncu adı: ")
    hedef_ulke = input("Hedef ülke: ")

    oyuncu = oyuncu_ara(oyuncu_adi)

    if oyuncu is None:
        print("Oyuncu bulunamadı.")
        return

    sonuc = ulke_adaptasyon_riski_hesapla(oyuncu["id"], hedef_ulke)

    if sonuc is None:
        print("Ülke profili bulunamadı.")
        return

    print(f"\n--- {oyuncu['full_name']} Ülke Adaptasyon Riski ---\n")
    print(f"Hedef Ülke: {sonuc['country']}")
    print(f"Adaptasyon Risk Puanı: %{sonuc['risk_score']}")
    print(f"Yorum: {sonuc['comment']}")

    print("\nOlumlu Noktalar:")
    for madde in sonuc["positives"]:
        print("-", madde)

    print("\nRiskler:")
    for madde in sonuc["risks"]:
        print("-", madde)
def menu():
    while True:
        print("\n==============================")
        print("            KOÇ AI")
        print("==============================")
        print("1  - Yeni scout raporu oluştur")
        print("2  - Kayıtlı raporları listele")
        print("3  - Rapor detayını görüntüle")
        print("4  - Çıkış")
        print("5  - Oyuncu rol analizi")
        print("6  - Benzer oyuncuları bul")
        print("7  - Takıma uygunluk analizi")
        print("8  - Yeni oyuncu ekle")
        print("9  - Akıllı KOÇ raporu oluştur")
        print("10 - Potansiyel analizi")
        print("11 - Veri güvenilirliği analizi")
        print("12 - Transfer önerisi al")
        print("13 - Taktik uyum analizi")
        print("14 - Transfer risk analizi")
        print("15 - Oyuncu gelişim simülasyonu")
        print("16 - CSV'den oyuncu aktar")
        print("17 - Transfer uygunluk raporu")
        print("18 - Lig uyum analizi")
        print("19 - Ülke adaptasyon riski")
        print("20 - xG / xA performans analizi")
        print("21 - Profesyonel oyuncu performans raporu")
        print("22 - Son transfer raporlarını listele")
        print("23 - Son transfer raporunu görüntüle")
        print("24 - İki oyuncuyu karşılaştır")
        print("25 - Son oyuncu karşılaştırmalarını listele")
        print("26 - Son oyuncu karşılaştırmasını görüntüle")
        print("27 - Transfer kısa liste oluştur")
        print("28 - Son kısa listeleri listele")
        print("29 - Son kısa liste raporunu görüntüle")
        print("30 - Kayıtlı transfer raporu seçerek görüntüle")
        print("31 - Kayıtlı oyuncu karşılaştırması seçerek görüntüle")
        print("32 - Kayıtlı kısa liste raporu seçerek görüntüle")
        print("33 - Sistem sağlık kontrolü")
        print("34 - Arşiv bakım ve index onarım")
        print("35 - Oyuncu arama ve veri özeti")
        print("36 - Son kısa listeden aday seçip transfer raporu oluştur")
        print("37 - Takım kadro ve veri özeti")
        print("38 - Takım ihtiyaç analizi")
        print("39 - Takım ihtiyacına göre otomatik kısa liste oluştur")
        print("40 - Otomatik en iyi transfer adayını raporla")
        print("41 - Otomatik ilk adayları detaylı incele")
        print("42 - Otomatik aday inceleme raporlarını listele")
        print("43 - Son otomatik aday inceleme raporunu görüntüle")
        print("44 - Kayıtlı otomatik aday inceleme raporu seçerek görüntüle")
        print("45 - Tüm arşiv raporlarında ara")
        print("46 - Arşivde ara ve seçilen raporu aç")
        print("47 - Oyuncu karar merkezi")
        print("48 - Oyuncu karar merkezi raporu oluştur ve kaydet")
        print("49 - Oyuncu karar merkezi raporlarını listele")
        print("50 - Son oyuncu karar merkezi raporunu görüntüle")
        print("51 - Kayıtlı oyuncu karar merkezi raporu seçerek görüntüle")
        print("52 - Arşiv kontrol paneli")
        print("53 - Gelişmiş arşiv bakım ve tüm indexleri onar")
        print("54 - Sistem genel test ve modül kontrolü")
        print("55 - Akıllı menü rehberi ve proje kullanım kılavuzu")
        print("56 - Futbolcu analiz veri modeli v2 kurulum ve kontrol")
        print("57 - Futbolcu veri modeli v2 CSV şablonları ve veri import")
        print("58 - Pozisyon sınıflandırma motoru")
        print("59 - Pozisyon bazlı analiz ağırlık motoru")
        print("60 - Veri güven skoru v2")
        print("61 - Sakatlık riski motoru")
        print("62 - Sözleşme, piyasa değeri ve maliyet analiz motoru")
        print("63 - Kaleci analiz motoru")
        print("64 - Defans oyuncusu analiz motoru")
        print("65 - Orta saha oyuncusu analiz motoru")
        print("66 - Hücum oyuncusu analiz motoru v2")
        print("67 - Genel scout karar motoru")
        print("68 - Tüm pozisyonlar için final futbolcu raporu")
        print("69 - Backend genel futbol zekâ testi")
        print("72 - AI Koç sohbet motoru")

        secim = input("\nSeçiminiz: ")

        if secim == "1":
            yeni_scout_raporu_olustur()
        elif secim == "2":
            raporlari_listele()
        elif secim == "3":
            rapor_detayi_goster()
        elif secim == "4":
            print("KOÇ AI kapatılıyor.")
            break
        elif secim == "5":
            oyuncu_rol_analizi_yap()
        elif secim == "6":
            benzer_oyuncu_analizi()
        elif secim == "7":
            takim_uygunluk_analizi()
        elif secim == "8":
            yeni_oyuncu_tam_ekleme_ekrani()
        elif secim == "9":
            akilli_koc_raporu()
        elif secim == "10":
            potansiyel_analizi_yap()
        elif secim == "11":
            veri_guvenilirligi_analizi_yap()
        elif secim == "12":
            transfer_onerisi_ekrani()
        elif secim == "13":
            taktik_uyum_analizi_yap()
        elif secim == "14":
            transfer_risk_analizi_yap()
        elif secim == "15":
            oyuncu_gelisim_simulasyonu()
        elif secim == "16":
            csv_oyuncu_aktar()
        elif secim == "17":
            oyuncu_adi = input("Oyuncu adı: ")

            oyuncu = oyuncu_ara(oyuncu_adi)

            if oyuncu is None:
                print("Oyuncu bulunamadı.")
            else:
                takim_adi = input("Hedef takım adı: ")

                print("\nTaktikler:")
                print("- 4-3-3 possession")
                print("- gegenpress")
                print("- counter attack")
                print("- low block")
                print("- wing play")

                taktik_adi = input("\nHedef taktik adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                rapor = transfer_uygunluk_raporu_olustur(
                    oyuncu,
                    takim_adi,
                    taktik_adi,
                    veri_sezonu,
                    veri_ligi
                )

                print(rapor)

                transfer_raporunu_dosyaya_kaydet(
                    rapor,
                    oyuncu.get("full_name"),
                    takim_adi,
                    veri_sezonu,
                    veri_ligi
                )

        elif secim == "18":
            lig_uyum_analizi_yap()
        elif secim == "19":
            ulke_adaptasyon_analizi_yap()
        elif secim == "20":
            player_name = input("Oyuncu adı: ")

            season = input("Sezon giriniz (boş bırakırsan 2024/2025): ")
            if season.strip() == "":
                season = "2024/2025"

            competition = input("Lig giriniz (boş bırakırsan EPL): ")
            if competition.strip() == "":
                competition = "EPL"

            oyuncu_expected_performance_analizi(
                player_name,
                season,
                competition
            )
        elif secim == "21":
            player_name = input("Oyuncu adı: ")

            season = input("Sezon giriniz (boş bırakırsan 2024/2025): ")
            if season.strip() == "":
                season = "2024/2025"

            competition = input("Lig giriniz (boş bırakırsan EPL): ")
            if competition.strip() == "":
                competition = "EPL"

            profesyonel_oyuncu_raporu(
                player_name,
                season,
                competition
            )
        elif secim == "22":
            raporlar = son_transfer_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı transfer raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON TRANSFER RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Rapor ID: {rapor.get('report_id', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Oyuncu: {rapor.get('player_name', 'Bilinmiyor')}")
                    print(f"   Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   Genel Skor: {rapor.get('general_score', 'Bilinmiyor')}")
                    print(f"   Karar: {rapor.get('decision', 'Bilinmiyor')}")
                    print(f"   Aksiyon: {rapor.get('action', 'Bilinmiyor')}")
                    print(f"   Dosya: {rapor.get('txt_path', 'Bilinmiyor')}")
        elif secim == "23":
            rapor_metni = son_transfer_raporunu_oku()

            if rapor_metni is None:
                print("\nHenüz son transfer raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON TRANSFER RAPORU")
                print("========================================")
                print(rapor_metni)
        elif secim == "24":
            oyuncu_adi_1 = input("1. oyuncu adı: ")
            oyuncu_adi_2 = input("2. oyuncu adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            rapor = oyuncu_karsilastirma_raporu_olustur(
                oyuncu_adi_1,
                oyuncu_adi_2,
                veri_sezonu,
                veri_ligi
            )

            print(rapor)

            oyuncu_karsilastirma_raporunu_kaydet(
                rapor,
                oyuncu_adi_1,
                oyuncu_adi_2,
                veri_sezonu,
                veri_ligi
            )
        elif secim == "25":
            raporlar = son_oyuncu_karsilastirma_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı oyuncu karşılaştırma raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON OYUNCU KARŞILAŞTIRMALARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Karşılaştırma ID: {rapor.get('comparison_id', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   1. Oyuncu: {rapor.get('player_1', 'Bilinmiyor')}")
                    print(f"   2. Oyuncu: {rapor.get('player_2', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   1. Oyuncu Skoru: {rapor.get('player_1_score', 'Bilinmiyor')}")
                    print(f"   2. Oyuncu Skoru: {rapor.get('player_2_score', 'Bilinmiyor')}")
                    print(f"   Karar: {rapor.get('decision_summary', 'Bilinmiyor')}")
                    print(f"   Dosya: {rapor.get('txt_path', 'Bilinmiyor')}")


        elif secim == "26":
            rapor_metni = son_oyuncu_karsilastirma_raporunu_oku()

            if rapor_metni is None:
                print("\nHenüz son oyuncu karşılaştırma raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON OYUNCU KARŞILAŞTIRMA RAPORU")
                print("========================================")
                print(rapor_metni)

        elif secim == "27":
            hedef_takim = input("Hedef takım adı: ")

            print("\nTaktikler:")
            print("- 4-3-3 possession")
            print("- gegenpress")
            print("- counter attack")
            print("- low block")
            print("- wing play")

            hedef_taktik = input("\nHedef taktik adı: ")

            print("\nRol tipleri:")
            print("- attacker  : Hücumcu / skorer")
            print("- creator   : Yaratıcı oyuncu")
            print("- winger    : Kanat oyuncusu")
            print("- forward   : Forvet")
            print("- balanced  : Dengeli hücum profili")

            rol_tipi = input("\nAranan rol tipi (boş bırakırsan balanced): ")
            if rol_tipi.strip() == "":
                rol_tipi = "balanced"

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 700): ")
            if min_dakika_input.strip() == "":
                min_dakika = 700
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 700

            top_n_input = input("Kaç aday listelensin? (boş bırakırsan 10): ")
            if top_n_input.strip() == "":
                top_n = 10
            else:
                try:
                    top_n = int(top_n_input)
                except:
                    top_n = 10

            rapor = transfer_kisa_liste_raporu_olustur(
                hedef_takim,
                hedef_taktik,
                rol_tipi,
                veri_sezonu,
                veri_ligi,
                min_dakika,
                top_n
            )

            print(rapor)

            transfer_kisa_liste_raporunu_kaydet(
                rapor,
                hedef_takim,
                hedef_taktik,
                rol_tipi,
                veri_sezonu,
                veri_ligi
            )


        elif secim == "28":
            raporlar = son_kisa_liste_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı kısa liste raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON TRANSFER KISA LİSTELERİ")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Kısa Liste ID: {rapor.get('shortlist_id', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Rol Tipi: {rapor.get('role_type', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   En İyi Aday: {rapor.get('best_candidate', 'Bilinmiyor')}")
                    print(f"   En İyi Skor: {rapor.get('best_score', 'Bilinmiyor')}")
                    print(f"   Dosya: {rapor.get('txt_path', 'Bilinmiyor')}")


        elif secim == "29":
            rapor_metni = son_kisa_liste_raporunu_oku()

            if rapor_metni is None:
                print("\nHenüz son kısa liste raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON TRANSFER KISA LİSTE RAPORU")
                print("========================================")
                print(rapor_metni)

        elif secim == "30":
            raporlar = son_transfer_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı transfer raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      KAYITLI TRANSFER RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Oyuncu: {rapor.get('player_name', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Genel Skor: {rapor.get('general_score', 'Bilinmiyor')}")
                    print(f"   Karar: {rapor.get('decision', 'Bilinmiyor')}")

                secilen = input("\nGörüntülemek istediğin rapor numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(raporlar):
                        print("Geçersiz seçim.")
                    else:
                        dosya_yolu = raporlar[secilen_index].get("txt_path")
                        rapor_metni = transfer_raporu_oku(dosya_yolu)

                        if rapor_metni is None:
                            print("Rapor okunamadı.")
                        else:
                            print("\n========================================")
                            print("      SEÇİLEN TRANSFER RAPORU")
                            print("========================================")
                            print(rapor_metni)

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")


        elif secim == "31":
            raporlar = son_oyuncu_karsilastirma_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı oyuncu karşılaştırma raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      KAYITLI OYUNCU KARŞILAŞTIRMALARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. {rapor.get('player_1', 'Bilinmiyor')} vs {rapor.get('player_2', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   1. Oyuncu Skoru: {rapor.get('player_1_score', 'Bilinmiyor')}")
                    print(f"   2. Oyuncu Skoru: {rapor.get('player_2_score', 'Bilinmiyor')}")
                    print(f"   Karar: {rapor.get('decision_summary', 'Bilinmiyor')}")

                secilen = input("\nGörüntülemek istediğin karşılaştırma numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(raporlar):
                        print("Geçersiz seçim.")
                    else:
                        dosya_yolu = raporlar[secilen_index].get("txt_path")
                        rapor_metni = oyuncu_karsilastirma_raporu_oku(dosya_yolu)

                        if rapor_metni is None:
                            print("Rapor okunamadı.")
                        else:
                            print("\n========================================")
                            print("      SEÇİLEN OYUNCU KARŞILAŞTIRMA RAPORU")
                            print("========================================")
                            print(rapor_metni)

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")


        elif secim == "32":
            raporlar = son_kisa_liste_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı kısa liste raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      KAYITLI TRANSFER KISA LİSTELERİ")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Rol Tipi: {rapor.get('role_type', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   En İyi Aday: {rapor.get('best_candidate', 'Bilinmiyor')}")
                    print(f"   En İyi Skor: {rapor.get('best_score', 'Bilinmiyor')}")

                secilen = input("\nGörüntülemek istediğin kısa liste numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(raporlar):
                        print("Geçersiz seçim.")
                    else:
                        dosya_yolu = raporlar[secilen_index].get("txt_path")
                        rapor_metni = kisa_liste_raporu_oku(dosya_yolu)

                        if rapor_metni is None:
                            print("Rapor okunamadı.")
                        else:
                            print("\n========================================")
                            print("      SEÇİLEN TRANSFER KISA LİSTE RAPORU")
                            print("========================================")
                            print(rapor_metni)

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")

        elif secim == "33":
            rapor = sistem_saglik_raporu_olustur()
            print(rapor)

        elif secim == "34":
            rapor = arsiv_bakim_ve_onarim_yap()
            print(rapor)

        elif secim == "35":
            arama_metni = input("Oyuncu adı veya arama metni: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = None

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
            if veri_ligi.strip() == "":
                veri_ligi = None

            limit_input = input("Kaç sonuç gösterilsin? (boş bırakırsan 10): ")
            if limit_input.strip() == "":
                limit = 10
            else:
                try:
                    limit = int(limit_input)
                except:
                    limit = 10

            rapor = oyuncu_arama_raporu_olustur(
                arama_metni,
                veri_sezonu,
                veri_ligi,
                limit
            )

            print(rapor)

        elif secim == "36":
            bilgi = son_kisa_liste_bilgisi_getir()

            if not bilgi["exists"]:
                print("\n" + bilgi["message"])
            elif len(bilgi["candidates"]) == 0:
                print("\nSon kısa listede aday bulunamadı.")
            else:
                print(son_kisa_liste_aday_ozeti_olustur())

                secilen = input("\nTransfer raporu oluşturmak istediğin aday numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(bilgi["candidates"]):
                        print("Geçersiz seçim.")
                    else:
                        aday = bilgi["candidates"][secilen_index]
                        oyuncu_adi = aday["player_name"]

                        oyuncu = oyuncu_ara(oyuncu_adi)

                        if oyuncu is None:
                            print("Seçilen oyuncu veri tabanında bulunamadı.")
                            print("Oyuncu adı:")
                            print(oyuncu_adi)
                        else:
                            print("\nSeçilen aday:")
                            print(oyuncu_adi)

                            print("\nTransfer raporu oluşturuluyor...")

                            rapor = transfer_uygunluk_raporu_olustur(
                                oyuncu,
                                bilgi["target_team"],
                                bilgi["target_tactic"],
                                bilgi["season"],
                                bilgi["competition"]
                            )

                            print(rapor)

                            transfer_raporunu_dosyaya_kaydet(
                                rapor,
                                oyuncu.get("full_name"),
                                bilgi["target_team"],
                                bilgi["season"],
                                bilgi["competition"],
                                bilgi["target_tactic"]
                            )

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")

        elif secim == "37":
            takim_adi = input("Takım adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 0): ")
            if min_dakika_input.strip() == "":
                min_dakika = 0
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 0

            top_n_input = input("Kaç oyuncu gösterilsin? (boş bırakırsan 10): ")
            if top_n_input.strip() == "":
                top_n = 10
            else:
                try:
                    top_n = int(top_n_input)
                except:
                    top_n = 10

            rapor = takim_kadro_raporu_olustur(
                takim_adi,
                veri_sezonu,
                veri_ligi,
                min_dakika,
                top_n
            )

            print(rapor)

        elif secim == "38":
            takim_adi = input("Takım adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 700): ")
            if min_dakika_input.strip() == "":
                min_dakika = 700
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 700

            rapor = takim_ihtiyac_analizi_raporu_olustur(
                takim_adi,
                veri_sezonu,
                veri_ligi,
                min_dakika
            )

            print(rapor)

        elif secim == "39":
            takim_adi = input("Hedef takım adı: ")

            print("\nTaktikler:")
            print("- 4-3-3 possession")
            print("- gegenpress")
            print("- counter attack")
            print("- low block")
            print("- wing play")

            hedef_taktik = input("\nHedef taktik adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 700): ")
            if min_dakika_input.strip() == "":
                min_dakika = 700
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 700

            top_n_input = input("Kaç aday listelensin? (boş bırakırsan 10): ")
            if top_n_input.strip() == "":
                top_n = 10
            else:
                try:
                    top_n = int(top_n_input)
                except:
                    top_n = 10

            sonuc = takim_ihtiyacina_gore_kisa_liste_raporu_olustur(
                takim_adi,
                hedef_taktik,
                veri_sezonu,
                veri_ligi,
                min_dakika,
                top_n
            )

            rapor = sonuc["report"]
            onerilen_rol = sonuc["recommended_role"]

            print(rapor)

            transfer_kisa_liste_raporunu_kaydet(
                rapor,
                takim_adi,
                hedef_taktik,
                onerilen_rol,
                veri_sezonu,
                veri_ligi
            )

        elif secim == "40":
            takim_adi = input("Hedef takım adı: ")

            print("\nTaktikler:")
            print("- 4-3-3 possession")
            print("- gegenpress")
            print("- counter attack")
            print("- low block")
            print("- wing play")

            hedef_taktik = input("\nHedef taktik adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 700): ")
            if min_dakika_input.strip() == "":
                min_dakika = 700
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 700

            top_n_input = input("Kaç aday içinden seçim yapılsın? (boş bırakırsan 10): ")
            if top_n_input.strip() == "":
                top_n = 10
            else:
                try:
                    top_n = int(top_n_input)
                except:
                    top_n = 10

            print("\nTakım ihtiyacı analiz ediliyor...")

            analiz = otomatik_rol_belirle(
                takim_adi,
                veri_sezonu,
                veri_ligi,
                min_dakika
            )

            onerilen_rol = analiz.get("recommended_role", "balanced")

            print("\nOtomatik seçilen rol tipi:")
            print(onerilen_rol)

            print("\nKısa liste oluşturuluyor...")

            kisa_liste_sonucu = kisa_liste_olustur(
                takim_adi,
                hedef_taktik,
                onerilen_rol,
                veri_sezonu,
                veri_ligi,
                min_dakika,
                top_n
            )

            adaylar = kisa_liste_sonucu.get("candidates", [])

            if len(adaylar) == 0:
                print("\nUygun transfer adayı bulunamadı.")
                print("Minimum dakikayı düşürmeyi veya sezon/lig filtresini değiştirmeyi deneyebilirsin.")
            else:
                en_iyi_aday = adaylar[0]
                oyuncu_adi = en_iyi_aday.get("full_name")

                print("\nEn iyi aday otomatik seçildi:")
                print(f"Oyuncu: {oyuncu_adi}")
                print(f"Takım: {en_iyi_aday.get('team')}")
                print(f"Kısa Liste Skoru: %{en_iyi_aday.get('shortlist_score')}")
                print(f"Seviye: {en_iyi_aday.get('shortlist_level')}")
                print(f"Rol Profili: {en_iyi_aday.get('role_display')}")

                oyuncu = oyuncu_ara(oyuncu_adi)

                if oyuncu is None:
                    print("\nSeçilen aday veri tabanında bulunamadı.")
                    print("Oyuncu adı:")
                    print(oyuncu_adi)
                else:
                    print("\nDetaylı transfer uygunluk raporu oluşturuluyor...")

                    rapor = transfer_uygunluk_raporu_olustur(
                        oyuncu,
                        takim_adi,
                        hedef_taktik,
                        veri_sezonu,
                        veri_ligi
                    )

                    final_rapor = f"""
        ========================================
              KOÇ AI OTOMATİK TRANSFER KARARI
        ========================================

        Hedef Takım: {takim_adi}
        Hedef Taktik: {hedef_taktik}
        Veri: {veri_sezonu} - {veri_ligi}

        Otomatik Belirlenen Rol: {onerilen_rol}

        Otomatik Seçilen En İyi Aday:
        - Oyuncu: {oyuncu_adi}
        - Mevcut Takım: {en_iyi_aday.get('team')}
        - Kısa Liste Skoru: %{en_iyi_aday.get('shortlist_score')}
        - Seviye: {en_iyi_aday.get('shortlist_level')}
        - Rol Profili: {en_iyi_aday.get('role_display')}

        ========================================
              DETAYLI TRANSFER RAPORU
        ========================================

        {rapor}
        """

                    print(final_rapor)

                    transfer_raporunu_dosyaya_kaydet(
                        final_rapor,
                        oyuncu.get("full_name"),
                        takim_adi,
                        veri_sezonu,
                        veri_ligi,
                        hedef_taktik,
                        {
                            "auto_pipeline": True,
                            "recommended_role": onerilen_rol,
                            "shortlist_score": en_iyi_aday.get("shortlist_score"),
                            "shortlist_level": en_iyi_aday.get("shortlist_level"),
                            "candidate_team": en_iyi_aday.get("team")
                        }
                    )

        elif secim == "41":
            takim_adi = input("Hedef takım adı: ")

            print("\nTaktikler:")
            print("- 4-3-3 possession")
            print("- gegenpress")
            print("- counter attack")
            print("- low block")
            print("- wing play")

            hedef_taktik = input("\nHedef taktik adı: ")

            veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
            if veri_sezonu.strip() == "":
                veri_sezonu = "2024/2025"

            veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
            if veri_ligi.strip() == "":
                veri_ligi = "EPL"

            min_dakika_input = input("Minimum dakika giriniz (boş bırakırsan 700): ")
            if min_dakika_input.strip() == "":
                min_dakika = 700
            else:
                try:
                    min_dakika = int(min_dakika_input)
                except:
                    min_dakika = 700

            shortlist_pool_input = input("Kısa liste havuzu kaç aday olsun? (boş bırakırsan 10): ")
            if shortlist_pool_input.strip() == "":
                shortlist_pool = 10
            else:
                try:
                    shortlist_pool = int(shortlist_pool_input)
                except:
                    shortlist_pool = 10

            review_count_input = input("Kaç aday detaylı incelensin? (boş bırakırsan 3): ")
            if review_count_input.strip() == "":
                review_count = 3
            else:
                try:
                    review_count = int(review_count_input)
                except:
                    review_count = 3

            sonuc = otomatik_aday_inceleme_raporu_olustur(
                takim_adi,
                hedef_taktik,
                veri_sezonu,
                veri_ligi,
                min_dakika,
                shortlist_pool,
                review_count
            )

            rapor = sonuc["report"]

            print(rapor)

            otomatik_aday_inceleme_raporunu_kaydet(
                rapor,
                takim_adi,
                hedef_taktik,
                sonuc["recommended_role"],
                veri_sezonu,
                veri_ligi,
                sonuc["best_candidate"],
                sonuc["candidate_count"]
            )

        elif secim == "42":
            raporlar = auto_review_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı otomatik aday inceleme raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      OTOMATİK ADAY İNCELEME RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Rapor ID: {rapor.get('review_id', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Önerilen Rol: {rapor.get('recommended_role', 'Bilinmiyor')}")
                    print(f"   Sezon/Lig: {rapor.get('data_season', 'Bilinmiyor')} - {rapor.get('data_league', 'Bilinmiyor')}")
                    print(f"   En Güçlü Aday: {rapor.get('best_candidate', 'Bilinmiyor')}")
                    print(f"   İncelenen Aday Sayısı: {rapor.get('candidate_count', 'Bilinmiyor')}")
                    print(f"   Dosya: {rapor.get('txt_path', 'Bilinmiyor')}")


        elif secim == "43":
            rapor_metni = son_auto_review_raporunu_oku()

            if rapor_metni is None:
                print("\nHenüz son otomatik aday inceleme raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON OTOMATİK ADAY İNCELEME RAPORU")
                print("========================================")
                print(rapor_metni)


        elif secim == "44":
            raporlar = auto_review_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı otomatik aday inceleme raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      KAYITLI OTOMATİK ADAY İNCELEME RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Hedef Takım: {rapor.get('target_team', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Hedef Taktik: {rapor.get('target_tactic', 'Bilinmiyor')}")
                    print(f"   Önerilen Rol: {rapor.get('recommended_role', 'Bilinmiyor')}")
                    print(f"   En Güçlü Aday: {rapor.get('best_candidate', 'Bilinmiyor')}")
                    print(f"   İncelenen Aday Sayısı: {rapor.get('candidate_count', 'Bilinmiyor')}")

                secilen = input("\nGörüntülemek istediğin rapor numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(raporlar):
                        print("Geçersiz seçim.")
                    else:
                        dosya_yolu = raporlar[secilen_index].get("txt_path")
                        rapor_metni = auto_review_raporu_oku(dosya_yolu)

                        if rapor_metni is None:
                            print("Rapor okunamadı.")
                        else:
                            print("\n========================================")
                            print("      SEÇİLEN OTOMATİK ADAY İNCELEME RAPORU")
                            print("========================================")
                            print(rapor_metni)

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")

        elif secim == "45":
            arama_metni = input("Aranacak kelime / oyuncu / takım / taktik: ")

            print("\nRapor tipi filtresi:")
            print("- hepsi")
            print("- transfer")
            print("- comparison")
            print("- shortlist")
            print("- auto_review")

            rapor_tipi = input("Rapor tipi seçiniz (boş bırakırsan hepsi): ")
            if rapor_tipi.strip() == "":
                rapor_tipi = "hepsi"

            limit_input = input("Kaç sonuç gösterilsin? (boş bırakırsan 10): ")
            if limit_input.strip() == "":
                limit = 10
            else:
                try:
                    limit = int(limit_input)
                except:
                    limit = 10

            rapor = arsiv_arama_raporu_olustur(
                arama_metni,
                rapor_tipi,
                limit
            )

            print(rapor)

        elif secim == "46":
            arama_metni = input("Aranacak kelime / oyuncu / takım / taktik: ")

            print("\nRapor tipi filtresi:")
            print("- hepsi")
            print("- transfer")
            print("- comparison")
            print("- shortlist")
            print("- auto_review")

            rapor_tipi = input("Rapor tipi seçiniz (boş bırakırsan hepsi): ")
            if rapor_tipi.strip() == "":
                rapor_tipi = "hepsi"

            limit_input = input("Kaç sonuç gösterilsin? (boş bırakırsan 10): ")
            if limit_input.strip() == "":
                limit = 10
            else:
                try:
                    limit = int(limit_input)
                except:
                    limit = 10

            sonuclar = arsivde_ara_ve_sonuclari_getir(
                arama_metni,
                rapor_tipi,
                limit
            )

            print(arama_sonuc_listesi_olustur(sonuclar))

            if len(sonuclar) == 0:
                print("Açılacak rapor bulunamadı.")
            else:
                secilen = input("\nAçmak istediğin rapor numarası: ")

                sonuc = secilen_arsiv_raporunu_ac(
                    sonuclar,
                    secilen
                )

                if not sonuc["success"]:
                    print(sonuc["message"])
                else:
                    print(sonuc["report"])

        elif secim == "47":
            oyuncu_adi = input("Oyuncu adı veya arama metni: ")

            limit_input = input("Kaç arşiv sonucu incelensin? (boş bırakırsan 20): ")
            if limit_input.strip() == "":
                limit = 20
            else:
                try:
                    limit = int(limit_input)
                except:
                    limit = 20

            rapor = oyuncu_karar_merkezi_raporu_olustur(
                oyuncu_adi,
                limit
            )

            print(rapor)

        elif secim == "48":
            oyuncu_adi = input("Oyuncu adı veya arama metni: ")

            limit_input = input("Kaç arşiv sonucu incelensin? (boş bırakırsan 20): ")
            if limit_input.strip() == "":
                limit = 20
            else:
                try:
                    limit = int(limit_input)
                except:
                    limit = 20

            rapor = oyuncu_karar_merkezi_raporu_olustur_ve_kaydet(
                oyuncu_adi,
                limit
            )

            print(rapor)


        elif secim == "49":
            raporlar = oyuncu_karar_merkezi_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı oyuncu karar merkezi raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      OYUNCU KARAR MERKEZİ RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Rapor ID: {rapor.get('decision_report_id', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Oyuncu Araması: {rapor.get('player_search', 'Bilinmiyor')}")
                    print(f"   Karar Seviyesi: {rapor.get('decision_level', 'Bilinmiyor')}")
                    print(f"   Toplam Rapor: {rapor.get('total_reports', 'Bilinmiyor')}")
                    print(f"   Transfer Raporu: {rapor.get('transfer_report_count', 'Bilinmiyor')}")
                    print(f"   Karşılaştırma Raporu: {rapor.get('comparison_report_count', 'Bilinmiyor')}")
                    print(f"   Kısa Liste Raporu: {rapor.get('shortlist_report_count', 'Bilinmiyor')}")
                    print(f"   Otomatik Aday İnceleme: {rapor.get('auto_review_report_count', 'Bilinmiyor')}")
                    print(f"   Dosya: {rapor.get('txt_path', 'Bilinmiyor')}")


        elif secim == "50":
            rapor_metni = son_oyuncu_karar_merkezi_raporunu_oku()

            if rapor_metni is None:
                print("\nHenüz son oyuncu karar merkezi raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      SON OYUNCU KARAR MERKEZİ RAPORU")
                print("========================================")
                print(rapor_metni)


        elif secim == "51":
            raporlar = oyuncu_karar_merkezi_raporlarini_listele(limit=10)

            if len(raporlar) == 0:
                print("\nHenüz kayıtlı oyuncu karar merkezi raporu bulunamadı.")
            else:
                print("\n========================================")
                print("      KAYITLI OYUNCU KARAR MERKEZİ RAPORLARI")
                print("========================================")

                for sira, rapor in enumerate(raporlar, start=1):
                    print(f"\n{sira}. Oyuncu Araması: {rapor.get('player_search', 'Bilinmiyor')}")
                    print(f"   Tarih: {rapor.get('created_at', 'Bilinmiyor')}")
                    print(f"   Karar Seviyesi: {rapor.get('decision_level', 'Bilinmiyor')}")
                    print(f"   Toplam Rapor: {rapor.get('total_reports', 'Bilinmiyor')}")

                secilen = input("\nGörüntülemek istediğin rapor numarası: ")

                try:
                    secilen_index = int(secilen) - 1

                    if secilen_index < 0 or secilen_index >= len(raporlar):
                        print("Geçersiz seçim.")
                    else:
                        dosya_yolu = raporlar[secilen_index].get("txt_path")
                        rapor_metni = oyuncu_karar_merkezi_raporu_oku(dosya_yolu)

                        if rapor_metni is None:
                            print("Rapor okunamadı.")
                        else:
                            print("\n========================================")
                            print("      SEÇİLEN OYUNCU KARAR MERKEZİ RAPORU")
                            print("========================================")
                            print(rapor_metni)

                except:
                    print("Geçersiz giriş. Lütfen sayı gir.")

        elif secim == "52":
            rapor = arsiv_dashboard_raporu_olustur()
            print(rapor)

        elif secim == "53":
            rapor = gelismis_arsiv_bakim_ve_onarim_yap()
            print(rapor)

        elif secim == "54":
            rapor = sistem_genel_test_raporu_olustur()
            print(rapor)

        elif secim == "55":
            print("\nNe yapmak istiyorsun?")
            print("1 - Bir oyuncuyu bulmak ve verisini görmek istiyorum")
            print("2 - Bir oyuncu için transfer raporu oluşturmak istiyorum")
            print("3 - İki oyuncuyu karşılaştırmak istiyorum")
            print("4 - Bir takımın kadrosunu ve ihtiyacını analiz etmek istiyorum")
            print("5 - Bir takım için otomatik transfer adayı bulmak istiyorum")
            print("6 - İlk 3/5 transfer adayını detaylı incelemek istiyorum")
            print("7 - Arşivde eski rapor aramak istiyorum")
            print("8 - Bir oyuncu hakkında geçmiş raporlardan genel karar çıkarmak istiyorum")
            print("9 - Sistemin sağlıklı çalışıp çalışmadığını kontrol etmek istiyorum")
            print("10 - Projenin genel akışını görmek istiyorum")

            rehber_secim = input("\nSeçim yapınız (boş bırakırsan genel rehber): ")

            if rehber_secim.strip() == "":
                rehber_secim = None

            rapor = menu_rehberi_raporu_olustur(
                rehber_secim
            )

            print(rapor)

        elif secim == "56":
            rapor = futbolcu_veri_modeli_v2_kur_ve_kontrol_et()
            print(rapor)

        elif secim == "57":
            print("\nV2 veri import sistemi")
            print("1 - CSV şablonlarını oluştur")
            print("2 - data/v2_imports klasöründeki CSV dosyalarını import et")

            islem = input("\nSeçim yapınız: ")

            rapor = futbolcu_v2_import_sistemi_calistir(
                islem
            )

            print(rapor)

        elif secim == "58":
            print("\nPozisyon sınıflandırma motoru")
            print("1 - Tek oyuncu pozisyon sınıflandırma raporu")
            print("2 - Tüm oyuncuları sınıflandır ve player_positions tablosunu güncelle")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = pozisyon_siniflandirma_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")
                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = pozisyon_siniflandirma_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "59":
            print("\nPozisyon bazlı analiz ağırlık motoru")
            print("1 - Tek oyuncu pozisyon bazlı ağırlık analizi")
            print("2 - Pozisyon analiz ağırlıklarını listele")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = pozisyon_agirlik_analiz_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    "all"
                )

                print(rapor)

            elif islem == "2":
                print("\nPozisyon grupları:")
                print("- all")
                print("- goalkeeper")
                print("- center_back")
                print("- full_back")
                print("- defensive_midfielder")
                print("- central_midfielder")
                print("- attacking_midfielder")
                print("- winger")
                print("- striker")
                print("- unknown")

                position_group = input("\nPozisyon grubu (boş bırakırsan all): ")

                if position_group.strip() == "":
                    position_group = "all"

                rapor = pozisyon_agirlik_analiz_sistemi_calistir(
                    islem,
                    None,
                    None,
                    None,
                    position_group
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "60":
            print("\nVeri güven skoru v2")
            print("1 - Tek oyuncu veri güven skoru v2")
            print("2 - Toplu veri güven skoru üret ve kaydet")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = veri_guven_sistemi_v2_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")
                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = veri_guven_sistemi_v2_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "61":
            print("\nSakatlık riski motoru")
            print("1 - Tek oyuncu sakatlık riski raporu")
            print("2 - Toplu sakatlık risk listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                rapor = sakatlik_risk_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = sakatlik_risk_sistemi_calistir(
                    islem,
                    None,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "62":
            print("\nSözleşme, piyasa değeri ve maliyet analiz motoru")
            print("1 - Tek oyuncu sözleşme / piyasa değeri / maliyet raporu")
            print("2 - Toplu maliyet ve değer listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = maliyet_deger_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = maliyet_deger_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "63":
            print("\nKaleci analiz motoru")
            print("1 - Tek oyuncu kaleci analiz raporu")
            print("2 - Toplu kaleci analiz listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = kaleci_analiz_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç kaleci işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = kaleci_analiz_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "64":
            print("\nDefans oyuncusu analiz motoru")
            print("1 - Tek oyuncu defans analiz raporu")
            print("2 - Toplu defans analiz listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = defans_analiz_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = defans_analiz_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "65":
            print("\nOrta saha oyuncusu analiz motoru")
            print("1 - Tek oyuncu orta saha analiz raporu")
            print("2 - Toplu orta saha analiz listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = orta_saha_analiz_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = orta_saha_analiz_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "66":
            print("\nHücum oyuncusu analiz motoru v2")
            print("1 - Tek oyuncu hücum analiz raporu v2")
            print("2 - Toplu hücum analiz listesi v2")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = hucum_analiz_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = hucum_analiz_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "67":
            print("\nGenel scout karar motoru")
            print("1 - Tek oyuncu genel scout karar raporu")
            print("2 - Toplu scout karar listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = scout_karar_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = scout_karar_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "68":
            print("\nTüm pozisyonlar için final futbolcu raporu")
            print("1 - Tek oyuncu final futbolcu raporu")
            print("2 - Toplu final futbolcu rapor listesi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan tüm sezonlar): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = None

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan tüm ligler): ")
                if veri_ligi.strip() == "":
                    veri_ligi = None

                rapor = final_futbolcu_rapor_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi,
                    1000
                )

                print(rapor)

            elif islem == "2":
                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                limit_input = input("Kaç oyuncu işlensin? (boş bırakırsan 1000): ")

                if limit_input.strip() == "":
                    limit = 1000
                else:
                    try:
                        limit = int(limit_input)
                    except:
                        limit = 1000

                rapor = final_futbolcu_rapor_sistemi_calistir(
                    islem,
                    None,
                    veri_sezonu,
                    veri_ligi,
                    limit
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "69":
            print("\nBackend genel futbol zekâ testi")
            print("1 - Backend genel futbol zekâ testi")
            print("2 - Tek oyuncu uçtan uca futbol zekâ testi")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                rapor = futbol_zeka_test_sistemi_calistir(
                    islem
                )

                print(rapor)

            elif islem == "2":
                oyuncu_adi = input("Oyuncu adı: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                rapor = futbol_zeka_test_sistemi_calistir(
                    islem,
                    oyuncu_adi,
                    veri_sezonu,
                    veri_ligi
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        elif secim == "72":
            print("\nAI Koç sohbet motoru")
            print("1 - AI Koç'a soru sor")
            print("2 - Örnek soruları göster")

            islem = input("\nSeçim yapınız: ")

            if islem == "1":
                mesaj = input("Sorunuzu yazın: ")

                veri_sezonu = input("Veri sezonu giriniz (boş bırakırsan 2024/2025): ")
                if veri_sezonu.strip() == "":
                    veri_sezonu = "2024/2025"

                veri_ligi = input("Veri ligi giriniz (boş bırakırsan EPL): ")
                if veri_ligi.strip() == "":
                    veri_ligi = "EPL"

                rapor = ai_koc_sohbet_sistemi_calistir(
                    islem,
                    mesaj,
                    None,
                    veri_sezonu,
                    veri_ligi
                )

                print(rapor)

            elif islem == "2":
                rapor = ai_koc_sohbet_sistemi_calistir(
                    islem
                )

                print(rapor)

            else:
                print("Geçersiz seçim.")

        else:
            print("Geçersiz seçim.")


if __name__ == "__main__":
    menu()