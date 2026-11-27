# Veri platformu (`ingest/`)

KOÇ AI'ın bütün verisi üç ücretsiz kaynaktan toplanır, Parquet olarak saklanır ve
temiz `core` şemasına yüklenir. Kaynak seçiminin gerekçesi: [`docs/veri_kaynaklari.md`](../../docs/veri_kaynaklari.md).

## Akış

```
Kaggle Transfermarkt ──┐ (geçmiş: maçlar, değerler, transferler — Temmuz 2026'ya kadar)
Transfermarkt sayfaları ┼─→ data_lake/parquet/<kaynak>/<veri>/date=YYYY-MM-DD/<LIG>.parquet
FotMob sayfaları ───────┘                │
                                         ▼
                               loader.py (eşleştirme)
                                         ▼
   PostgreSQL core şeması (players, clubs, injuries, season_stats, matches, shots,
                           positions, market_values, transfers)
                                         ▼
                    /api/v2/players/search   /api/v2/data/health
```

| Dosya | Görev |
|---|---|
| `leagues.py` | Takip edilen 30 lig: Transfermarkt kodu, FotMob kimliği, veri seviyesi |
| `http_client.py` | Nazik HTTP: site başına bekleme, tekrar deneme, disk önbelleği |
| `kaggle_tm.py` | Kaggle veri seti → Parquet (sadece yeni sürüm varsa indirir) |
| `transfermarkt/` | Lig → kulüpler → detaylı kadro; oyuncu sakatlık geçmişi |
| `fotmob/` | Lig → takımlar → kadro → oyuncu sayfası (istatistik, maçlar, şutlar, pozisyon) |
| `fotmob/matches.py` | Bu sezonun bitmiş maçları: diziliş, ilk 11 (saha konumlu), goller/kartlar, şut haritası, eksikler |
| `matching.py` | FotMob ↔ Transfermarkt oyuncu/kulüp eşleştirme |
| `loader.py` | Parquet → `core` tabloları, `is_active` hesaplama |
| `match_loader.py` | Takım maç verisi (Kaggle son 3 sezon + FotMob bu sezon) → `core.team_matches`, `match_players`, `match_events`, `match_shots`, `team_unavailable` |
| `kaggle_loader.py` | Kadrodaki oyuncuların Kaggle geçmişi: değer, transfer, sezon özetleri |
| `pipeline.py` | Tüm zinciri sırayla çalıştırır (haftalık / günlük) |
| `scheduler.py` | Zamanlanmış çalıştırma (her gün 06:00, pazartesi 02:00) |
| `dogrula.py` | Aşama 2 doğrulama raporu |

## Sık kullanılan komutlar (`backend/` klasöründen)

```powershell
.\veri_topla.ps1                                    # tüm ligler, iki pencerede paralel
.\veri_topla.ps1 BUL1 SRB1                          # sadece seçilen ligler
python -m ingest.pipeline haftalik --kaynak fm MKD1 # tek kaynak, tek lig
python -m ingest.loader BUL1                        # sadece yükleme (indirme yok)
python -m ingest.kaggle_loader                      # Kaggle geçmişini yükle (indirme yok)
python -m ingest.fotmob.matches TUR1                # bir ligin bu sezonki maç detayları
python -m ingest.match_loader                       # rakip analizi tablolarını yeniden yaz
python -m ingest.dogrula                            # doğrulama raporu
python migrate.py                                   # veritabanı şemasını güncelle
```

## Maç başı istatistik ve ısı haritası

`fotmob.matches` her maç için iki ek Parquet yazar: `fotmob/match_player_stats` (oyuncu başı
maç istatistiği) ve `fotmob/match_touches` (oyuncunun sahadaki dokunuş noktaları). Isı haritası
sayfadaki `heatmapUrl` varsa maç başına bir ek istek atar (önbellek 1 yıl). Varsayılan son 2 sezondur.

Isı haritası ucu `/api` altındadır ve FotMob `robots.txt`'i bunu genel botlara kapatır. Proje
ticari olmadığı için kullanıcı kararıyla (2026-10-31) **yalnız bu uç** için istisna yapıldı;
aynı kibar tempo ve önbellek geçerlidir. Diğer `/api` uçları kullanılmaz.

Sıfır kuralı: FotMob sıfırları yazmaz. Maçta herhangi bir oyuncuda görülen anahtar diğerlerinde
0 sayılır; kalecilik anahtarları yalnız kalecilerde doldurulur. `rating` ve `minutes` asla
sıfırla doldurulmaz.

`features.match_profile` adımı haftalık zincirde `match_loader`'dan sonra çalışır: en az 450
dakika ve pozisyonunda en az 5 akran olan oyuncular için 21x14 ızgara profili üretir.
`python -m ingest.dogrula` 5. bölümde lig başı kapsamı ve oyuncu eşleşme oranını gösterir.

`features.profile_12m` adımı hemen ardından çalışır (sıra: `features.match_profile` →
`features.profile_12m` → `ml.similarity`): son 12 aydaki bütün ligleri toplayıp oyuncu başına
`core.player_profile_12m` satırı yazar. Benzerlik eğitimi (`ml.similarity`) diğer ML modelleri gibi
tarama sonrası adım olarak kalır, haftalık zincire eklenmez. `dogrula` 6. bölümde pencere sonunun
son maç tarihine eşit olduğunu ve yüzdeliklerin 0-100 aralığında kaldığını denetler.

## Kaldığı yerden devam

İndirilen her sayfa `data_lake/cache/` altına yazılır. Kadro sayfaları 3-6 gün,
oyuncu ve sakatlık sayfaları 6-7 gün boyunca tekrar indirilmez. Süreç durdurulup aynı
komut tekrar çalıştırılırsa önbellekteki sayfalar siteye gidilmeden okunur. Yarıda
kalan çalışmalar bir sonraki başlatmada `aborted` olarak kapatılır.

## Akıllı sakatlık taraması

Haftalık zincir sakatlık geçmişini herkes için baştan indirmez (~14.000 sayfa, ~11 saat).
Her lig için yalnız şu oyuncular indirilir (`ingest/transfermarkt/secim.py`): son 14 günün
maçlarında FotMob'da sakat görünenler, Transfermarkt lig "sakat oyuncular" listesindekiler,
bitişi boş/ileride sakatlığı olanlar, hiç kontrol edilmemişler ve kalanlardan en uzun süredir
bakılmamış kadronun 1/12'si (herkes en geç ~12 haftada bir yenilenir). Lig dosyası önceki
görüntüyle birleştirilerek tam yazılır; kimin ne zaman kontrol edildiği
`transfermarkt/injury_checks/` altında durur. Bir işaret alınamazsa uyarı yazılır, tarama
diğerleriyle sürer. Herkesi baştan indirmek için: `haftalik --kaynak tm --tam-sakatlik` ya da
`python -m ingest.transfermarkt.collector injuries --tam LIG`.

## Günlük hafif güncelleme ve brifing (Aşama 8.6)

API açıkken (`briefing/zamanlayici.py`) her sabah 06:30'da (06:00'daki günlük FotMob işiyle
çakışmasın diye) yalnız izleme listesi ve kendi kadro oyuncuları güncellenir
(`python -m briefing.guncelle` ile elle de çalışır): oyuncuların kulüp kadro sayfaları +
sakatlık sayfaları (Transfermarkt) ve oyuncu sayfaları (FotMob), 12 saatlik önbellekle. Anlık
görüntüler lig dosyalarından ayrı `HAFIF` anahtarıyla yazılır (`.../date=YYYY-MM-DD/HAFIF.parquet`)
ve `loader.load_hafif` ile yüklenir. Haftalık tarama sürüyorsa atlanır; bugün başarılı
güncelleme yoksa öğlene kadar saatte bir yeniden dener; bilgisayar sabah kapalıysa API
açıldıktan bir dakika sonra çalışır. Kayıt `core.ingest_runs` içinde `source = 'hafif'`;
yükleme ya da olay üretimi hata verirse kayıt `failed`, güncellenemeyen oyuncu varsa `partial`
olur ve brifing sayfası uyarı gösterir. Kulübünden ayrılan oyuncu kulüp sayfasında görünmediği
için günlük güncellemede "güncellenemedi" sayılır; kulüp değişikliği ve pasifleşme olayları
haftalık taramada yazılır.

Ardından olay üretici (`python -m briefing.uretici`; haftalık zincirin sonunda tüm oyuncular
için de çalışır) her oyuncunun durum fotoğrafını (`hesap.player_snapshot`) yenisiyle
karşılaştırıp `hesap.player_events`'e olay yazar: sakatlık, dönüş, uzama, kulüp, sözleşme,
aktiflik, değer, form, süre. Süre kuralı yalnız oyuncunun şu anki kulübünün maçlarına bakar
(milli maçlar karışmaz). Tahmini dönüş tarihi geçince "döndü" yazılan sakatlığı Transfermarkt
sonradan ileri atarsa "uzadı" yazılır. İlk kez görülen oyuncu için yalnız fotoğraf alınır. Bir
çalıştırmada oyuncuların %20'sinden fazlası pasifleşir ya da kulüp değiştirirse (kaynak sayfası
bozuk gelmiş olabilir) o olaylar yazılmaz. Form eşiği `python -m briefing.kalibrasyon` ile
geçmiş haftalarda denenebilir.

## Kurallar

- **FotMob:** sadece normal sayfalardaki gömülü veri (`__NEXT_DATA__`) okunur; robots.txt
  gereği `/api` uçları kullanılmaz. Tek istisna maç ısı haritası ucu (kullanıcı kararı, 2026-10-31;
  ticari olmayan kullanım).
- **Transfermarkt:** istekler arası en az 3 sn.
- **Sofascore ve Understat kullanılmaz** (biri erişimi engelliyor, diğerinin robots.txt'i yasaklıyor).

## Bir oyuncu ne zaman "aktif"?

Son 45 gün içinde Transfermarkt veya FotMob kadrosunda görünmüşse. Kaggle'daki
`last_season` alanı ölçüt olarak **kullanılmaz**: Kaggle'ın kapsamadığı bir lige geçen
aktif oyuncular orada emekli gibi görünür (doğrulama raporunda örnekleri var).

## Veri seviyeleri

FotMob her ligde aynı derinlikte veri vermez (A: xG dahil tam, B: xG yok, C: sadece
gol/asist/kart). Lig seviyesi `core.competitions.data_level` alanındadır; modeller ve
arayüz buna göre davranır. Kosova'yı FotMob kapsamaz (sadece Transfermarkt).

## Ne nerede tutulur?

- **PostgreSQL (`core`)**: uygulamanın oyuncu başına gösterdiği her şey — profil, sakatlıklar,
  sezon özetleri (FotMob güncel sezon + Kaggle geçmiş sezonlar, `source` alanıyla ayrılır),
  son maçlar, şut haritası, pozisyon dağılımı, değer ve transfer geçmişi.
- **Parquet (`data_lake/parquet`)**: toplu geçmiş (1.9M maç kaydı, ilk 11'ler, maç olayları)
  ve her kaynağın günlük ham anlık görüntüleri. Modeller (Aşama 4+) bunları DuckDB ile okur.
