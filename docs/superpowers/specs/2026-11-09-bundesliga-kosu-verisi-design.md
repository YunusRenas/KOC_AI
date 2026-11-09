# Bundesliga ve 2. Bundesliga koşu verisi — tasarım

Tarih: 2026-11-09 · Durum: uygulandı (2026-11-09; telefon görünümü kullanıcı kontrolünde) — yaklaşım A · Dal: `kosu-bundesliga` (`kosu-verisi` üstünde)

## 1. Amaç ve kapsam

Premier Lig koşu verisinin (spec 2026-11-08) Bundesliga (GER1) ve 2. Bundesliga (GER2) oyuncuları için de görünmesi:
oyuncu profili, karşılaştırma, oyuncu keşfi (sıralama) ve rakip analizi (takım).

**Kaynak:** bundesliga.com oyuncu sayfası (`https://www.bundesliga.com/en/player/<slug>`), sunucuda hazır HTML,
gömülü Angular durumu `<script id="ng-state">`. robots.txt genel botlara açık (yalnız `/de_old/`, `*.php`, `*.jsp`
ve bazı adlı botlar kapalı). Oyuncu listesi: `https://www.bundesliga.com/sitemaps/en/sitemap-player.xml` (4057 adres).

**Kaynağın verdiği (yalnız bu sezon, sezon toplamı):** `distanceCovered` (km), `sprints`, `intensiveRuns`,
`maximumSpeed` (km/s), `matchesPlayed`. Oyuncu nesnesi: DFL kimliği (`DFL-OBJ-…`), ad (`names.full`),
doğum tarihi (`birth.date`), kulüp (`club.externalClubIds.dflDatalibraryClubId`), sezon → yarışma
(`seasons[<DFL-SEA>].competitions`: `DFL-COM-000001` Bundesliga, `DFL-COM-000002` 2. Bundesliga).
Örnek (2026-11-08): Kane 9 maç 89,3 km, 34 sprint, 318 yoğun koşu, 32,09 km/s; Kumbedi (GER2) 7 maç 73,6 km.

**Vermediği:** dakika, maç maç değer, geçmiş sezon, koşu temposunda mesafe, sprint mesafesi.

**Kapsam dışı:** asistan (8.8 gerçek kullanım ölçümü bitince ayrı iş), benzer oyuncu modeli, taktik kuralları,
Bundesliga lig sıralama sayfaları (liste JS ile yükleniyor, HTML'de yok).

## 2. Toplayıcı — `backend/ingest/bundesliga/`

1. Site haritası indirilir (önbellek 6 gün).
2. **Ön eşleştirme (istek sayısını sınırlar):** bizim GER1/GER2 kulüplerindeki aktif oyuncular
   (`core.players.is_active`, `current_club_id → clubs.competition_key ∈ {GER1, GER2}`) adlarından slug üretilir
   (`normalize_name` + boşluk → `-`); site haritasındaki slug'larla birebir ya da yüksek benzerlikle (rapidfuzz,
   ≥ 90) eşleşen adresler çekilir (~1100 sayfa). Eşleşmeyen aktif oyuncular sayılıp rapora yazılır.
3. Sayfa çekimi `PoliteHttpClient(min_delay=3.0)`, `max_age` 6 gün (haftalık güncelleme tazeler).
4. **Ayrıştırma** (`parsers.py`): `ng-state` JSON → oyuncu nesnesi (`id` = DFL-OBJ ve `names` olan sözlük) + istatistik
   nesnesi (`distanceCovered`, `matchesPlayed` … anahtarlı `{"value": x}` sözlüğü). Lig: güncel sezonun
   `competitions` anahtarlarından `DFL-COM-000001` → GER1, `DFL-COM-000002` → GER2 (ikisi de varsa oyuncunun kulübünün
   bizim kayıttaki ligi). Sezon etiketi `"2026-2027"` → `"2026/2027"`.
5. **Kimlik doğrulama:** sayfadaki doğum tarihi bizim `date_of_birth` ile aynı değilse eşleşme atılır. `matchesPlayed`
   0 ise satır yazılmaz. Ayrıştırılamayan sayfa `ParseError` → çalışmada `items_failed`.
6. Ham sonuç parquet anlık görüntüsü: `data_lake/parquet/bundesliga/physical/date=YYYY-MM-DD/<LIG>.parquet`.

## 3. Depolama — `core.player_season_stats` (şema değişmez)

Satır: `source = 'bundesliga'`, `league_ref ∈ {GER1, GER2}`, `season = '2026/2027'`, `minutes` = bizim FotMob
dakikası (aşağıda), `stats` (FotMob koşu anahtarlarıyla, mevcut ekranlar okuyabilsin):

| Anahtar | value | per90 | pct90 |
|---|---|---|---|
| `physical_metrics_distance_covered` | toplam metre (km × 1000) | metre / 90 dk | yüzdelik |
| `physical_metrics_number_of_sprints` | toplam | / 90 dk | yüzdelik |
| `physical_metrics_intensive_runs` (yeni) | toplam | / 90 dk | yüzdelik |
| `physical_metrics_topspeed` | sezonun en yüksek hızı (km/s) | = value | yüzdelik |

Ayrıca `matches_played` (kaynaktaki maç sayısı) ve `dfl_id`.

- **Dakika:** aynı oyuncunun aynı lig + sezondaki FotMob dakikası: önce `core.player_season_stats` (source fotmob,
  aynı league_ref ve sezon) `minutes`, yoksa `core.match_player_stats` toplamı. Dakika < 270 → `per90` ve `pct90` null.
- **Yüzdelik:** lig + mevki grubu (`core.players.position`), dakikası ≥ 450 olanlar arasında, en az 5 kişi; en yüksek
  hızda değer `value`. Yükleyici her çalışmada bu kaynağın satırlarını baştan yazar (silip ekler).

## 4. Gösterim

### 4.1 Oyuncu profili (`players_v2_routes.get_player` → `current_season`)

- FotMob satırında `physical_metrics_distance_covered` yoksa, aynı sezonun `bundesliga` satırındaki
  `physical_metrics_*` anahtarları `current_season.stats`'a eklenir; `current_season.physical_source = "bundesliga"`.
- `frontend/src/lib/stats.js` `FIZIKSEL` listesine `physical_metrics_intensive_runs` eklenir (90 dk, adet).
- "Fiziksel" bölümünün altında `physical_source` varsa not: "Kaynak: bundesliga.com sezon toplamı; 90 dk değeri
  FotMob dakikasıyla." (TR/EN). Maç maç tablo (`KosuMaclari`) veri olmadığı için kendiliğinden görünmez.

### 4.2 Karşılaştırma (`/players/{id}/profile-12m`)

- 12 aylık `stats`'ta `distance` / `sprints` / `top_speed` yoksa ve oyuncunun en yeni `bundesliga` satırı varsa:
  `distance = {p90, percentile, source: "bundesliga"}`, `sprints` aynı, `top_speed = {p90: None, value, percentile,
  source: "bundesliga"}` eklenir (yüzdelik o satırın `pct90`'ı).
- Hücrede `source` varsa küçük etiket "sezon toplamı (Bundesliga)". `noDataShort` metni "koşu verisi yok" olur
  ("(yalnız Premier Lig)" kalkar; TR/EN).

### 4.3 Oyuncu keşfi (`/kesif`, `POST /api/v2/recommend`)

- `recommend_routes` sezon istatistiği sorgusu: FotMob satırının `stats`'ı + aynı oyuncunun en yeni `bundesliga`
  satırının `physical_metrics_*` anahtarları (FotMob'da yoksa) birleştirilir. Mevcut `sort_stat` / `sort_per90`
  yolu (`stat_degeri`, 270 dk şartı) değişmeden çalışır.
- `DiscoverPage`: "Sırala" seçimi — genel puan (varsayılan, parametre yok), koşu mesafesi (90 dk:
  `sort_stat=physical_metrics_distance_covered&sort_per90=1`), sprint (90 dk), en yüksek hız
  (`sort_stat=physical_metrics_topspeed`). Adres çubuğunda saklanır. Koşuya göre sıralanınca satırda değer
  ("11,8 km / 90 dk", "34,2 km/s") ve liste başında not: "Koşu verisi yalnız Premier Lig, Bundesliga ve
  2. Bundesliga'da var."

### 4.4 Rakip analizi (`takim_kosu.takim_kosu`, `/opponent/{id}/physical`)

- Kulübün ligi GER1/GER2 ise (ve maç bazında koşu verisi yoksa) sezon toplamlarından:
  `km_per_match = Σ(kulübün oyuncularının distance) / kulübün bu sezon oynadığı lig maçı (core.team_matches,
  sonuç dolu)`; `sprints_per_match` aynı. Kulüp-oyuncu bağı: `core.players.current_club_id`.
- Sıra aynı ligin kulüpleri arasında; `last5 = []`; çıktıya `basis: "season_totals"`. Rakip kartı açıklaması:
  "sezon toplamından; sezon içinde kulüp değiştiren oyuncunun koşusu yeni kulübüne yazılır" (TR/EN).
- `KOSU_LIGLERI` (takim_kosu) maç bazındaki veri için `{"ENG1"}` kalır; sezon toplamı ligleri
  `SEZON_KOSU_LIGLERI = {"GER1", "GER2"}`.

## 5. Haftalık zincir ve doğrulama

- `ingest/pipeline.haftalik`: FotMob adımlarından sonra (match_profile ve profile_12m'den önce) "bundesliga koşu"
  adımı (`_guvenli`). Yaklaşık 1 saat.
- `ingest/dogrula`: BİLGİ satırı "bundesliga koşu: GER1 N oyuncu, GER2 M oyuncu; aktif oyuncu eşleşmesi %X".
  %85'in altı UYARI.

## 6. Test ve kabul

- **Birim:** ayrıştırıcı — kaydedilmiş gerçek sayfa kesitleri (Kane, Jatta, Kumbedi; gzip fixture); slug ön eşleştirme;
  doğum tarihi tutmayınca atma; 0 maç yazılmaz; 90 dk (270 dk altı yok), yüzdelik (≥450 dk, ≥5 kişi, en yüksek hız
  value); profil/12 ay ekleme (FotMob'da koşu varsa eklenmez); keşif birleştirme ve sıralama; takım toplamı ve sıra.
- **Gerçek veri:** ilk tam çekim; aktif GER1/GER2 eşleşmesi ≥ %85; 3 oyuncuda site değeri = veritabanı; bir takımın
  maç başı km'si elle hesapla aynı.
- **Arayüz:** Kane profili, `/karsilastir` Kane – Saka, keşifte en yüksek hıza göre sıralama, bir Bundesliga rakibi;
  TR/EN; telefon görünümü kullanıcıda.
- **Kurallar:** asistan koduna dokunulmaz (8.8 ölçümü). Her görev commit + push (`kosu-bundesliga`).

## 7. Kabul notları (2026-11-09)

- Gerçek çekim: GER1 406, GER2 396 oyuncu; doğrulama paydası bu sezon ligde FotMob dakikası olan aktif oyuncular → GER1 %99, GER2 %98.
  Site değeri = DB (Kane 89,3 km / 34 sprint / 318 yoğun koşu / 32,09 km/sa); Kane 11,2 km/90 (715 dk, 9 maç).
- 90 dk: dakika ve maç sayısı FotMob maç istatistiklerinden; bizdeki maç sayısı kaynaktan azsa 90 dk yok. Dakika < 270 ise
  profilde değer "(sezon toplamı)" etiketiyle.
- Sayfa, bu sezon oynamamış oyuncuya eski sezonun toplamını gömebiliyor (Lochoshvili 33 maç): yalnız veri adresindeki sezon
  kimliği yürüyen sezon olan ve oyuncunun bu sezonki ligine ait toplam alınır.
- Bazı sayfalar (Erlein, Copado) bu sezonu yalnız tarayıcıda `wapp.bapi.bundesliga.com` JSON'undan yüklüyor; spec dışı kaynak,
  kullanılmadı (oynayanların %1–2'si).
- **Takım koşusu (kullanıcı kararı, §4'teki "şu anki kulüp toplamı"nın yerine):** Σ oyuncunun dakika başı koşusu × o takımda
  oynadığı dakika ÷ kapsam ÷ maç; kapsam < %80 → değer yok; kartta "veri kapsamı %x". Sonuç 113,9–124,7 km/maç
  (Bayern 124,7 elle doğrulandı).
- 8.8 ölçüm dondurması: asistan Bundesliga koşusunu görmez (birleştirme yalnız web uçlarında; asistan davranışı değişmedi).
  Asistanın Bundesliga koşusu 8.8 bitince ayrı iş.
- Toplayıcı yarım çekimde (sayfa hatası > %10 ya da aynı sezonda önceki görüntünün %80'inden az) anlık görüntü yazmaz.
- Gözlem (bu işin dışı): profil "Bu sezon" kutusu FotMob sezon sayfasından, maç verisinin gerisinde kalabiliyor (Kane 445 dk / maç verisi 715 dk).
