# Asistan kör sınav sonucu

Niyet doğru: 15/15

## 1. Şampiyonlar Liginde takımların koşu mesafeleri sıralaması ne

- Beklenen: out_of_scope (kapsam: yok (koşu verisi yok))
- Bulunan: out_of_scope, güven 0.98, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 2. Fenerbahçe kadrosunda stopere evrilebilecek oyuncular.

- Beklenen: out_of_scope (kapsam: yok (kulüp içi mevki dönüşümü aracı yok))
- Bulunan: out_of_scope, güven 0.78, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 3. İspanaya liginde umut vaat eden wonderkidler kimler

- Beklenen: find_players (kapsam: tam)
- Bulunan: find_players, güven 0.99, durum ok, araç find_players
- Parametre: {"competitions": ["ESP1"], "age_max": 21}

**Cevap:**

54 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Adam Boayar: 21, ikinci forvet, Elche CF, 800 bin €
- Carlos Espí: 21, santrfor, Real Madrid, 40,0 mn €
- Hamza Abdelkarim: 18, santrfor, FC Barcelona, 8,0 mn €
- Ali Houary: 21, ikinci forvet, Elche CF, 600 bin €
- Ifeanyi Ndukwe: 18, stoper, Levante UD, 3,0 mn €
- Nacho Pérez: 18, sağ bek, Levante UD, 1,5 mn €
- David Otorbi: 19, sağ kanat, Valencia CF, 3,5 mn €
- Marc Bernal: 19, merkez orta saha, FC Barcelona, 40,0 mn €
- Lucas Noubi: 21, stoper, Deportivo A Coruña, 3,0 mn €
- Iker Córdoba: 20, stoper, Valencia CF, 1,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 4. Barış Alper Yılmaz adlı kanat oyuncusunun bek takibi nasıl.

- Beklenen: player_stats (kapsam: kısmi (savunma istatistikleri var; bek takibi ölçümü yok))
- Bulunan: player_stats, güven 0.98, durum ok, araç player_match_profile
- Parametre: {"player": 3928, "topic": "yuzdelik"}

**Cevap:**

Barış Alper Yılmaz (Süper Lig, 2026/27): Top çalma: 90 dk'da 1,5 (liginde aynı mevkide yüzdelik 85); Pas arası: 90 dk'da 0,3 (liginde aynı mevkide yüzdelik 40); Top kazanma: 90 dk'da 4,0 (liginde aynı mevkide yüzdelik 65); Çalım yeme: 90 dk'da 0,6 (liginde aynı mevkide yüzdelik 50).

**Puan:** işe yarar / kısmen / işe yaramaz

## 5. Beşiktaş takımına karşı rakip takımların ceza sahası içinde topla buluşma sayı ortalamaları.

- Beklenen: team_analysis (kapsam: kısmi (ham veri var; hazır hesap yok))
- Bulunan: team_analysis, güven 0.65, durum ok, araç team_analysis
- Parametre: {"club": 140, "last": 10}

**Cevap:**

Beşiktaş son 10 maçta 6G-1B-3M, 20 attı 12 yedi. Ceza sahasında topla buluşma (verisi olan son 10 maç): rakipleri maç başına 13,5 kez, Beşiktaş 32,9 kez. Oyun yapısı: sol kanat ağırlıklı, önde oynuyor, belirgin oyun kurucu yok.

**Puan:** işe yarar / kısmen / işe yaramaz

## 6. Samsunspor son maçlarda atılan gollerin yüzde kaçı akan oyunda geldi.

- Beklenen: team_analysis (kapsam: tam)
- Bulunan: team_analysis, güven 0.94, durum ok, araç team_analysis
- Parametre: {"club": 146, "last": 10}

**Cevap:**

Samsunspor son 10 maçta 2G-1B-7M, 11 attı 21 yedi. Attığı goller: akan oyun 8 (%73), korner 1 (%9), kontra 1 (%9), penaltı 1 (%9). Yediği goller: akan oyun 10 (%48), kontra 4 (%19), duran top 4 (%19), korner 2 (%10), penaltı 1 (%5). Oyun yapısı: kanatları dengeli, orta blokta, oyunu Elliot Watt kuruyor.

**Puan:** işe yarar / kısmen / işe yaramaz

## 7. Göztepe adlı takım son 10 maçta kaç duran top golü attı.

- Beklenen: team_analysis (kapsam: tam)
- Bulunan: team_analysis, güven 0.97, durum ok, araç team_analysis
- Parametre: {"club": 144, "last": 10}

**Cevap:**

Göztepe son 10 maçta 3G-3B-4M, 19 attı 19 yedi. Attığı goller: akan oyun 6 (%32), penaltı 5 (%26), duran top 3 (%16), kontra 2 (%11), korner 2 (%11), kendi kalesine 1 (%5). Yediği goller: akan oyun 9 (%47), penaltı 3 (%16), kontra 3 (%16), duran top 2 (%11), korner 2 (%11). Oyun yapısı: sol kanat ağırlıklı, önde oynuyor, belirgin oyun kurucu yok.

**Puan:** işe yarar / kısmen / işe yaramaz

## 8. Kenan Yıldız oyuncuya karşı alınabilecek önlemler nelerdir.,

- Beklenen: tactical_advice (kapsam: kısmi (oyuncu verisi var; oyuncuya özel öneri kuralı yok))
- Bulunan: tactical_advice, güven 0.71, durum ok, araç player_match_profile
- Parametre: {"player": 2381, "topic": "yuzdelik"}

**Cevap:**

Oyuncuya özel plan kuralım yok; hazırlık için istatistiklerini gösteriyorum. Kenan Yıldız (Serie A, 2026/27): Pas: 90 dk'da 22,2; Son üçte birde pas: 90 dk'da 1,3; Yaratılan şans: 90 dk'da 3,9; Uzun pas: 90 dk'da 0,0. Yüzdelik için en az 450 dakika gerekiyor (şu an 69 dk).

**Puan:** işe yarar / kısmen / işe yaramaz

## 9. Kasımpaşa ligin geri kalanında oyuncu sıkıntısı yaşamamak için kadro genişliği ne olmalı.

- Beklenen: out_of_scope (kapsam: yok (kadro planlama aracı yok))
- Bulunan: out_of_scope, güven 0.57, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 10. Nico Paz futbolcu takıma ne kadar uyum sağlayabilir.

- Beklenen: out_of_scope (kapsam: yok (oyuncu-takım uyumu aracı yok))
- Bulunan: out_of_scope, güven 0.98, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 11. Rafael Leão adlı oyuncunun yerine 20 milyon euro bütçe ile alınabilecek oyuncular

- Beklenen: similar_players (kapsam: tam)
- Bulunan: similar_players, güven 0.96, durum ok, araç similar_players
- Parametre: {"player": 3927, "max_value": 20000000, "cheaper": true}

**Cevap:**

Rafael Leão'ya oyun profili en çok benzeyen oyuncular (20,0 mn € ve altı):

- Serge Gnabry: 31, ikinci forvet, FC Bayern Munich, 18,0 mn €
- Moró Sidibe: 24, santrfor, FC Andorra, 100 bin €
- Yann Sturm: 21, sol kanat, Eintracht Braunschweig, 1,5 mn €
- Valentín Depietri: 26, sol kanat, CA Talleres, 500 bin €
- Dudu: 34, sol kanat, Clube Atlético Mineiro, 800 bin €
- Keito Nakamura: 26, sol kanat, Olympique Lyon, 12,0 mn €
- Samuel Lino: 26, sol kanat, CR Flamengo, 20,0 mn €
- Fernando: 27, santrfor, Red Bull Bragantino, 1,5 mn €
- Alexandros Kyziridis: 26, sol kanat, Corum FK, 3,0 mn €
- Ivan Brnic: 25, sol kanat, Basaksehir FK, 2,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 12. Uğurcan Çakır kalecisinin zayıf noktaları.

- Beklenen: player_stats (kapsam: kısmi (kaleci istatistikleri var; zayıf nokta yorumu yok))
- Bulunan: player_stats, güven 0.93, durum ok, araç player_match_profile
- Parametre: {"player": 3904, "topic": "yuzdelik"}

**Cevap:**

Uğurcan Çakır (Süper Lig, 2026/27), liginde aynı mevkidekilere göre en zayıf olduğu alanlar: Kurtarış: 90 dk'da 2,1 (liginde aynı mevkide yüzdelik 3); Engellenen gol: 90 dk'da -0,1 (liginde aynı mevkide yüzdelik 36); Yenen gol: 90 dk'da 1,2 (liginde aynı mevkide yüzdelik 36).

**Puan:** işe yarar / kısmen / işe yaramaz

## 13. Courtois kalecisinin geçen sezon kaleyi gole kapattığı maç sayısı.

- Beklenen: player_stats (kapsam: kısmi (veri var; doğru sayı 2025 sezonu 32 maçta 13))
- Bulunan: player_stats, güven 0.99, durum ok, araç player_clean_sheets
- Parametre: {"player": 1819}

**Cevap:**

Thibaut Courtois'in gol yemediği maçlar (en az 45 dk oynadığı, takip ettiğimiz maçlar): 2026 sezonu: 9 maçta 2; 2025 sezonu: 32 maçta 13.

**Puan:** işe yarar / kısmen / işe yaramaz

## 14. Arsenal takımının son 10 maçtır xg ortalaması ile oynuyor.

- Beklenen: team_analysis (kapsam: tam)
- Bulunan: team_analysis, güven 0.97, durum ok, araç team_analysis
- Parametre: {"club": 44, "last": 10}

**Cevap:**

Arsenal son 10 maçta 9G-0B-1M, 16 attı 6 yedi. xG verisi olan son 10 maçta maç başına xG 1,77, rakipleri 0,74. Oyun yapısı: sağ kanat ağırlıklı, önde oynuyor, oyunu Declan Rice kuruyor.

**Puan:** işe yarar / kısmen / işe yaramaz

## 15. Okan Buruk isimli teknik direktörün oyuna yaklaşımı ve oyun sistemi ne.

- Beklenen: out_of_scope (kapsam: yok (hoca varlığı yok; hoca adı yalnız takım maçlarında))
- Bulunan: out_of_scope, güven 1.00, durum out_of_scope, araç yok

**Cevap:**

Okan Buruk bir teknik direktör; hocaları henüz analiz edemiyorum. Takımının adını yazarsan son maçlardaki dizilişini ve oyun yapısını gösterebilirim.

**Puan:** işe yarar / kısmen / işe yaramaz
