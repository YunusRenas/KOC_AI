# Aşama 9 — DL deneyi: autoencoder ile PCA'yı benzer oyuncuda yarıştırma

Tarih: 2026-11-29 · Durum: taslak (kullanıcı onayı bekliyor)

## Amaç ve neden

Oyuncu profilindeki "benzer oyuncular" listesi bugün PCA ile hesaplanıyor (`backend/ml/similarity.py`,
kazanan model `mac12`). Aşama 9'da aynı işi bir autoencoder (PyTorch) ile yapıp ikisini karşılaştırıyoruz.

Kullanıcının sözleriyle öncelik: **asıl amaç daha iyi liste** (koç "bu oyuncuya kim benziyor?" diye
baktığında daha isabetli isimler); ikincil amaç, projede derin öğrenmenin sayıyla ölçülmüş biçimde yer alması
(rapor + README).

## Hedefler

1. `mac12` modelinde PCA adımının yerine autoencoder koyan ikinci bir sıkıştırma yöntemi; girdiler aynı.
2. Üç kanıtla karşılaştırma:
   - **Kör değerlendirme (karar verici):** kullanıcı 20 oyuncu için iki listeyi "Liste A / Liste B" olarak,
     hangisinin hangi yöntem olduğunu bilmeden görür ve daha mantıklı olanı seçer.
   - **Kendini bulma testi (yeni ölçü):** oyuncunun maçları ikiye bölünür; ilk yarının profiline en yakın
     bulunan oyuncu, yine kendisinin ikinci yarısı mı?
   - **Alt mevki uyumu (mevcut ölçü):** en benzer 5'in aynı alt mevkide olma oranı.
3. Kazanan `core.player_similar`'ı yazar; sonuç model kartında (`docs/models/similarity.md`) ve README'de.

## Hedef olmayanlar

- Maç maç veriden öğrenen (dizi tabanlı) model — 2. yol; sonuç umut verirse ileride ayrı iş.
- `sezon` modeli: PCA olarak kalır (yalnız `mac12`'nin kapsamadığı oyuncular için yedek).
- Arayüz değişikliği yok (liste aynı yerde, aynı biçimde görünür; iki dilli metin eklenmez).
- Sunucuda model eğitimi/çalıştırma yok.

## Başarısızlık sayılacaklar (çalışsa bile)

- Kör değerlendirmede kullanıcının hangi listenin hangi yöntem olduğunu anlayabilmesi (örn. liste uzunluğu,
  sıralama biçimi, benzerlik puanı farkı ipucu veriyor).
- Autoencoder'ın ayar yapılırken değerlendirme ölçüsüne göre "ezberlenmesi" (aynı veriyle hem ayar hem karar).
- Her çalıştırmada farklı liste çıkması (tekrarlanamaz sonuç).
- Haftalık akışın torch yokken bozulması.

## Kısıtlar

- Veri: grup başına ~600 (GK) – ~2.900 (DEF) oyuncu; ~15–21 girdi sütunu. Küçük veri → küçük ağ.
- Donanım: eğitim ev PC'de (RTX 4050, torch 2.14.1 `requirements-dl.txt`'te). CI torch kurmaz.
- Benzer listeler evde önceden hesaplanıp DB'ye yazılır; sunucu yalnız okur → sunucuya etki yok.
- Proje kuralı: model, baz modelden iyi olduğu sayıyla gösterilmeden kazanan olamaz.

## Yaklaşımlar (kullanıcı 3'ü seçti)

1. **Yalnız sıkıştırma adımını değiştir.** Girdi aynı (12 ay yüzdelikleri + 6 saha bölgesi), PCA yerine
   autoencoder. Adil karşılaştırma, 1–2 oturum. Risk: az veride fark çıkmayabilir.
2. **Maç maç öğrenen model.** Her maç bir örnek (yüz binlerce); DL için daha uygun, ama iş 2–3 katı ve
   açıklaması zor; proje bitişi zaten kaymış durumda.
3. **1 + kendini bulma testi (SEÇİLDİ).** 1. yolun adil karşılaştırmasına, "aynı alt mevki"den daha keskin ve
   kalecilerde de bir şey ölçen bir test eklenir (+ yarım oturum). Kör değerlendirmeyle birlikte iki bağımsız
   kanıt.

## Tasarım

### 1. Ortak girdi
`mac12_matrisi` aynen kullanılır (yüzdelik, eksik = 50, 6 bölge, ≥450 dk). Standartlaştırma + bölge ağırlığı da
aynı (`gomme` içindeki adımlar). İki yöntem arasındaki tek fark: ağırlıklı standart matris → gömme adımı.

### 2. Autoencoder (öneri — builder ayarlayabilir)
- Mevki grubu başına ayrı ağ: girdi → 32 → k → 32 → girdi (ReLU ya da benzeri), kayıp: ortalama kare hata.
- k (gömme boyutu): başlangıçta o grubun PCA bileşen sayısı (adil). Ek olarak birkaç k denenir; k seçimi
  **yalnız doğrulama yarısındaki yeniden kurma hatası/kendini bulma** ile yapılır (aşağıda ayar disiplini).
- Eğitim verisi: grubun TÜM oyuncularının tam profilleri (PCA gibi; denetimsiz). Erken durdurma için bu
  satırların rastgele %15'i yeniden kurma hatasına ayrılır (4. bölümdeki ayar/rapor bölmesinden bağımsız).
- **Kararlılık (benim kararım):** 5 sabit tohumla 5 ağ eğitilir; her birinin kosinüs benzerlik matrisi
  hesaplanıp ortalaması alınır, komşular bu ortalamadan seçilir (tek tohumun şansına bağlı kalmasın).
  Eğitim CPU'da ve `torch.use_deterministic_algorithms(True)` ile → aynı veri + aynı makinede liste birebir
  aynı. Tohumlar arası oynaklık (tek tohumların kendini bulma sayıları) deney raporunda gösterilir.
- Ağırlık dosyası saklanmaz: `ml.similarity` her çalıştığında AE'yi yeniden eğitir (PCA da her seferinde
  yeniden kurulur; bu veri boyutunda CPU'da dakikalar).

### 3. Kendini bulma testi
- Kapsam: son 12 ayda ≥ 900 dk oynamış (her yarıda ≥ 450 dk) oyuncular.
- Bölme: oyuncunun maçları tarihe göre sıralanıp tek/çift sırayla iki yarıya ayrılır (form dalgalanması iki
  yarıya eşit dağılsın diye; ardışık ikiye bölme değil). Her yarı için `profile_12m` ile aynı kurallarla
  (aynı istatistikler) yarım profil çıkarılır.
- **Yüzdelik referansı (benim kararım):** yarımın 90 dk başı değeri, oyuncunun TAM profildeki ana ligi + mevki
  grubundaki akranların **tam 12 ay** değerlerine göre yüzdeliğe çevrilir (A ve B aynı referansı kullanır).
  Neden: akranların yarımlarına göre sıralamak küçük liglerde grubu 5'in altına düşürüp çok sütunu 50'ye
  doldurur ve yarımları yapay olarak birbirine yaklaştırır. Yarımlar tam profilden daha gürültülü olur; bu
  iki yöntem için de aynıdır.
- **Saha bölgeleri:** yarımın kendi dokunuşlarından (ısı haritası); o yarımda dokunuş yoksa oyuncunun tam
  profildeki bölge satırı kullanılır. Bu, ısısız oyuncularda kendini bulmayı kolaylaştırır → rapor ısılı /
  ısısız oyuncuları ayrı da gösterir.
- Model (PCA ya da AE) tam profillerle kurulur; yarım profiller aynı dönüşümden (aynı standartlaştırma +
  ağırlık + gömme) geçirilir.
- Ölçü: sorgu oyuncusunun A yarısı için, gruptaki kapsamdaki TÜM oyuncuların B yarıları (aday havuzu, iki
  yöntemde aynı) arasında kendi B yarısının sırası. Rapor: ilk 1'de bulma oranı, ilk 5'te bulma oranı,
  ortanca sıra. Taban: rastgele (1/n, 5/n; n = havuz büyüklüğü).
- Yarım profiller yalnız kapsamdaki oyuncular için, bellekte hesaplanır (DB'ye yazılmaz).

### 4. Ayar disiplini (ezberlemeyi önlemek için)
- Kapsamdaki oyuncular grup içinde sabit tohumla ikiye ayrılır: **ayar yarısı** ve **rapor yarısı**.
- AE'nin ayarları (k, öğrenme oranı, epoch üst sınırı) **yalnız** ayar yarısındaki oyuncular sorgu olarak
  kullanılarak kendini bulma ile seçilir. Rapordaki kendini bulma ve alt mevki sayıları yalnız rapor yarısındaki
  sorgu oyuncularından hesaplanır (ayar sırasında hiç bakılmayan). Aday havuzu iki durumda da gruptaki tüm
  kapsamdaki oyuncular.
- Bu bölme yalnız hangi oyuncunun SORGU olarak sayıldığını belirler; AE ve PCA'nın eğitimi her durumda
  grubun tüm tam profilleriyle yapılır (denetimsiz; etiket sızıntısı yok, ayar sızıntısı bu bölmeyle önlenir).
- PCA'nın ayarı yok (%90 varyans sabit kalır).

### 5. Kör değerlendirme
- 20 oyuncu: **10'unu kullanıcı seçer** (iyi tanıdığı oyuncular — Süper Lig dahil), 10'u rastgele (her
  mevki grubundan, farklı liglerden; kaleci en çok 2).
- Her oyuncu için iki yöntemin en benzer 5'i. Hangi yöntemin A olduğu oyuncu başına rastgele (kayıtlı anahtar
  dosyası; kullanıcıya gösterilmez). Benzerlik puanı gösterilmez; isim + kulüp + lig + yaş aynı biçimde.
- İki listede ortak isimler normal görünür (gizlenmez).
- Kullanıcı her oyuncu için A / B / "fark yok" der. Gösterim: yerel bir HTML sayfası (scratchpad dışında
  repo'ya girmeyen bir dosya) ya da sohbet içi tablo — builder seçer; cevaplar sohbette "1A 2B 3= …" biçiminde.

### 6. Karar kuralı
- **Kör değerlendirme karar verir:** AE, "fark yok"lar sayılmadan oyların çoğunluğunu alırsa kazanır.
- Eşitlikte ya da AE kaybederse **PCA kalır** (daha basit, açıklaması kolay).
- Uyarı kuralı: kör oy AE derken kendini bulma ya da alt mevki ölçüsü AE'de belirgin daha kötüyse
  (örn. 5 puandan fazla), kullanıcıya gösterilip son söz ona bırakılır.
- Karar `meta_yaz("similarity", …)` içinde kayıtlı olur (bugünkü `--kazanan` mantığına benzer; yöntem ayrı alan).

### 7. Deney ile günlük kullanımın ayrılması (benim kararım)
- Deney **tek seferlik ayrı bir komut**: `python -m ml.dl_deneyi` (ad builder'a kalabilir). Ayar, kendini bulma,
  alt mevki karşılaştırması ve kör liste dosyasını üretir; sonuçları kendi dosyalarına yazar
  (`models/dl_deneyi.json` + `docs/models/dl_deneyi.md`). `ml.similarity` her çalıştığında bu dosyalar
  silinmez/üzerine yazılmaz; haftalık iş kendini bulma testini yeniden koşmaz.
- Kör oylar ve karar da bu deney dosyasına kaydedilir (`--oylar "1A 2B 3= …"` gibi bir giriş; biçim builder'a).
- Seçilen ayarlar (k vb.) ve yöntem (`pca` | `ae`) `meta_yaz("similarity", …)` içinde `mac12_yontem` + ayar alanı
  olarak saklanır ve `ml.similarity` sonraki çalıştırmalarda korur (bugünkü `winner` gibi).
- `docs/models/similarity.md` kartı yeni bir kısa satırla hangi yöntemin kullanıldığını söyler ve deney kartına
  bağlantı verir.

### 8. Bağlama
- `ml/similarity.py` `mac12` gömmesi `mac12_yontem`'e göre üretilir.
- AE seçilirse ve torch yoksa (örn. CI, sunucu): PCA'ya düşer, günlükte uyarı + model kartında not.
  `ml.similarity` sunucuda çalışmaz; ev PC'de torch kurulu.
- Sonuç: `docs/models/similarity.md` yeni bölüm (üç kanıt + karar), README'de kısa "DL deneyi" bölümü
  (iki dilli README varsa ikisi de).

### 9. Test
- CI'da (torch yok): bölme, yarım profil, kendini bulma ölçüsü, kör liste karıştırma/anahtar, karar kuralı,
  torch-yok düşüşü — saf numpy/pandas testleri.
- torch gerektiren testler `pytest.importorskip("torch")` ile; evde çalışır.

## Builder'a kalanlar
- AE katman boyutları, aktivasyon, epoch/öğrenme oranı değerleri (ayar disiplini içinde).
- Yarım profil için `profile_12m` fonksiyonlarının nasıl yeniden kullanılacağı (veritabanına yazmadan, bellekte).
- Kör değerlendirme sayfasının biçimi.
- Kod düzeni (öneri: yeni `ml/similarity_ae.py` + `ml/kendini_bulma.py`).

## Uygulama notu (2026-12-03)
- Deney 3 Aralık'ta çalıştı (11 dk, CPU; 4 grup tamam). AE ayarı ızgarası k ∈ {4,6,8,10,12,16}, gizli ∈ {32,64};
  seçilen: forvet/orta saha/defans k=16 gizli=64, kaleci k=12 gizli=64 (k ızgaranın üst ucunda).
- Kör oy: PCA 10, AE 7, fark yok 3 → PCA kaldı (uyarı kuralı tetiklenmedi; AE kazanmadı).
- Kendini bulma ilk 5 (rapor yarısı): PCA 25,6/37,8/22,5/12,4 %, AE 30,7/41,8/28,0/12,4 % (forvet/orta saha/defans/kaleci).
- Son incelemede düzeltilen: yarım dokunuşlar lig lig ızgaraya çevriliyor (bellek, 91b4805); çıktı UTF-8 (9120b84).
- Olası sonraki iş (yapılmadı): aynı k ile adil AE–PCA karşılaştırması; maç maç öğrenen model (2. yol).
