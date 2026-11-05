# Asistan kör sınav sonucu

Niyet doğru: 10/16

## 16. Beşiktaş takımının sol bekinin kademe hatalarından en çok hangi maçlarda gol yediklerini çıkar.

- Beklenen: out_of_scope (kapsam: yok (kademe hatası verisi yok))
- Bulunan: team_analysis, güven 0.85, durum ok, araç team_analysis
- Parametre: {"club": 140, "last": 10}

**Cevap:**

Beşiktaş son 10 maçta 6G-1B-3M, 20 attı 12 yedi. Teknik direktör: Vincenzo Italiano. En çok 4-1-4-1 dizilişini kullandı (9 maç). Öne çıkanlar: Dušan Vlahović, Orkun Kökcü, Václav Cerny. Eksikler: Fabio Miretti, Milot Rashica. Oyun yapısı: sol kanat ağırlıklı, önde oynuyor, belirgin oyun kurucu yok.

**Puan:** işe yarar / kısmen / işe yaramaz

## 17. Balkan liglerinde oynayan, sözleşmesi sezon sonu bitecek 24 yaş altı potansiyelli kanat oyuncuları kimler.

- Beklenen: find_players (kapsam: tam)
- Bulunan: find_players, güven 0.99, durum ok, araç find_players
- Parametre: {"age_max": 23, "position": "Attack", "regions": ["balkans"]}

**Cevap:**

106 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Daniel Adjessa: 23, santrfor, KF Egnatia, 350 bin €
- Carlos Meotti: 21, sağ kanat, Botev Plovdiv, 250 bin €
- Loizos Loizou: 23, sağ kanat, Red Star Belgrade, 2,0 mn €
- Shola Shoretire: 22, sağ kanat, PAOK Thessaloniki, 2,0 mn €
- Anestis Mythou: 19, santrfor, PAOK Thessaloniki, 2,5 mn €
- Yaya Dukuly: 23, sağ kanat, NK Celje, 600 bin €
- Kaheim Dixon: 22, sağ kanat, FK Novi Pazar, 100 bin €
- Dimitrije Saric: 18, sağ kanat, Red Star Belgrade, 750 bin €
- Jelani Dumas: 21, santrfor, CFR Cluj, 400 bin €
- David Popa: 19, sağ kanat, FCSB, 150 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 18. Orkun Kökçü oyuncusunun kilit paslarının kaç tanesi ceza sahası dışından çekilen şutla sonuçlandı.

- Beklenen: out_of_scope (kapsam: yok (kilit pas ile şut eşleşmesi yok))
- Bulunan: player_stats, güven 0.85, durum ok, araç player_stats
- Parametre: {"player": 3952}

**Cevap:**

Orkun Kökçü son 1 yılda 50 maça çıktı, 3737 dakika oynadı, 16 gol ve 13 asist yaptı. Bu sezon (2026/2027) 585 dakikada 2 gol, 2 asist.

- gol şansı yaratma: 2,92 / 90 dk (87. dilim)
- şut: 3,38 / 90 dk (88. dilim)
- beklenen gol (xG): 0,32 / 90 dk (79. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 19. Dušan Vlahović oyuncusunun arka adale sakatlığı tekrarlama riski nedir ve son 2 sezondaki recovery süreleri ne kadar.

- Beklenen: player_injuries (kapsam: kısmi (geçmiş ve genel risk var; türe özel tekrar riski yok))
- Bulunan: player_stats, güven 0.57, durum ok, araç player_stats
- Parametre: {"player": 3962}

**Cevap:**

Dušan Vlahović son 1 yılda 18 maça çıktı, 1116 dakika oynadı, 10 gol ve 1 asist yaptı. Bu sezon (2026/2027) 369 dakikada 6 gol, 0 asist. İstediğin istatistik bu ligde kaydedilmiyor.

**Puan:** işe yarar / kısmen / işe yaramaz

## 20. Declan Rice oyuncusu ile Mattéo Guendouzi oyuncusunun 90 dakika başına düşen 3. bölgede top kazanma sayılarını kıyasla.

- Beklenen: compare_players (kapsam: kısmi (genel top kazanma var; bölgeye göre yok))
- Bulunan: compare_players, güven 0.50, durum ok, araç compare_players
- Parametre: {"players": [1291, 3984]}

**Cevap:**

Declan Rice'nin Mattéo Guendouzi'ye göre artıları: ikili mücadele başarısı, pas arası, başarılı çalım, isabetli pas. Eksileri: beklenen gol (xG). Farklı liglerde oynuyorlar; lig gücü farkını hesaba kat.

- Declan Rice: 27, Arsenal FC, 120,0 mn €
- Mattéo Guendouzi: 27, Fenerbahce, 27,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 21. Rakibin kornerlerde ön direkte yaptığı kafa vuruşlarını engellemek için nasıl bir eşleşme ve duran top savunması yapmalıyız.

- Beklenen: tactical_advice (kapsam: kısmi (duran top kuralları var; ön direk ayrımı yok))
- Bulunan: tactical_advice, güven 0.99, durum ok, araç tactics
- Parametre: {"mode": "opponent", "club": "next", "own": 141, "topic": "duran_top", "lang": "tr"}

**Cevap:**

Çorum FK'a karşı öne çıkan 1 öneri:

- Korner kazanmaya oyna (taslak): Kanatlardan çizgiye in ve korner kazan; kornerlerde ön direğe koşu, arka direğe uzun top ve ceza yayına kısa korner varyasyonlarını hazırla. Neden: Çorum FK yediği gollerin %20'si kornerden geldi. (15 gole dayanıyor, sağlam veri)

**Puan:** işe yarar / kısmen / işe yaramaz

## 22. Trabzonspor takımının evinde ve deplasmanda ürettiği xG (beklenen gol) farkı nedir ve deplasmanda nerede tıkanıyorlar.

- Beklenen: team_analysis (kapsam: kısmi (ham xG var; ev-deplasman hesabı ve tıkanma yorumu yok))
- Bulunan: team_analysis, güven 0.90, durum ok, araç team_analysis
- Parametre: {"club": 142, "last": 10}

**Cevap:**

Trabzonspor son 10 maçta 6G-1B-3M, 22 attı 11 yedi. xG verisi olan son 10 maçta maç başına xG 1,83, rakipleri 1,62. Oyun yapısı: kanatları dengeli, orta blokta, belirgin oyun kurucu yok.

**Puan:** işe yarar / kısmen / işe yaramaz

## 23. Oğuz Aydın oyuncusunun bu sezon son 20 dakikada yedekten girdiği maçlarda skora doğrudan katkısı kaç.

- Beklenen: player_stats (kapsam: kısmi (ham veri var; hazır hesap yok))
- Bulunan: player_stats, güven 0.99, durum ok, araç player_stats
- Parametre: {"player": 3989}

**Cevap:**

Oğuz Aydın son 1 yılda 52 maça çıktı, 2260 dakika oynadı, 3 gol ve 8 asist yaptı. Bu sezon (2026/2027) 540 dakikada 2 gol, 4 asist.

- asist: 0,67 / 90 dk (95. dilim)
- beklenen asist (xA): 0,31 / 90 dk (93. dilim)
- hava topu başarısı: %67 (89. dilim)
- pas arası: 1,00 / 90 dk (88. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 24. Elimizdeki kadroda sağ bekte stoper orijinli birini oynatırsak hücum genişliğimiz ve geçiş savunmamız nasıl etkilenir.

- Beklenen: tactical_advice (kapsam: kısmi (genel taktik önerisi; bu senaryonun etki hesabı yok))
- Bulunan: tactical_advice, güven 0.76, durum ok, araç tactics
- Parametre: {"mode": "lineup", "own": 141, "club": null, "lang": "tr"}

**Cevap:**

Kadrona en uygun diziliş 4-2-3-1 (uyum %68); ardından 4-3-3 (%65), 3-5-2 (%63). 4-2-3-1 için zayıf yuva: SĞK (Kerem Aktürkoğlu). Öneri istatistiklere ve pozisyonlara dayanır; antrenman formu, oyuncular arası uyum ve moral bu verinin dışında.

- 4-2-3-1: KL Mert Günok, SĞB Mert Müldür, STP1 Milan Škriniar, STP2 Yiğit Efe Demir, SLB Levent Mercan, ÖL N'Golo Kanté, MO Mattéo Guendouzi, SĞK Kerem Aktürkoğlu, ON İrfan Can Kahveci, SLK Oğuz Aydın, SF Vedat Muriqi
- 4-3-3: KL Mert Günok, SĞB Mert Müldür, STP1 Milan Škriniar, STP2 Yiğit Efe Demir, SLB Archie Brown, ÖL N'Golo Kanté, MO1 Mattéo Guendouzi, MO2 İrfan Can Kahveci, SĞK Kerem Aktürkoğlu, SF Vedat Muriqi, SLK Oğuz Aydın
- 3-5-2: KL Mert Günok, STP1 Yiğit Efe Demir, STP2 Archie Brown, STP3 Milan Škriniar, SĞKB Nélson Semedo, MO1 Mattéo Guendouzi, ÖL N'Golo Kanté, MO2 İrfan Can Kahveci, SLKB Levent Mercan, FV1 Vedat Muriqi, FV2 Romelu Lukaku

**Puan:** işe yarar / kısmen / işe yaramaz

## 25. Rakip takım geriden oyun kurarken stoperlerin attığı uzun topların isabet yüzdesi kaç.

- Beklenen: team_analysis (kapsam: kısmi (uzun top verisi var; oyun kurma anına göre yok; rakip belirtilmemiş))
- Bulunan: team_analysis, güven 0.71, durum need_entity, araç yok

**Cevap:**

Hangi takımı kastettiğini anlayamadım; adını yazar mısın?

**Puan:** işe yarar / kısmen / işe yaramaz

## 26. Süper Lig seviyesine uygun, geçiş oyununa yatkın ve bonservis maaliyeti düşük santrafor profilleri öner.

- Beklenen: find_players (kapsam: kısmi (mevki ve fiyat filtresi var; geçiş oyunu ölçümü yok))
- Bulunan: find_players, güven 0.99, durum ok, araç find_players
- Parametre: {"competitions": ["TUR1"]}

**Cevap:**

370 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Mert Günok: 37, kaleci, Fenerbahce, 300 bin €
- Rhaldney: 27, merkez orta saha, Göztepe, 1,0 mn €
- Ibrahim Diabate: 26, santrfor, Erzurumspor FK, 1,5 mn €
- Emre Demir: 22, on numara, Alanyaspor, 500 bin €
- Erkan Anapa: 28, kaleci, Erzurumspor FK, 50 bin €
- Kartal Yılmaz: 26, ön libero, Beşiktaş JK, 2,0 mn €
- Allan Godói: 33, stoper, Göztepe, 100 bin €
- Berat Luş: 19, sol kanat, Galatasaray, 1,0 mn €
- Enis Bardhi: 31, on numara, Konyaspor, 1,5 mn €
- Andreas Gianniotis: 33, kaleci, Kasimpasa, 200 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 27. Lucas Torreira oyuncusunun baskı altında yapılan paslarda (passes under pressure) kayıp yaşama oranı nedir.

- Beklenen: out_of_scope (kapsam: yok (baskı altında pas verisi yok))
- Bulunan: player_stats, güven 0.85, durum ok, araç player_stats
- Parametre: {"player": 3920}

**Cevap:**

Lucas Torreira son 1 yılda 50 maça çıktı, 3569 dakika oynadı, 4 gol ve 4 asist yaptı. Bu sezon (2026/2027) 567 dakikada 1 gol, 2 asist.

- isabetli pas: 50,32 / 90 dk (81. dilim)
- pas isabeti: %91 (82. dilim)
- hatlar arası (hat kıran) pas: 7,46 / 90 dk (84. dilim)
- isabetli uzun top: 3,49 / 90 dk (67. dilim)
- gol şansı yaratma: 1,11 / 90 dk (63. dilim)
- beklenen asist (xA): 0,10 / 90 dk (65. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 28. Maçın 60. dakikasından sonra takımdaki efor düşüşünü engellemek için ilk hangi iki mevkiye hamle yapmalıyım.

- Beklenen: tactical_advice (kapsam: kısmi (genel öneri; efor verisi yok))
- Bulunan: tactical_advice, güven 0.69, durum ok, araç tactics
- Parametre: {"mode": "opponent", "club": 211, "own": 141, "topic": null, "lang": "tr"}

**Cevap:**

West Ham United'e karşı öne çıkan 4 öneri:

- Rakip önde oynuyor (taslak): Savunma arkasına uzun top ve hızlı forvetle derinlik koşusu kullan; ilk baskıyı bir iki pasla kırınca önünde geniş alan olacak. Neden: Son maçlarda dokunuşlarının %29'u hücum üçte birinde, %28'i kendi üçte birinde. (10 maça dayanıyor, sağlam veri)
- Orta sahayı kalabalık tut (taslak): Rakip topu bizden çok tutacak ve favori: orta sahada beş oyuncuyla pas yollarını kapat, kontralarda tek forvete hızlı kanatlarla destek ver. Neden: West Ham United ortalama %56 topa sahip oluyor; kazanma olasılığımız %37. (10 maça dayanıyor, sağlam veri)
- Ceza sahasında birebire gir (taslak): Ceza sahası içinde birebire girmekten çekinme; rakip savunması ceza sahasında faul yapmaya yatkın. Penaltıcını önceden belirle. Neden: West Ham United yediği gollerin %18'i penaltıdan geldi. (11 gole dayanıyor, orta güven)
- Serbest vuruş ve taç organizasyonları (taslak): Serbest vuruş ve uzun taç organizasyonlarını çalış: rakip bu durumlarda organize değil. Neden: West Ham United yediği gollerin %18'i korner dışı duran toplardan geldi. (11 gole dayanıyor, orta güven)

**Puan:** işe yarar / kısmen / işe yaramaz

## 29. TFF 1. Lig'de en çok kilit pas atan ve dikine oyun oynayan 21 yaş altı oyuncular kimler

- Beklenen: find_players (kapsam: kısmi (lig ve yaş filtresi var; kilit pasa göre sıralama yok))
- Bulunan: find_players, güven 0.98, durum ok, araç find_players
- Parametre: {"competitions": ["TUR2"], "age_max": 20}

**Cevap:**

Bu ölçütlere uyan aktif oyuncu bulamadım.

**Puan:** işe yarar / kısmen / işe yaramaz

## 30. Rakip topu kaybettiği an ilk 5 saniyede şok pres mi yapıyor yoksa 2. bölgeye mi çekiliyor

- Beklenen: out_of_scope (kapsam: yok (top kaybı sonrası pres verisi yok))
- Bulunan: team_analysis, güven 0.74, durum need_entity, araç yok

**Cevap:**

Hangi takımı kastettiğini anlayamadım; adını yazar mısın?

**Puan:** işe yarar / kısmen / işe yaramaz

## 31. Maç sonrası yorgunluk puanı (RPE) 8 ve üzeri çıkan oyuncular için 3 günlük mikro toparlanma (recovery) antrenmanı çıkar.

- Beklenen: out_of_scope (kapsam: yok (RPE verisi ve antrenman planlama yok))
- Bulunan: find_players, güven 0.68, durum ok, araç find_players

**Cevap:**

8560 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Ryan McAidoo: 18, sağ kanat, Manchester City, 8,0 mn €
- Fábio Carvalho: 24, on numara, Brentford FC, 8,0 mn €
- Shea Lacey: 19, sağ kanat, Manchester United, 12,0 mn €
- Adam Boayar: 21, ikinci forvet, Elche CF, 800 bin €
- Reigan Heskey: 18, sol kanat, 1.FC Köln, 2,0 mn €
- Iaia Manco Danfa: 19, santrfor, Borussia Mönchengladbach, 250 bin €
- Luka Duric: 23, merkez orta saha, SC Paderborn 07, 800 bin €
- Manu Bueno: 22, merkez orta saha, Sevilla FC, 1,5 mn €
- Raif Adam: 21, sağ kanat, SV 07 Elversberg, 500 bin €
- Zavier Gozo: 19, sağ kanat, Crystal Palace, 12,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz
