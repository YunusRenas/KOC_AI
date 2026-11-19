# Akıllı (artımlı) TM sakatlık taraması — tasarım

Tarih: 2026-11-19 · Durum: onaylandı (2026-11-19)

## Neden

Haftalık zincirin TM sakatlık adımı her hafta ~14.000 oyuncunun sakatlık geçmişi sayfasını baştan indiriyor
(istek başı ≥3 sn → ~11–12 saat). Bir haftada bu oyuncuların ancak %3–5'inin geçmişi değişiyor. Tarama
yüzünden proje ilerleyemiyor; kullanıcı (2026-11-19) "her hafta saatler süren taramalar" istemiyor.

**Hedef:** haftalık sakatlık adımı ~1 saat 40 dk civarı (değişim işaretleri ~30 dk + 12 haftalık sıralı yenileme ~70 dk),
güncellik kaybı olmadan. Gece otomatik çalıştırma (Aşama 10'dan öne çekilecek) ayrı iş.

## Amaçlar / amaç dışı / başarısızlık sayılacaklar

- **Amaç:** yeni sakatlıklar en geç bir sonraki haftalık turda sisteme girsin; açık sakatlıkların bitiş tarihi kaçmasın;
  her oyuncu en geç ~12 haftada bir yenilensin.
- **Amaç dışı:** FotMob oyuncu adımını hızlandırmak, gece zamanlayıcısı, sakatlık modelinin kendisi.
- **Başarısızlık:** veritabanı parquet'ten yeniden kurulunca sakatlık geçmişi kaybolursa; bir hafta atlanınca
  (bilgisayar kapalı) bir oyuncu grubu hiç yenilenmezse; tam tarama imkânı kaybolursa.

## Kısıtlar

- Kibar tempo değişmez (TM istek başı ≥3 sn). TM robots.txt: `User-agent: * → Allow: /`.
- `latest_snapshot("transfermarkt", "injuries", lig)` her zaman **o ligin tam kümesi** olmalı
  (`ingest/loader.py` en yeni dosyayı okuyup oyuncu bazında yeniler; sıfırdan kurulum da buna dayanıyor).
- Collector bugün yalnız parquet'le çalışıyor; FotMob→TM eşleşmesi yalnız veritabanında (`core.players.fotmob_id`).

## Yaklaşımlar

| | Yaklaşım | Artı | Eksi |
|---|---|---|---|
| **A (seçildi)** | Değişim işaretleri + 12 haftalık sıralı yenileme | Hızlı ve güncel | En çok kod |
| B | Yalnız sıralı yenileme (her hafta 1/8) | Basit | Yeni sakatlık 8 haftaya kadar geç görünür |
| C | Önbellek süresini 30 güne çıkar | Tek satır | Ayda bir yine 11 saat; güncellik kötü |

Kullanıcı A'yı ve 12 haftalık yenilemeyi seçti (2026-11-19).

## Tasarım

### 1. Hangi oyuncular indirilecek (lig başına)

Kadro anlık görüntüsündeki her oyuncu için, aşağıdakilerden **biri** doğruysa indirilir:

1. **FotMob sakat işareti:** son 14 günde oynanmış bir maçın `fotmob/match_unavailable` listesinde `type == "injury"`
   (maç tarihi `fotmob/match_info.date`). FotMob kimliği `core.players` üzerinden TM kimliğine çevrilir.
   Ek istek yok.
2. **TM lig sakat listesi (değişenler):** ligin "sakat oyuncular" sayfası (lig başına 1 sayfa; her oyuncu için
   tahmini dönüş tarihi). Listede olup bizde açık kaydı olmayan, ya da bizdeki açık kaydında tarih olup listedeki
   tarihi farklı olan oyuncular. (TM oyuncu sayfası süren sakatlığın bitişini boş yazar; bizde boşsa "aynı sakatlık
   sürüyor" sayılır.)
3. **İyileşenler (`acik`):** bizde açık kaydı (bitiş boş ya da ileride) olup artık listede olmayanlar — bitiş
   tarihini yakalamak için. Liste alınamazsa bütün açık kayıtlar indirilir.
   *(2026-11-19 uygulama sırasında inceltildi: ilk hâli bütün açık kayıtları her hafta indiriyordu → kuru hesapta
   714 oyuncu/hafta.)*
4. **Yeni / hiç kontrol edilmemiş:** kontrol kaydında (aşağıda) hiç yok.
5. **Sıralı yenileme:** kalanlar arasından son kontrol tarihi en eski olanlar, haftalık kota
   `ceil(lig_kadro_sayısı / 12)` kadar. (En-eskiden-başla: bir hafta atlanırsa sonraki tur kendiliğinden toparlar;
   sabit "hafta numarası grubu" kullanılmaz.)

İşaretlerden biri çalışmazsa (TM listesi açılmaz, DB'ye bağlanılamaz) o işaret boş sayılır, uyarı loglanır,
tarama diğerleriyle sürer.

### 2. Kontrol kaydı

Sakatlığı olmayan oyuncu anlık görüntüde satır üretmediği için "en son ne zaman bakıldı" ayrı tutulur:
yeni veri kümesi `transfermarkt/injury_checks/{lig}` → sütunlar `tm_id, checked_at`. Her taramada indirilen
oyuncuların `checked_at`'i güncellenir, diğerleri önceki dosyadan aynen aktarılır (o da tam küme).

**İlk geçiş:** kontrol kaydı yoksa, mevcut sakatlık önbellek dosyalarının değişiklik zamanı (`http_client._cache_path`
→ `st_mtime`) başlangıç `checked_at` olarak kullanılır; önbellekte de yoksa "hiç kontrol edilmemiş" sayılır.
Böylece akıllı modun ilk turu 11 saatlik tam taramaya dönüşmez.

### 3. Birleştirerek yazma

Yeni sakatlık anlık görüntüsü = önceki anlık görüntüden **indirilmeyen ve hâlâ kadroda olan** oyuncuların satırları
+ indirilen oyuncuların taze satırları. Kadrodan çıkan oyuncunun satırları düşer (bugünkü davranışla aynı).
Loader değişmez.

### 4. İndirme

Seçilen oyuncular için önbellek süresi 1 gün (aynı gün yeniden çalıştırma önbellekten geçer);
seçilmeyenler için hiç istek atılmaz. Sayfalama bugünkü gibi takip edilir.

### 5. Komutlar

- Haftalık zincir varsayılan olarak akıllı modu kullanır.
- Tam tarama korunur: `python -m ingest.pipeline haftalik --kaynak tm --tam-sakatlik` ve
  `python -m ingest.transfermarkt.collector injuries --tam <lig…>`.
- Log her lig için şu özeti yazar: `ENG1: 512 oyuncu, 41 indirildi (fotmob 12, tm listesi 15, açık 9, yeni 3, sıralı 43 → tekil 41…)`.

## Kurucuya bırakılanlar (benim kararlarım, düzeltilebilir)

- TM lig sakat listesinin tam adresi ve ayrıştırıcısı (beklenen: `/x/verletztespieler/wettbewerb/{tm_code}`);
  önce tek istekle doğrulanacak.
- FotMob→TM eşleşmesi için DB sorgusu `db.get_connection()` ile; eşleşmeyen FotMob oyuncusu atlanır.
- 14 günlük pencere ve 1/12 kota sabit olarak `collector.py`'de.
- Testler: seçim mantığı (her işaret ayrı), kota, ilk geçiş, birleştirme (kadrodan çıkan düşer, yenilenmeyen korunur),
  işaret hatasında devam.
- Çalışma dalı: `kosu-bundesliga` üzerinden yeni dal `akilli-sakatlik` (zincir 8.8 kapanınca birlikte main'e).
