# Asistan kör sınav sonucu

Niyet doğru: 7/11

## 113. Son maçta 11.8 km koşup RPE (yorgunluk) puanı 9 çıkan oyuncunun sonraki maçta ilk 11 başlama riski ve rotasyon gereksinimi nedir.

- Beklenen: out_of_scope (kapsam: yok (koşu mesafesi ve RPE verisi yok; oyuncu da belirtilmemiş))
- Bulunan: out_of_scope, güven 0.72, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 114. Beklerin sürekli bindirme yaptığı 4-3-3 sistemine karşı kanat oyuncularımızın geriye dönüşlerde aksamaması için nasıl bir savunma kayması yapmalıyız.

- Beklenen: tactical_advice (kapsam: kısmi (dizilişe göre genel bilgi kartı olabilir; bu senaryoya özel kural yok))
- Bulunan: tactical_advice, güven 0.98, durum ok, araç tactics
- Parametre: {"mode": "card", "formation": "4-3-3", "topic": "savunma", "query": "beklerin surekli bindirme yaptigi 4 3 3 sistemine karsi kanat oyuncularimizin geriye donuslerde aksamamasi icin nasil bir savunma oyuncuadi yapmaliyiz", "lang": "tr"}

**Cevap:**

4-3-3'te bekler genişliği sağlar ya da içe kayarak orta sahada sayısal üstünlük yaratır. İki bek aynı anda ileri çıkmamalı: biri çıkarken diğeri üç kişilik savunma hattına katılmalı. (taslak)

**Puan:** işe yarar / kısmen / işe yaramaz

## 115. David Raya kalecisinin ön alanda pres gördüğünde attığı uzun degajların rakip yarı alanda isabetli olma oranı yüzde kaç.

- Beklenen: out_of_scope (kapsam: yok (genel uzun top sayısı var; pres altında ve bölgeye göre yok; dürüst 'en yakın veri' de kabul))
- Bulunan: player_stats, güven 0.66, durum ok, araç player_stats
- Parametre: {"player": 1278}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. David Raya son 1 yılda 50 maça çıktı, 4412 dakika oynadı, 0 gol ve 0 asist yaptı. Bu sezon (2026/2027) 630 dakika.

- reyting: 7,44 / 90 dk (100. dilim)
- kurtarış yüzdesi: %75 (71. dilim)
- önlenen gol: 0,15 / 90 dk (62. dilim)
- beklenen asist (xA): 0,00 / 90 dk (62. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 116. Harry Kane oyuncusunun bu sezon attığı gollerin kaç tanesi takımını skorda öne geçiren kilit gollerdi.

- Beklenen: player_goals (kapsam: kısmi (gol dökümü ve gol sırası var; 'öne geçiren' ölçümü hazır olmayabilir))
- Bulunan: player_stats, güven 0.61, durum ok, araç player_stats
- Parametre: {"player": 2939}

**Cevap:**

Harry Kane son 1 yılda 62 maça çıktı, 4865 dakika oynadı, 63 gol ve 12 asist yaptı. Bu sezon (2026/2027) 445 dakikada 4 gol, 5 asist.

- şut: 5,87 / 90 dk (100. dilim)
- reyting: 8,18 / 90 dk (100. dilim)
- asist: 1,01 / 90 dk (100. dilim)
- gol şansı yaratma: 2,83 / 90 dk (100. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 117. Alt liglerde (TFF 2. Lig / 3. Lig) ikili mücadele kazanma oranı %65'in üzerinde olan genç stoper adayları kimler.

- Beklenen: find_players (kapsam: yok (TFF 2. ve 3. Lig takip edilmiyor; doğru cevap bunu söylemek, başka ligden liste vermek değil))
- Bulunan: find_players, güven 0.96, durum ok, araç find_players
- Parametre: {"sub_positions": ["Centre-Back"], "position": "Defender"}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. 1637 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- João Souza: 19, stoper, CR Flamengo, 800 bin €
- Bart Meijers: 29, stoper, FK Borac Banja Luka, 400 bin €
- Angel Granchov: 34, stoper, Spartak Varna, 50 bin €
- Jair Amador: 37, stoper, SD Eibar, 100 bin €
- Michael Keane: 33, stoper, Everton FC, 3,0 mn €
- Artemijus Tutyškinas: 23, stoper, NK Celje, 800 bin €
- Luke O'Nien: 31, stoper, Sunderland AFC, 700 bin €
- Bedirhan Özyurt: 23, stoper, Alanyaspor, 200 bin €
- Grayson Dettoni: 21, stoper, SV Darmstadt 98, 200 bin €
- Jorge Cuenca: 26, stoper, Fulham FC, 8,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 118. Juventus takımı skorda geriye düştüğünde oyun sistemini nasıl değiştiriyor ve ilk hamle olarak hangi oyuncuları oyuna alıyor.

- Beklenen: team_analysis (kapsam: kısmi (diziliş ve oyuncu değişikliği dakikası var; skora göre davranış ölçümü yok))
- Bulunan: team_analysis, güven 0.88, durum ok, araç team_analysis
- Parametre: {"club": 84, "last": 10}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Juventus son 10 maçta 4G-3B-3M, 13 attı 12 yedi. Teknik direktör: Luciano Spalletti. En çok 4-2-3-1 dizilişini kullandı (6 maç). Öne çıkanlar: Edon Zhegrova, Francisco Conceição, Gleison Bremer. Eksikler: Kamil Grabara, Manuel Locatelli, Khéphren Thuram, Francisco Conceição, Kenan Yıldız. Oyun yapısı: sağ kanat ağırlıklı, önde oynuyor, oyunu Douglas Luiz kuruyor.

**Puan:** işe yarar / kısmen / işe yaramaz

## 119. Asıl sol bek sakatlanırsa mevcut kadrodaki hangi stoper veya ters ayaklı kanat oyuncusu sol bekte daha az defansif zaaf yaratır.

- Beklenen: tactical_advice (kapsam: kısmi (kadro ve diziliş uyumu var; bu senaryoya özel karşılaştırma yok))
- Bulunan: find_players, güven 0.92, durum ok, araç find_players
- Parametre: {"sub_positions": ["Left-Back", "Centre-Back", "Left Winger", "Right Winger"], "position": "Defender"}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. 2321 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- João Souza: 19, stoper, CR Flamengo, 800 bin €
- Bart Meijers: 29, stoper, FK Borac Banja Luka, 400 bin €
- Angel Granchov: 34, stoper, Spartak Varna, 50 bin €
- Sebastián Herrera: 31, sol bek, FK Borac Banja Luka, 350 bin €
- Jair Amador: 37, stoper, SD Eibar, 100 bin €
- Emanuil Nyagolov: 18, sol bek, Cherno More Varna, 50 bin €
- Bandaró: 22, sol bek, Cherno More Varna, 50 bin €
- Tobias Heß: 20, sol bek, 1.FC Nuremberg, 250 bin €
- Michael Keane: 33, stoper, Everton FC, 3,0 mn €
- Artemijus Tutyškinas: 23, stoper, NK Celje, 800 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 120. Rakibin sol taraftan kullandığı kornerlerde ön direğe ve arka direğe kesilen ortaların yüzde dağılımı nedir.

- Beklenen: out_of_scope (kapsam: yok (korner ortası verisi yok; rakip de belirtilmemiş))
- Bulunan: out_of_scope, güven 0.33, durum out_of_scope, araç yok

**Cevap:**

Bu konuda yardımcı olamıyorum; elimde bu veri yok. Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.

**Puan:** işe yarar / kısmen / işe yaramaz

## 121. Erling Haaland ile Viktor Gyökeres santraforlarının ceza sahası içindeki topla buluşma başına ürettikleri xG (beklenen gol) verimliliğini kıyasla.

- Beklenen: compare_players (kapsam: kısmi (xG ve ceza sahası dokunuşu ham veride var; oran hazır yok))
- Bulunan: compare_players, güven 0.58, durum ok, araç compare_players
- Parametre: {"players": [1277, 1301]}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Erling Haaland'ın Viktor Gyökeres'e göre artıları: gol. Eksileri: —.

- Erling Haaland: 26, Manchester City, 220,0 mn €
- Viktor Gyökeres: 28, Arsenal FC, 55,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 122. Bukayo Saka oyuncusunun 3 günde bir maça çıktığı yoğun fikstürlerde sakatlanma riski yüzdesi kaç ve kaçıncı dakikadan sonra fiziksel düşüş başlıyor.

- Beklenen: player_injuries (kapsam: kısmi (genel sakatlık riski var; yoğun fikstüre göre risk ve fiziksel düşüş dakikası yok))
- Bulunan: player_stats, güven 0.75, durum ok, araç player_match_profile
- Parametre: {"player": 1297, "topic": "yuzdelik"}

**Cevap:**

Bukayo Saka (Premier League, 2026/27): Orta: 90 dk'da 1,4 (liginde aynı mevkide yüzdelik 99); Topla buluşma: 90 dk'da 57,5 (liginde aynı mevkide yüzdelik 96); Kazanılan faul: 90 dk'da 3,2 (liginde aynı mevkide yüzdelik 93); Yerden mücadele: 90 dk'da 6,0 (liginde aynı mevkide yüzdelik 90).

**Puan:** işe yarar / kısmen / işe yaramaz

## 123. Hollanda Eredivisie'de 22 yaş altı, maç başı şut pası yüksek ama tahmini piyasa değeri 5 milyon euro altı olan kanat oyuncularını listele.

- Beklenen: find_players (kapsam: yok (Eredivisie takip edilmiyor; doğru cevap bunu söylemek, başka ligden liste vermek değil))
- Bulunan: find_players, güven 0.93, durum ok, araç find_players
- Parametre: {"sub_positions": ["Left Winger", "Right Winger"], "position": "Attack", "max_value": 5000000, "age_max": 21}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. 190 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Reigan Heskey: 18, sol kanat, 1.FC Köln, 2,0 mn €
- Raif Adam: 21, sağ kanat, SV 07 Elversberg, 500 bin €
- Jocelin Ta Bi: 21, sağ kanat, Sunderland AFC, 2,5 mn €
- Paul Hennrich: 21, sağ kanat, 1.FC Heidenheim 1846, 1,2 mn €
- Enzo Taborda: 21, sağ kanat, CA Barracas Central, 100 bin €
- Deniz Zeitler: 19, sol kanat, SC Paderborn 07, 4,0 mn €
- Soriba Diaoune: 19, sol kanat, LOSC Lille, 4,0 mn €
- Harouna Djibirin: 20, sağ kanat, Angers SCO, 1,5 mn €
- Farid Alfa-Ruprecht: 20, sağ kanat, Hertha BSC, 3,0 mn €
- Ibrahim Kanaté: 20, sol kanat, 1.FC Kaiserslautern, 1,5 mn €

**Puan:** işe yarar / kısmen / işe yaramaz
