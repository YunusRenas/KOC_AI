# ============================================================
# KOÇ AI - AKILLI MENÜ REHBERİ
# ============================================================


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def ana_menu_kategorileri_olustur():
    return """
========================================
      KOÇ AI ANA MENÜ KATEGORİLERİ
========================================

1. Oyuncu Bulma ve Oyuncu Analizi
   35 - Oyuncu arama ve veri özeti
   20 - xG/xA performans analizi
   21 - Profesyonel oyuncu performans raporu
   24 - İki oyuncuyu karşılaştır
   47 - Oyuncu karar merkezi
   48 - Oyuncu karar merkezi raporu oluştur ve kaydet

2. Takım Analizi
   37 - Takım kadro ve veri özeti
   38 - Takım ihtiyaç analizi

3. Transfer Adayı Bulma
   27 - Transfer kısa liste oluştur
   36 - Son kısa listeden aday seçip transfer raporu oluştur
   39 - Takım ihtiyacına göre otomatik kısa liste oluştur
   40 - Otomatik en iyi transfer adayını raporla
   41 - Otomatik ilk adayları detaylı incele

4. Transfer Raporları
   17 - Transfer uygunluk raporu
   22 - Son transfer raporlarını listele
   23 - Son transfer raporunu görüntüle
   30 - Kayıtlı transfer raporu seçerek görüntüle

5. Karşılaştırma Raporları
   24 - İki oyuncuyu karşılaştır
   25 - Son oyuncu karşılaştırmalarını listele
   26 - Son oyuncu karşılaştırmasını görüntüle
   31 - Kayıtlı oyuncu karşılaştırması seçerek görüntüle

6. Kısa Liste Raporları
   27 - Transfer kısa liste oluştur
   28 - Son kısa listeleri listele
   29 - Son kısa liste raporunu görüntüle
   32 - Kayıtlı kısa liste raporu seçerek görüntüle

7. Otomatik Aday İnceleme Raporları
   41 - Otomatik ilk adayları detaylı incele
   42 - Otomatik aday inceleme raporlarını listele
   43 - Son otomatik aday inceleme raporunu görüntüle
   44 - Kayıtlı otomatik aday inceleme raporu seçerek görüntüle

8. Oyuncu Karar Merkezi Raporları
   47 - Oyuncu karar merkezi
   48 - Oyuncu karar merkezi raporu oluştur ve kaydet
   49 - Oyuncu karar merkezi raporlarını listele
   50 - Son oyuncu karar merkezi raporunu görüntüle
   51 - Kayıtlı oyuncu karar merkezi raporu seçerek görüntüle

9. Arşiv ve Sistem Bakımı
   45 - Tüm arşiv raporlarında ara
   46 - Arşivde ara ve seçilen raporu aç
   52 - Arşiv kontrol paneli
   53 - Gelişmiş arşiv bakım ve tüm indexleri onar
   54 - Sistem genel test ve modül kontrolü
"""


def kullanici_hedefleri_menusu_olustur():
    return """
========================================
      NE YAPMAK İSTİYORSUN?
========================================

1 - Bir oyuncuyu bulmak ve verisini görmek istiyorum
2 - Bir oyuncu için transfer raporu oluşturmak istiyorum
3 - İki oyuncuyu karşılaştırmak istiyorum
4 - Bir takımın kadrosunu ve ihtiyacını analiz etmek istiyorum
5 - Bir takım için otomatik transfer adayı bulmak istiyorum
6 - İlk 3/5 transfer adayını detaylı incelemek istiyorum
7 - Arşivde eski rapor aramak istiyorum
8 - Bir oyuncu hakkında geçmiş raporlardan genel karar çıkarmak istiyorum
9 - Sistemin sağlıklı çalışıp çalışmadığını kontrol etmek istiyorum
10 - Projenin genel akışını görmek istiyorum
"""


def hedefe_gore_akis_getir(secim):
    secim = safe_text(secim, "")

    if secim == "1":
        return """
========================================
      AKIŞ: OYUNCU BULMA VE VERİ KONTROLÜ
========================================

Amaç:
Bir oyuncunun veritabanında olup olmadığını görmek,
tam adını bulmak ve temel istatistiklerini kontrol etmek.

Önerilen sıra:

1. Menü 35
   Oyuncu arama ve veri özeti

Örnek:
35
Oyuncu adı: salah
Sezon: boş bırak
Lig: boş bırak
Sonuç: 10

Sonra:
- Transfer raporu için 17
- Karşılaştırma için 24
- Karar merkezi için 47 veya 48

En önemli not:
17 veya 24 kullanmadan önce oyuncunun tam adını 35 ile bulmak hata ihtimalini azaltır.
"""

    if secim == "2":
        return """
========================================
      AKIŞ: TRANSFER RAPORU OLUŞTURMA
========================================

Amaç:
Bir oyuncunun belirli bir takım ve taktik için uygun olup olmadığını analiz etmek.

Önerilen sıra:

1. Menü 35
   Oyuncunun tam adını bul.

2. Menü 37
   Hedef takımın kadrosunu gör.

3. Menü 38
   Hedef takımın ihtiyacını analiz et.

4. Menü 17
   Transfer uygunluk raporu oluştur.

5. Menü 22 veya 30
   Kaydedilen transfer raporlarını listele veya seçerek aç.

Pratik kısa yol:
Oyuncu adı zaten biliniyorsa doğrudan 17 kullanılabilir.

Daha otomatik yol:
40 - Otomatik en iyi transfer adayını raporla
"""

    if secim == "3":
        return """
========================================
      AKIŞ: İKİ OYUNCUYU KARŞILAŞTIRMA
========================================

Amaç:
İki oyuncuyu gol, asist, xG, xA, 90 dakika verileri ve skor katkısı üzerinden karşılaştırmak.

Önerilen sıra:

1. Menü 35
   İlk oyuncunun tam adını bul.

2. Menü 35
   İkinci oyuncunun tam adını bul.

3. Menü 24
   İki oyuncuyu karşılaştır.

4. Menü 25 / 26 / 31
   Karşılaştırma raporlarını listele, son raporu aç veya seçerek görüntüle.

Örnek:
24
1. oyuncu: Mohamed Salah
2. oyuncu: Erling Haaland
Sezon: 2024/2025
Lig: EPL
"""

    if secim == "4":
        return """
========================================
      AKIŞ: TAKIM KADRO VE İHTİYAÇ ANALİZİ
========================================

Amaç:
Bir takımın mevcut kadrosunu görmek ve transferde hangi profile ihtiyacı olduğunu anlamak.

Önerilen sıra:

1. Menü 37
   Takım kadro ve veri özeti.

2. Menü 38
   Takım ihtiyaç analizi.

3. Menü 27 veya 39
   İhtiyaca göre kısa liste oluştur.

Örnek:
37
Takım: liverpool
Sezon: 2024/2025
Lig: EPL

Sonra:
38
Takım: liverpool
Minimum dakika: 700

38 sana şunu söyler:
- attacker mı lazım?
- creator mı lazım?
- winger mı lazım?
- balanced mı lazım?
"""

    if secim == "5":
        return """
========================================
      AKIŞ: TAKIM İÇİN OTOMATİK TRANSFER ADAYI BULMA
========================================

Amaç:
Takım ihtiyacını otomatik analiz edip uygun transfer adaylarını bulmak.

Önerilen sıra:

1. Menü 39
   Takım ihtiyacına göre otomatik kısa liste oluştur.

2. Menü 36
   Kısa listeden aday seçip transfer raporu oluştur.

Daha otomatik yol:

1. Menü 40
   Sistem en iyi adayı otomatik seçer ve transfer raporu üretir.

Örnek:
40
Hedef takım: liverpool
Taktik: gegenpress
Sezon: 2024/2025
Lig: EPL
Minimum dakika: 700
Aday sayısı: 10

Bu menü tek başına:
- ihtiyaç analizi yapar
- rol seçer
- kısa liste oluşturur
- en iyi adayı seçer
- transfer raporu üretir
"""

    if secim == "6":
        return """
========================================
      AKIŞ: İLK ADAYLARI DETAYLI İNCELEME
========================================

Amaç:
Tek aday yerine ilk 3 veya 5 transfer adayını birlikte detaylı incelemek.

Önerilen menü:

41 - Otomatik ilk adayları detaylı incele

Örnek:
41
Hedef takım: liverpool
Taktik: gegenpress
Sezon: 2024/2025
Lig: EPL
Minimum dakika: 700
Kısa liste havuzu: 10
Detaylı incelenecek aday: 3

Sonrasında:
42 - Aday inceleme raporlarını listele
43 - Son aday inceleme raporunu aç
44 - Kayıtlı aday inceleme raporu seçerek görüntüle
"""

    if secim == "7":
        return """
========================================
      AKIŞ: ARŞİVDE RAPOR ARAMA
========================================

Amaç:
Daha önce oluşturulan tüm raporların içinde arama yapmak.

Önerilen menüler:

45 - Tüm arşiv raporlarında ara
46 - Arşivde ara ve seçilen raporu aç

45 sadece sonuçları listeler.
46 ise arama sonucundan raporu direkt açtırır.

Örnek:
46
Arama: salah
Rapor tipi: hepsi
Sonuç sayısı: 10
Sonra rapor numarasını seç.

Rapor tipi seçenekleri:
- hepsi
- transfer
- comparison
- shortlist
- auto_review
- player_decision
"""

    if secim == "8":
        return """
========================================
      AKIŞ: OYUNCU KARAR MERKEZİ
========================================

Amaç:
Bir oyuncu hakkında geçmiş tüm raporlardan genel karar çıkarmak.

Önerilen sıra:

1. Menü 47
   Oyuncu karar merkezini ekrana basar.

2. Menü 48
   Oyuncu karar merkezi raporu oluşturur ve kaydeder.

3. Menü 49 / 50 / 51
   Kaydedilen oyuncu karar raporlarını yönetir.

Örnek:
48
Oyuncu adı: salah
Arşiv sonucu: 20

Bu sistem şunlara bakar:
- Transfer raporları
- Karşılaştırmalar
- Kısa listeler
- Otomatik aday incelemeleri
- Daha önceki oyuncu karar raporları

Sonuç:
Güçlü aday / izlenebilir aday / riskli aday gibi genel karar verir.
"""

    if secim == "9":
        return """
========================================
      AKIŞ: SİSTEM SAĞLIK VE BAKIM KONTROLÜ
========================================

Amaç:
Projenin bozulup bozulmadığını, dosyaların ve modüllerin çalışıp çalışmadığını kontrol etmek.

Önerilen sıra:

1. Menü 54
   Sistem genel test ve modül kontrolü.

2. Menü 52
   Arşiv kontrol paneli.

3. Menü 53
   Gelişmiş arşiv bakım ve tüm indexleri onar.

4. Tekrar Menü 52
   Onarım sonrası arşivi kontrol et.

Hata varsa:
- 54 çıktısındaki ❌ satırlarını kontrol et.
- Eksik dosya, import hatası veya veritabanı bağlantısı olabilir.

Uyarı varsa:
- Her uyarı kritik değildir.
- Bazı rapor klasörleri henüz rapor üretilmediği için boş olabilir.
"""

    if secim == "10":
        return """
========================================
      KOÇ AI GENEL PROJE AKIŞI
========================================

Projenin ideal kullanım zinciri:

1. Veri kontrolü
   54 - Sistem genel test
   35 - Oyuncu arama
   37 - Takım kadro özeti

2. Takım ihtiyacı
   38 - Takım ihtiyaç analizi

3. Aday bulma
   39 - Otomatik kısa liste
   40 - En iyi adayı raporla
   41 - İlk adayları detaylı incele

4. Oyuncu analizi
   17 - Transfer uygunluk raporu
   24 - Oyuncu karşılaştırma
   21 - Profesyonel oyuncu performans raporu

5. Arşivleme
   22 / 25 / 28 / 42 / 49
   Raporları listeleme

6. Arama
   45 - Tüm arşivde ara
   46 - Arayıp seçilen raporu aç

7. Karar merkezi
   47 - Oyuncu karar merkezi
   48 - Kaydetmeli karar merkezi

8. Bakım
   52 - Arşiv kontrol paneli
   53 - Gelişmiş arşiv bakım
   54 - Sistem genel test

Bu yapı artık projeyi bir transfer analiz motoru gibi kullanmanı sağlar.
"""

    return """
Geçersiz seçim.

Lütfen 1 ile 10 arasında bir seçim yap.
"""


def menu_rehberi_raporu_olustur(secim=None):
    rapor = """
========================================
      KOÇ AI AKILLI MENÜ REHBERİ
========================================

Bu rehber, hangi durumda hangi menüyü kullanman gerektiğini gösterir.
Proje büyüdüğü için bu ekran pratik kullanım kılavuzu gibi çalışır.
"""

    rapor += kullanici_hedefleri_menusu_olustur()

    if secim is not None and str(secim).strip() != "":
        rapor += hedefe_gore_akis_getir(secim)
    else:
        rapor += ana_menu_kategorileri_olustur()

    rapor += """

========================================
      KISA ÖNERİ
========================================

Yeni analiz yapacaksan:
35 → 37 → 38 → 39/40/41

Arşivde bir şeyi bulacaksan:
45 veya 46

Oyuncu hakkında genel karar istiyorsan:
48

Sistem sağlam mı diye bakacaksan:
54 → 52 → 53
"""

    return rapor