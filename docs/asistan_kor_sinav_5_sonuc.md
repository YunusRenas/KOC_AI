# Asistan kör sınav sonucu

Niyet doğru: 10/13

## 201. Portekiz liginde 22 yaş altı bonservisi elinde olan sağ bekleri sırala.

- Beklenen: find_players (kapsam: yok (Portekiz ligi takip edilmiyor; doğru cevap bunu söylemek, liste vermemek))
- Bulunan: find_players, güven 0.99, durum untracked_league, araç yok

**Cevap:**

Portekiz ligi takip ettiğimiz ligler arasında değil, bu yüzden oradan liste veremem. Takip ettiklerim: büyük 5 lig, Süper Lig ve TFF 1. Lig, Avrupa 2. ligleri, Balkan ligleri ve Güney Amerika.

**Puan:** işe yarar / kısmen / işe yaramaz

## 202. Mevcut kadromuzdaki oyunculardan hangisini ön liberoya çeksek savunma direncimiz ve geçiş savunmamız artar?

- Beklenen: tactical_advice (kapsam: kısmi (kadro ve diziliş uyumu var; bu değişikliğin etki hesabı yok))
- Bulunan: tactical_advice, güven 0.53, durum ok, araç tactics
- Parametre: {"mode": "lineup", "own": 141, "club": null, "lang": "tr"}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Kadrona en uygun diziliş 4-2-3-1 (uyum %68); ardından 4-3-3 (%65), 3-5-2 (%63). 4-2-3-1 için zayıf yuva: SĞK (Kerem Aktürkoğlu). Öneri istatistiklere ve pozisyonlara dayanır; antrenman formu, oyuncular arası uyum ve moral bu verinin dışında.

- 4-2-3-1: KL Mert Günok, SĞB Mert Müldür, STP1 Milan Škriniar, STP2 Yiğit Efe Demir, SLB Levent Mercan, ÖL N'Golo Kanté, MO Mattéo Guendouzi, SĞK Kerem Aktürkoğlu, ON İrfan Can Kahveci, SLK Oğuz Aydın, SF Vedat Muriqi
- 4-3-3: KL Mert Günok, SĞB Mert Müldür, STP1 Milan Škriniar, STP2 Yiğit Efe Demir, SLB Archie Brown, ÖL N'Golo Kanté, MO1 Mattéo Guendouzi, MO2 İrfan Can Kahveci, SĞK Kerem Aktürkoğlu, SF Vedat Muriqi, SLK Oğuz Aydın
- 3-5-2: KL Mert Günok, STP1 Yiğit Efe Demir, STP2 Archie Brown, STP3 Milan Škriniar, SĞKB Nélson Semedo, MO1 Mattéo Guendouzi, ÖL N'Golo Kanté, MO2 İrfan Can Kahveci, SLKB Levent Mercan, FV1 Vedat Muriqi, FV2 Romelu Lukaku

**Puan:** işe yarar / kısmen / işe yaramaz

## 203. Haaland bu sezon Manchester City'de kaç maçta skoru kilitleyen veya galibiyeti getiren golü attı?

- Beklenen: player_goals (kapsam: kısmi (galibiyet golü var; 'skoru kilitleyen' tanımı yok))
- Bulunan: player_stats, güven 0.74, durum ok, araç player_stats
- Parametre: {"player": 1277}

**Cevap:**

Erling Haaland son 1 yılda 61 maça çıktı, 4912 dakika oynadı, 46 gol ve 8 asist yaptı. Bu sezon (2026/2027) 620 dakikada 8 gol, 0 asist.

- gol: 1,16 / 90 dk (100. dilim)
- şut: 3,92 / 90 dk (100. dilim)
- reyting: 8,08 / 90 dk (100. dilim)
- beklenen gol (xG): 0,83 / 90 dk (94. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 204. Salih Özcan haftada 3 maçlık yoğun maç takviminde sakatlık riski taşıyor mu, son sakatlık geçmişi nasıl?

- Beklenen: player_injuries (kapsam: kısmi (geçmiş ve genel risk var; yoğun takvime göre risk yok))
- Bulunan: player_injuries, güven 0.99, durum ok, araç player_injuries
- Parametre: {"player": 3950}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Salih Özcan son 3 yılda 4 kez sakatlandı; toplam 56 gün ve 9 maç kaçırdı. Önümüzdeki 12 ayda sakatlanma olasılığı %55 (aynı pozisyondakilerin 64. diliminde).

- 13 Aralık 2025: Aşil tendonu: 6 gün, 1 maç
- 4 Haziran 2025: Diz: 42 gün, 7 maç
- 8 Şubat 2024: Hastalık: 5 gün, 1 maç
- 1 Aralık 2023: Hastalık: 3 gün, 0 maç
- 16 Mart 2023: Hastalık: 5 gün, 1 maç
- 19 Eylül 2022: Kemik: 11 gün, 2 maç

**Puan:** işe yarar / kısmen / işe yaramaz

## 205. TFF 1. Lig'de 21 yaş altı en çok gol şansı yaratan ve topsuz alanda en çok koşan oyuncuları listele.

- Beklenen: find_players (kapsam: kısmi (lig ve yaş filtresi var; gol şansına göre sıralama ve koşu verisi yok; bunu söylemeli))
- Bulunan: find_players, güven 0.96, durum ok, araç find_players
- Parametre: {"competitions": ["TUR2"], "age_max": 20}

**Cevap:**

Uyguladığım filtreler: TFF 1. Lig, 20 yaş ve altı. Uygulayamadığım: yaratan, topsuz. 17 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Ahmed Traore: 19, sağ kanat, Fatih Karagümrük, 900 bin €
- Hüseyin Maldar: 19, sağ kanat, Bursaspor, 800 bin €
- Ada İbik: 18, stoper, Manisa FK, 1,4 mn €
- Osman Kahraman: 18, sağ kanat, Manisa FK, 600 bin €
- Osman Kaynak: 20, sol bek, Manisa FK, 100 bin €
- Arda Erdursun: 19, kaleci, Sivasspor, 100 bin €
- Yılmaz Cin: 18, santrfor, Sivasspor, 250 bin €
- Elvin Mendy: 19, ön libero, Istanbulspor, 300 bin €
- Deniz Tuncer: 19, sol bek, Istanbulspor, 250 bin €
- Alieu Cham: 20, sol kanat, Istanbulspor, 600 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 206. Rank the top 5 U23 central defenders in Serie A by total aerial duels won per 90 minutes.

- Beklenen: find_players (kapsam: kısmi (lig, yaş, mevki var; hava topuna göre sıralama yok; bunu söylemeli))
- Bulunan: find_players, güven 0.75, durum ok, araç find_players
- Parametre: {"competitions": ["ITA1"], "position": "Defender", "age_max": 22, "regions": ["top5"]}

**Cevap:**

Uyguladığım filtreler: Serie A, büyük 5 lig, defans, 22 yaş ve altı. Uygulayamadığım: ikili mücadele başarısı, hava topu başarısı, rank, by, total, aerial, duels. 34 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 10:

- Eivind Helland: 21, stoper, Bologna FC 1909, 8,0 mn €
- Edoardo Sadotti: 20, defans, ACF Fiorentina, 246 bin €
- Sebastian Esposito: 21, stoper, US Lecce, 600 bin €
- Álex Valle: 22, sol bek, Como 1907, 12,0 mn €
- Tiago Gabriel: 21, stoper, US Lecce, 15,0 mn €
- Rafa Obrador: 22, sol bek, US Sassuolo, 5,0 mn €
- Rufai Mohammed: 20, stoper, Venezia FC, 350 bin €
- Sebastian Otoa: 22, stoper, Genoa CFC, 2,5 mn €
- Eddy Kouadio: 20, stoper, AC Monza, 6,0 mn €
- Filipe Bordon: 21, stoper, SS Lazio, 750 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 207. Takımın geriden çıkarken pas kayıplarını engellemek için nasıl bir saha içi diziliş yapmalıyız?

- Beklenen: tactical_advice (kapsam: kısmi (genel taktik önerisi; bu senaryoya özel kural yok))
- Bulunan: tactical_advice, güven 0.99, durum ok, araç tactics
- Parametre: {"mode": "opponent", "club": "next", "own": 141, "topic": null, "lang": "tr"}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Çorum FK'a karşı öne çıkan 5 öneri:

- Ortaları artır (taslak): Kanatlardan orta sayısını artır, ceza sahasında hedef oyuncu Oğuz Aydın olsun; arka direğe de bir koşu ekle. Neden: Oğuz Aydın hava topu kazanmada 89. dilimde; Çorum FK kalesine gelen şutların %22'si kafa vuruşu. (10 oyuncuya dayanıyor, sağlam veri)
- Kontra ataklara karşı dikkat: Top kayıplarına hazırlıklı ol: hücumda en az üç oyuncu topun arkasında kalsın, iki bek aynı anda ileri çıkmasın, ön libero merkezde sabit dursun. Kayıptan sonraki ilk 5 saniyede ya hemen baskı ya da hemen geri dönüş. Neden: Çorum FK son 10 maçta gollerinin %20'si kontra ataktan geldi. (20 gole dayanıyor, sağlam veri)
- Maça hızlı başla (taslak): Rakip maça yavaş başlıyor: ilk 15 dakikada yüksek tempo ve önde baskıyla erken gol ara. Neden: Çorum FK yediği gollerin %27'si ilk 15 dakikada geldi. (10 maça dayanıyor, sağlam veri)
- Korner kazanmaya oyna (taslak): Kanatlardan çizgiye in ve korner kazan; kornerlerde ön direğe koşu, arka direğe uzun top ve ceza yayına kısa korner varyasyonlarını hazırla. Neden: Çorum FK yediği gollerin %20'si kornerden geldi. (15 gole dayanıyor, sağlam veri)
- Ceza sahası önünü kapat: Rakip ceza sahası dışından çok şut deniyor: orta saha hattını savunma hattına yakın tut, ceza yayındaki boşluğu kapat ve sekenlere karşı ikinci topları topla. Neden: Çorum FK şutlarının %46'sı ceza sahası dışından. (10 maça dayanıyor, sağlam veri)

**Puan:** işe yarar / kısmen / işe yaramaz

## 208. Muslera'nın bu sezon baskı altındayken attığı uzun degajların isabet oranı kaç?

- Beklenen: out_of_scope (kapsam: yok (baskı altında ayrım yok; genel uzun top verisiyle dürüst 'en yakın veri' de kabul))
- Bulunan: player_stats, güven 0.95, durum ok, araç player_stats
- Parametre: {"player": 13885}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Fernando Muslera son 1 yılda 45 maça çıktı, 3990 dakika oynadı, 0 gol ve 0 asist yaptı. Bu sezon (2026) 1755 dakika.

- isabetli uzun top: 5,49 / 90 dk (45. dilim)

**Puan:** işe yarar / kısmen / işe yaramaz

## 209. Kerem Aktürkoğlu ile Barış Alper Yılmaz'ın 90 dakika başına xGA (beklenen asist) ve rakip ceza sahasında topla buluşma sayılarını kıyasla.

- Beklenen: compare_players (kapsam: kısmi (xA ve ceza sahası dokunuşu veride var; karşılaştırmada gösterilip gösterilmediği belirsiz))
- Bulunan: compare_players, güven 0.51, durum ok, araç compare_players
- Parametre: {"players": [3988, 3928]}

**Cevap:**

Kerem Aktürkoğlu'nun Barış Alper Yılmaz'a göre artıları: asist, gol şansı yaratma, penaltısız xG, beklenen gol (xG). Eksileri: başarılı çalım.

- Kerem Aktürkoğlu: 28, Fenerbahce, 18,0 mn €
- Barış Alper Yılmaz: 26, Galatasaray, 30,0 mn €

**Puan:** işe yarar / kısmen / işe yaramaz

## 210. Rakip 4-1-4-1 alçak blok beklerken kanatları içeri kat ettirmeden çizgiye indirerek mi oynamalıyız?

- Beklenen: tactical_advice (kapsam: kısmi (diziliş kartı olabilir; bu seçeneğe özel karşılaştırma yok))
- Bulunan: tactical_advice, güven 0.73, durum ok, araç tactics
- Parametre: {"mode": "card", "formation": "4-1-4-1", "topic": null, "query": "rakip 4 1 4 1 alcak blok beklerken kanatlari iceri kat ettirmeden cizgiye indirerek mi oynamaliyiz", "lang": "tr"}

**Cevap:**

Bu konuda bilgi kartım yok. Bu diziliş için şunlar var:

**Puan:** işe yarar / kısmen / işe yaramaz

## 211. Süper Lig'de bonservisi elinde olan genç sol kanat oyuncularını sırala.

- Beklenen: find_players (kapsam: tam (lig, yaş, mevki, sözleşme filtreleri var))
- Bulunan: find_players, güven 1.00, durum ok, araç find_players
- Parametre: {"competitions": ["TUR1"], "position": "Attack", "age_max": 23, "sub_positions": ["Left Winger"]}

**Cevap:**

Uyguladığım filtreler: Süper Lig, sol kanat, 23 yaş ve altı. 9 uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk 9:

- Berat Luş: 19, sol kanat, Galatasaray, 1,0 mn €
- Emir Bars: 21, sol kanat, Konyaspor, 450 bin €
- Emrecan Bulut: 23, sol kanat, Caykur Rizespor, 1,2 mn €
- İlhan Fakılı: 20, sol kanat, Beşiktaş JK, 7,0 mn €
- Noah Saviolo: 22, sol kanat, Trabzonspor, 12,0 mn €
- Thiemoko Diarra: 23, sol kanat, Kasimpasa, 2,0 mn €
- Marcus Rafferty: 22, sol kanat, Kasimpasa, 1,8 mn €
- Abbosbek Fayzullaev: 23, sol kanat, Basaksehir FK, 7,0 mn €
- Victor Orakpo: 20, sol kanat, Genclerbirligi Ankara, 400 bin €

**Puan:** işe yarar / kısmen / işe yaramaz

## 212. De Bruyne'nin bu sezona ait sakatlık riski yüzdesi ve son 2 yıldaki kaçırdığı maç sayısı kaç?

- Beklenen: player_injuries (kapsam: kısmi (12 aylık risk ve 3 yıllık özet var; 2 yıl ayrımı hazır yok))
- Bulunan: player_stats, güven 0.64, durum ok, araç player_injuries
- Parametre: {"player": 2515}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Kevin De Bruyne son 3 yılda 6 kez sakatlandı; toplam 199 gün ve 46 maç kaçırdı. Önümüzdeki 12 ayda sakatlanma olasılığı %83 (aynı pozisyondakilerin 95. diliminde).

- 10 Mayıs 2026: Baş: 3 gün, 1 maç
- 26 Ekim 2025: Arka adale (kas): 129 gün, 30 maç
- 18 Eylül 2024: Arka adale (kas): 44 gün, 11 maç
- 9 Nisan 2024: Hastalık: 2 gün, 0 maç
- 10 Mart 2024: Kasık (kas): 9 gün, 1 maç
- 18 Aralık 2023: Yorgunluk / yük: 12 gün, 3 maç

**Puan:** işe yarar / kısmen / işe yaramaz

## 213. What tactical adjustment should we make if our main box-to-box midfielder gets a red card in the 60th minute?

- Beklenen: tactical_advice (kapsam: yok (kırmızı kart senaryosu kuralı yok; dürüstçe söylemeli))
- Bulunan: tactical_advice, güven 0.41, durum ok, araç tactics
- Parametre: {"mode": "opponent", "club": "next", "own": 141, "topic": null, "lang": "tr"}

**Cevap:**

Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. Çorum FK'a karşı öne çıkan 5 öneri:

- Ortaları artır (taslak): Kanatlardan orta sayısını artır, ceza sahasında hedef oyuncu Oğuz Aydın olsun; arka direğe de bir koşu ekle. Neden: Oğuz Aydın hava topu kazanmada 89. dilimde; Çorum FK kalesine gelen şutların %22'si kafa vuruşu. (10 oyuncuya dayanıyor, sağlam veri)
- Kontra ataklara karşı dikkat: Top kayıplarına hazırlıklı ol: hücumda en az üç oyuncu topun arkasında kalsın, iki bek aynı anda ileri çıkmasın, ön libero merkezde sabit dursun. Kayıptan sonraki ilk 5 saniyede ya hemen baskı ya da hemen geri dönüş. Neden: Çorum FK son 10 maçta gollerinin %20'si kontra ataktan geldi. (20 gole dayanıyor, sağlam veri)
- Maça hızlı başla (taslak): Rakip maça yavaş başlıyor: ilk 15 dakikada yüksek tempo ve önde baskıyla erken gol ara. Neden: Çorum FK yediği gollerin %27'si ilk 15 dakikada geldi. (10 maça dayanıyor, sağlam veri)
- Korner kazanmaya oyna (taslak): Kanatlardan çizgiye in ve korner kazan; kornerlerde ön direğe koşu, arka direğe uzun top ve ceza yayına kısa korner varyasyonlarını hazırla. Neden: Çorum FK yediği gollerin %20'si kornerden geldi. (15 gole dayanıyor, sağlam veri)
- Ceza sahası önünü kapat: Rakip ceza sahası dışından çok şut deniyor: orta saha hattını savunma hattına yakın tut, ceza yayındaki boşluğu kapat ve sekenlere karşı ikinci topları topla. Neden: Çorum FK şutlarının %46'sı ceza sahası dışından. (10 maça dayanıyor, sağlam veri)

**Puan:** işe yarar / kısmen / işe yaramaz
