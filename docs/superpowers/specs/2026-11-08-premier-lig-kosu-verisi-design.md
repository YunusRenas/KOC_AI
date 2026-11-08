# Premier Lig koşu verisi — tasarım

Tarih: 2026-11-08 · Durum: uygulandı (2026-11-09; telefon görünümü kullanıcı kontrolünde) · Dal: `kosu-verisi` (`kor-sinav-8-8` üstünde)

## 1. Amaç ve kapsam

Kullanıcı koşu verisini oyuncu ve takım düzeyinde görmek, karşılaştırmak ve asistana sormak istiyor
("en çok koşan takım", "son maçta 11,8 km koşan oyuncu", "en çok koşan oyuncular").

**Kaynak:** FotMob maç sayfası (`__NEXT_DATA__`, `/api` değil) → `content.playerStats[*].stats`, grup
`physical_metrics`. Oyuncu başına değer **yalnız Premier Lig'de (ENG1)** var: 2025/26 ve 2026/27, 460 maçın
421'inde (ölçüm 2026-11-08). Diğer 28 ligde anahtar adı sayfada geçer ama oyuncu değeri yoktur.
Sayfalar 1 yıllık önbellekte → doldurmak için FotMob'a maç sayfası isteği gitmez.

Mevcut durum: `core.player_season_stats.stats` (FotMob oyuncu sezon sayfası) `physical_metrics_*` anahtarlarını
zaten taşıyor (ENG1 2026/27: 314/435 oyuncu; 2025/26: 14/522). Profil "Fiziksel" bölümü ve taktik motorunun
koşu sinyali bunu kullanıyor; bu tasarım onları bozmaz.

**Kapsam dışı:** benzer oyuncu modeli (tek ligde veri ligler arası benzerliği bozar), yeni taktik kuralı,
başka lig için yeni kaynak (Süper Lig için ücretsiz oyuncu bazında kaynak bulunamadı).

## 2. Veri katmanı

### 2.1 Ayrıştırma — `ingest/fotmob/oyuncu_mac.py`

| FotMob anahtarı | Sütun | Birim | FotMob tipi |
|---|---|---|---|
| `physical_metrics_distance_covered` | `distance` | m | distance |
| `physical_metrics_running` | `running_distance` | m | distanceWithPercentage (`value`; `total` = toplam mesafe, saklanmaz) |
| `physical_metrics_sprinting` | `sprint_distance` | m | distanceWithPercentage (aynı) |
| `physical_metrics_number_of_sprints` | `sprints` | adet | integer |
| `physical_metrics_topspeed` | `top_speed` | km/s | speed |

Bu beş ad `FIZIKSEL` kümesi olarak ayrı tutulur; `KESIRLI` değildir (yalnız `value` okunur).

**Fiziksel sıfır kuralı** (mevcut genel kuralın yerine, yalnız bu beş alan için):

- Oyuncunun `distance` değeri varsa: eksik `running_distance`, `sprint_distance`, `sprints` → 0
  (FotMob sıfırları yazmıyor; ENG1'de 1.154 oyuncu-maçta sprint sayısı, 832'sinde sprint mesafesi eksik).
  Eksik `top_speed` → null (hız için 0 anlamsız; ölçümde hiç eksik yok).
- `distance` yoksa: beşi de null (oynamayan yedek, verisiz maç, diğer ligler).
- Genel "maçta bir oyuncuda görünen anahtar = diğerlerine 0" kuralı fizikseller için **işlemez**
  (oynamayan yedeğe "0 km" yazılmasın).

### 2.2 Veritabanı

`migrations/023_match_player_physical.sql`: `core.match_player_stats` tablosuna
`distance real, running_distance real, sprint_distance real, sprints real, top_speed real` (hepsi null olabilir).
`ingest/match_loader.py` yeni sütunları yazar (sütun listesi `ISTATISTIK_SUTUNLARI`'ndan geliyorsa kendiliğinden).

### 2.3 Doldurma ve güncelleme

1. Toplayıcı ENG1 için yeniden çalışır (maç sayfaları önbellekten; yalnız fikstür gibi birkaç küçük istek).
2. `python -m ingest.match_loader` → `python -m features.match_profile` → `python -m features.profile_12m`.
3. Haftalık zincir aynı sırayı zaten çalıştırıyor; ek iş gerekmez. FotMob başka liglere veri eklerse kendiliğinden gelir.

### 2.4 Doğrulama — `ingest/dogrula.py`

BİLGİ satırı: lig başına "koşu verisi olan maç / maç" (yalnız sıfırdan büyük olan ligler; bugün ENG1 421/460).

## 3. Oyuncu profili ve karşılaştırma

### 3.1 Profil özeti — `features/match_profile.py` (ve onu kullanan `profile_12m`)

- `PROFIL_ISTATISTIKLERI`'ne `distance`, `running_distance`, `sprint_distance`, `sprints` eklenir:
  90 dk başına, yalnız değeri dolu maçların dakikasıyla (mevcut `__dak` mantığı), mevki grubu içinde yüzdelik.
- `top_speed` ayrı işlenir: toplanmaz, dönemin **en büyüğü** alınır (`stats.top_speed = {max, percentile}`);
  yüzdelik bu en büyük değer üzerinden. Ölçümde hatalı uç değer yok (en büyük 36,4 km/s, %99 35,2).
- 12 aylık profil aynı kuralla; yüzdelik ana lig + mevki grubu.

### 3.2 Profil sayfası — `frontend/src/pages-v2/PlayerPage.jsx`

- Mevcut "Fiziksel" bölümü kalır ve öncelikle FotMob sezon değerlerini gösterir (iki kaynaktan iki ayrı
  "90 dk mesafe" gösterilmez). Sezon değeri yoksa maç profilinden doldurulur; altta küçük kaynak notu.
- **Yeni "Son 5 maç" tablosu:** tarih, rakip, dakika, km, sprint, en yüksek hız (yalnız koşu verisi olan maçlar).
  Backend: oyuncu maç listesi ucuna (`players_v2_routes.py`, `date, competition_ref, minutes, rating, ...`
  sorgusu) fiziksel sütunlar eklenir.
- Koşu verisi olmayan oyuncuda bölüm görünmez (bugünkü davranış).

### 3.3 Karşılaştırma — `/karsilastir` (12 aylık profil)

- Yeni "Fiziksel" satır grubu: 90 dk mesafe, koşu temposunda mesafe, sprint mesafesi, sprint sayısı, en yüksek hız.
- Verisi olmayan oyuncunun hücresinde "koşu verisi yok (yalnız Premier Lig)".

### 3.4 İki dil

`tr.js` / `en.js`: "Koşu temposunda mesafe / Running distance", "Sprint mesafesi / Sprint distance",
"Son 5 maç / Last 5 matches", kaynak ve "yalnız Premier Lig" notları. Mevcut `physical_metrics_*` etiketleri kalır.

## 4. Takım ve rakip analizi

### 4.1 `backend/takim_kosu.py` (yeni, saf hesap + tek sorgu)

İstek anında `core.match_player_stats` üzerinden:

- Takımın maç koşusu = o maçta takım oyuncularının `distance` toplamı; yalnız takımın en az bir oyuncusunda
  `distance` dolu olan maçlar sayılır (verisiz maçlar ortalamayı düşürmez). Aynı şekilde `sprints`, `sprint_distance`.
- Çıktı: `{season, matches, km_per_match, sprints_per_match, sprint_km_per_match, rank, league_teams, last5: [{date, opponent, km, opponent_km}]}`.
- `rank`: aynı lig + sezonda maç başı km'ye göre (1 = en çok koşan).
- Ayrı fonksiyon `lig_siralamasi(cur, lig, sezon)` → `[{club_id, name, matches, km_per_match, sprints_per_match}]`
  (büyükten küçüğe; asistan "en çok koşan takım" için). `takim_kosu` sırayı bu listeden alır.
- Sezon: bu sezon; verili maç sayısı 5'ten azsa geçen sezon, sezon açıkça yazılır.
- Verisi yoksa `None` (çağıran "yalnız Premier Lig" notunu gösterir).

### 4.2 Rakip sayfası — `/rakip`

Oyun yapısı bölümünde "Fiziksel" kartı: maç başı km + lig sırası, sprint sayısı ve mesafesi, son 5 maç biz/rakip km.
Kendi takım da verili ligdeyse "bizim takım" değeri yanında. Verisiz rakipte kart yerine not.

### 4.3 Taktik motoru

Değişiklik yok; mevcut koşu sinyali (sezon istatistiği) aynen kalır.

## 5. Asistan ve oyuncu arama

- **Liste/sıralama** (`find_players`, `recommend_routes.stat_sutunu`): yeni `sort_stat` değerleri —
  `physical_metrics_distance_covered`, `physical_metrics_number_of_sprints`, `physical_metrics_topspeed`
  (sezon istatistiği anahtarları) ve 12 aylık profile düşüşte karşılıkları (`distance`, `sprints`, `top_speed`,
  `sprint_distance`). 90 dk başına ölçütlerde mevcut 270 dk şartı. En yüksek hız oran değil, süre şartı yok
  ama en az 1 maç verisi.
- Koşu ölçütüyle liste PL dışı bir lig için istenirse liste verilmez (`list_refused` benzeri), "koşu verisi yalnız
  Premier Lig'de" denir. Lig belirtilmemişse yalnız verisi olanlar sıralanır ve bu söylenir.
- **Takım:** "en çok koşan takım / koşu sıralaması" → `takim_kosu` lig sıralaması (lig yoksa PL + not);
  `team_metrics`'e `distance`, `sprints` ölçütleri (lig sırasıyla); `team_leaders`'a mesafe/sprint/hız.
- **Oyuncu:** "X son maçta kaç km koştu", "X'in en yüksek hızı" → `mac_istenen` + sezon cevabı fiziksel alanları gösterir;
  PL dışı oyuncuda "bu oyuncunun liginde koşu verisi yok (yalnız Premier Lig)". Takip edilmeyen yarışma
  (ör. Şampiyonlar Ligi) için mevcut "takip edilmiyor" cevabı.
- **Kalıplar:** `ISTENEN_STAT` ve konu desenleri: koşu mesafesi, km, koştu/koşan, sprint, en hızlı, sürat, hız.
- **Niyet modeli:** `veri_uret`'e koşu şablonları; eski model yedeklenir, yeniden eğitilir.
  Ölçüt: geliştirme 30/30, macro-F1 ≥ 0,80.

## 6. Test ve kabul

- **Birim:** sıfır kuralı (mesafe var/yok, eksik sprint = 0, eksik hız null, oynamayan yedek null); loader sütunları;
  profil 90 dk + en yüksek hız = max + yüzdelik; `takim_kosu` (verisiz maç dışarıda, sıra, son 5, sezon düşüşü);
  asistan kalıpları, PL dışı ret, sıralama. Mevcut testlerin hepsi yeşil kalır.
- **Gerçek veri:** bir takımın birkaç maç toplamı SQL ile çapraz kontrol; bir oyuncunun maç profilinden çıkan
  90 dk mesafe FotMob sezon `per90` ile karşılaştırılır (yakın olmalı).
- **Arayüz:** profil (Saka), `/karsilastir` (Saka – bir Süper Lig oyuncusu), `/rakip` (Arsenal + PL dışı takım);
  TR/EN; telefon görünümü kullanıcıda.
- **Bitiş:** commit + push (`kosu-verisi`), 8.8 gerçek kullanım ölçüm tabanı yeniden konur (kullanıcı onaylı;
  2026-11-07 22:29 tabanından sonra 0 kayıt vardı).

## 7. Kabul notları (2026-11-09)

- **Veri:** ENG1 2025/26 341/380, 2026/27 99/99 maçta koşu verisi. 90 dk mesafe FotMob sezon `per90` ile ortalama %0,95 farklı (185 oyuncu).
- **Veri dakikası (son inceleme düzeltmesi):** 15 dk'dan kısa girişler koşu hesabına girmez; koşu verisi 270 dk altındaysa 90 dk değeri yok; yüzdelik grubu koşu verisi olan dakikaya (≥450) göre. Sonuç: 12 ayda 14 km/90 üstü 0 (önce 73), <450 dk veriyle yüzdelik 0 (önce 97).
- **Lig değiştiren oyuncu / küme düşen takım:** şu anki ligi koşu verisi olan lig değilse "son maç" ve lig sırası verilmez, "yalnız Premier Lig" notu (Premier Lig'deki son maçı ayrıca yazılır).
- **Liste:** koşuya göre liste havuzu yalnız koşu verisi olan ligdeki oyuncular; lig/bölge bunu dışlıyorsa liste verilmez.
- **Niyet modeli:** koşu soruları kapsam dışından çıkarıldı; `sablon_bol` artık niyet başına tohumla (bir niyete şablon eklemek diğerlerinin test kümesini değiştirmez). Ensemble macro-F1 0,809, geliştirme 30/30 (no 7 etiketi out_of_scope → team_analysis). Eski 0,828 farklı bölmeyle ölçülmüştü, birebir kıyaslanamaz.
- **Kabul soruları:** Saka son maç km; PL'de en çok koşan orta sahalar; Arsenal maç başı km (119,4, 2./20); en çok koşan takım (Fulham = Arsenal 119,4); Süper Lig'de en hızlı oyuncu → liste yok, not; Saka–Ødegaard koşu karşılaştırması.
- **Ertelenen küçükler:** PL dışı kulübün takım lideri cevabında not; maç profili fiziksel grubunda kaynak notu; rakip kartında "bizim takım" sezon etiketi; `_sezonda_kosu_var` satır seçimi; `takim_kosu` boş tarih/lig korumaları; kalıp genişliği ("hücum hızı", "en hızlı gelişen"); asistanda sprint mesafesi km/arayüzde m; 12 ayda küme düşen takım oyuncularının kendi aralarında koşu yüzdeliği.
