# Proaktif uyarılar ve brifing (Aşama 8.6) — Tasarım

Tarih: 2026-10-29 · Durum: kullanıcı onayı bekliyor

## 1. Amaç ve kapsam

Koç uygulamayı açtığında, sormadan, **ilgilendiği oyuncularda son güncellemeden beri ne değiştiğini** görsün.
Bugün izleme listesi uyarıları (sakat, sözleşme bitiyor, kadroda yok, değer değişti) sadece İzleme listesi
sayfasında ve sadece *anlık durum* olarak var; "ne değişti?" sorusunu cevaplayan, okundu bilgisi olan bir
yer yok.

Kullanıcı kararları (2026-10-29):
- **İçerik:** önce **izleme listesi**, sonra **kendi kadrom** (sıradaki maç ve keşif bu aşamada yok).
- **Yer:** açılış sayfası değişmez; kenar menüde **rozetli "Brifing"** öğesi (okunmamış olay sayısı).
- **Olay günlüğü:** değişiklikler olay olarak kaydedilir, okundu/okunmadı tutulur, geçmiş listede kalır
  (anlık durum yaklaşımı reddedildi).
- **10 olay türü** (bölüm 4) olduğu gibi kabul edildi.
- **Günlük hafif güncelleme:** her sabah sadece izleme listesi + kendi kadro oyuncuları güncellenir
  (haftalık tarama brifingi haftada 6 gün boş bırakırdı).
- **Yaklaşım: fotoğraf karşılaştırma** (her oyuncunun durum fotoğrafı saklanır, yenisiyle karşılaştırılır);
  geçmiş tablolarından türetme ve yükleyici içinde yakalama reddedildi.
- Claude API yok; her metin iki dilli (TR/EN), kural + şablon.

Kapsam dışı: sıradaki maç / keşif bölümleri, olay türüne göre filtre, olay silme, asistana "brifingimi göster"
sorusu, uygulama dışı bildirim (Windows bildirimi, e-posta; Aşama 10'da düşünülebilir).

## 2. Veri akışı

```
06:00 (ya da API açılınca kaçırıldıysa)        Pazartesi 02:00 (mevcut haftalık zincir)
        │                                                │
  hafif güncelleme (izleme + kadrom)               tüm ligler taranır
        │                                                │
        └──────────────► olay üretici ◄──────────────────┘
                          │  fotoğraf(eski) ↔ fotoğraf(yeni) → olaylar
                          ▼
             core.player_events  ──►  GET /api/v2/briefing  ──►  /brifing sayfası + menü rozeti
```

1. **Hafif güncelleme** (`briefing.guncelle`): hedef oyuncular = izleme listesi ∪ kendi kulübün şu anki kadrosu
   (tipik 40–60 oyuncu).
   - Transfermarkt: bu oyuncuların kulüplerinin kadro sayfaları (kulüp, sözleşme, değer, aktiflik) ve oyuncu
     başına sakatlık sayfası (`transfermarkt.collect_injuries`).
   - FotMob: oyuncu sayfaları (`fotmob.collect_players`; son maçlar, reyting, dakika).
   - Mevcut nazik hız sınırları (`PoliteHttpClient`, TM 3 sn, FotMob 2 sn).
   - Yükleme mevcut lig bazlı yükleyicilerden geçer. Oyuncu listesiyle çalışan bir yükleme yolu gerekirse
     plan aşamasında en az değişiklikle eklenir.
   - Çalıştırma kaydı mevcut `runs` tablosuna yazılır (kaynak `hafif`); hangi oyuncuların başarıyla
     güncellendiği de kaydedilir.
2. **Zamanlama:** API açılışında (`api.py` yaşam döngüsü) bir arka plan zamanlayıcısı (APScheduler
   `BackgroundScheduler`, Europe/Istanbul) her gün 06:00'da hafif güncellemeyi çalıştırır. API açılırken son
   başarılı hafif güncelleme 06:00'dan önceyse (bugün yapılmamışsa) bir kez hemen çalıştırır. Aynı anda iki
   çalıştırma olmaz (kilit). Haftalık tarama değişmeden `ingest.scheduler` / elle çalışır; zincirin sonuna
   olay üretici adımı eklenir.
3. **Olay üretici** (`briefing.uretici`): tüm aktif oyuncuların yeni fotoğrafını veritabanından kurar, eski
   fotoğrafla karşılaştırır, olayları yazar, fotoğrafı günceller. Hafif güncellemede başarısız olan
   oyuncular karşılaştırılmaz (fotoğrafları da güncellenmez). Tüm oyuncular için çalışır; izleme listesine
   sonradan eklenen bir oyuncunun yakın geçmişteki olayları da görünür.
4. **Kendi takım sunucuda:** bugün yalnız tarayıcıda (`localStorage["koc-takimim"]`). Hafif güncellemenin
   kadroyu bilmesi için sunucuda da tutulur; arayüz takım değişince ve açılışta sunucudakiyle farklıysa gönderir.

## 3. Veri modeli (migration `020_briefing.sql`)

- `core.player_snapshot` — oyuncu başına son fotoğraf:
  `player_id` (PK), `taken_at`, `club_id`, `contract_until`, `is_active`, `market_value_eur`,
  `injury_key` (açık sakatlığın kimliği: başlangıç tarihi + ham metin; yoksa NULL), `injury_until`,
  `form_state` (`normal` | `high` | `low` | NULL: yetersiz maç), `minutes_state` (`regular` | `lost` | NULL).
- `core.player_events` — olay günlüğü:
  `id` (bigserial), `player_id`, `type`, `happened_on` (date), `created_at`, `details` (jsonb: cümle için
  sayılar/adlar), `dedup_key` (UNIQUE: aynı olay iki kez yazılmaz; ör. `injury:<player>:<injury_key>`).
- `core.briefing_state` — sahip başına durum:
  `owner` (PK, şimdilik `local`), `my_club_id`, `read_upto` (okunan son olay id'si), `updated_at`.

Olaylar silinmez; brifing son 30 günü gösterir.

## 4. Olay kuralları

Her kural saf bir fonksiyondur: `(eski_fotograf, yeni_fotograf, ek_veri) → olay | None`.

| # | `type` | Koşul | `happened_on` / `details` |
|---|---|---|---|
| 1 | `injury_new` | yeni `injury_key` dolu ve eskisinden farklı | sakatlık başlangıcı; tür, bölge, tahmini dönüş |
| 2 | `injury_return` | eski `injury_key` dolu, yeni boş | güncelleme günü; sakatlığın sürdüğü gün |
| 3 | `injury_extended` | aynı `injury_key`, `injury_until` ≥ 7 gün ileri | güncelleme günü; eski/yeni dönüş tarihi |
| 4 | `club_change` | `club_id` farklı (ikisi de dolu) | güncelleme günü; eski/yeni kulüp, varsa bonservis (`player_transfers`) |
| 5 | `contract_extended` | aynı kulüp, `contract_until` ileri kaydı | güncelleme günü; eski/yeni bitiş |
| 6 | `contract_expiring` | kalan gün eskide > 183, yenide ≤ 183 (≥ 0) | güncelleme günü; bitiş tarihi |
| 7 | `inactive` | `is_active` true → false | güncelleme günü |
| 8 | `value_change` | `abs(yeni/eski − 1) ≥ 0,10` | güncelleme günü; eski/yeni değer, yüzde |
| 9 | `form_up` / `form_down` | `form_state` normal → high / low | son maç günü; son 5 ve sezon ortalaması |
| 10 | `minutes_lost` | `minutes_state` regular → lost | son maç günü; son 3 maç dakikaları |

- **Form durumu:** sezonda 45+ dk oynadığı en az 8 maç yoksa NULL. Son 5 maç (45+ dk) reyting ortalaması −
  sezon ortalaması ≥ +0,6 → `high`, ≤ −0,6 → `low`, değilse `normal`.
- **Süre durumu:** takımın son 3 maçından önceki 5 maçının en az 4'ünde 60+ dk → düzenli; o halde son 3
  takım maçının hiçbirinde 60+ dk yoksa `lost`, varsa `regular`. Takım maçları kulübün maç listesinden
  alınır (oyuncu kadroda yoksa satırı olmaz). Önceki 5 maçta düzenli değilse NULL.
- **Eşik ayarı (9–10):** uygulamadan önce son bir yılın verisinde haftalık olay sayıları ölçülür. 50 kişilik
  tipik bir listede haftada ~5'ten fazla form/süre olayı çıkıyorsa eşik sıkılaştırılır; sonuç kullanıcıya
  gösterilir.
- Önem sırası (aynı gün içinde): sakatlık (1–3) → kulüp/sözleşme/aktiflik (4–7) → değer (8) → form/süre (9–10).

## 5. Hata durumları

- **İlk çalıştırma:** `player_snapshot` boşsa yalnız fotoğraflar yazılır, olay üretilmez.
- **Güncellemesi başarısız oyuncu:** karşılaştırılmaz; brifingde "Bugünkü güncelleme tamamlanamadı (06:00)"
  notu (son çalıştırmanın durumu `runs` tablosundan).
- **Güvenlik kontrolü:** bir çalıştırmada karşılaştırılan oyuncuların %20'sinden fazlası `inactive` ya da
  `club_change` üretirse (kaynak sayfa boş/bozuk gelmiş olabilir) o türdeki olaylar o çalıştırmada yazılmaz,
  fotoğrafın ilgili alanları güncellenmez, kayda uyarı düşülür.
- **Bilgisayar kapalıydı:** API açılınca kaçırılan hafif güncelleme yapılır. API kapalıyken brifing zaten
  açılmaz; açılınca eldeki olaylarla gelir, güncelleme arka planda sürer.
- **Hafif güncelleme ile haftalık tarama çakışırsa:** hafif güncelleme o gün atlanır (haftalık zaten hepsini
  günceller).

## 6. API

Yeni dosya `backend/briefing_routes.py` (router `api.py`'de eklenir).

- `GET /api/v2/briefing` →
  ```json
  {"ok": true, "my_club": {"id": 141, "name": "Fenerbahçe"},
   "last_refresh": {"at": "2026-10-30T06:12:00+03:00", "status": "ok"},
   "read_upto": 1234,
   "watchlist": [{"id": 1240, "type": "injury_new", "happened_on": "2026-10-30",
                  "player": {"id": 3988, "name": "Kerem Aktürkoğlu"}, "details": {...}}],
   "squad": [ ... ]}
  ```
  Son 30 gün, her bölüm önce okunmamış (`id > read_upto`), sonra tarih, sonra önem sırası. Bir oyuncu hem
  izleme listesinde hem kadrodaysa yalnız izleme listesi bölümünde çıkar. Kadro bölümü: kulübü kendi
  kulübüm olan ya da `club_change` ile kendi kulübümden ayrılan/gelen oyuncular.
- `GET /api/v2/briefing/unread` → `{"count": 5}` (menü rozeti; aynı kapsam).
- `POST /api/v2/briefing/read` `{"upto": 1240}` → `read_upto` ileri alınır (geri alınmaz).
- `PUT /api/v2/briefing/my-club` `{"club_id": 141 | null}`.

## 7. Arayüz

- **Kenar menü:** Asistan'ın altında "Brifing" (`/brifing`), yanında okunmamış sayısı; 0 ise rozet yok.
  Sayı açılışta, pencereye dönüldüğünde ve 5 dakikada bir yenilenir (react-query).
- **Sayfa `/brifing`:** başlık + "Son güncelleme: bugün 06:12" (başarısızsa not). Bölümler "İzleme listem",
  "Kadrom (Fenerbahçe)"; her birinde "Yeni" ve "Önceki günler". Satır: tür simgesi, oyuncu adı (profile
  bağlantı), tek cümle, göreli tarih.
- **Okundu:** sayfa açılıp liste geldiğinde görünen en büyük olay id'siyle `POST /read`; rozet sıfırlanır.
  "Yeni" etiketleri o ziyaret boyunca kalır (sayfa açılışındaki `read_upto` ile hesaplanır).
- **Boş durumlar:** takım seçili değil → "Kadro olaylarını görmek için takımını seç" + seçme; izleme listesi
  boş → Oyuncu ara bağlantısı; olay yok → "Son 30 günde değişiklik yok".
- **Metinler:** cümleler `i18n/{tr,en}.js` içinde `briefing.event.<type>` şablonlarıyla `details`'ten kurulur
  (izleme listesi uyarılarıyla aynı desen); Türkçe ekler mevcut yardımcılarla.
- `useMyTeam` takım değişince `PUT /my-club` gönderir.
- 390 px'de tek sütun, yatay taşma yok; klavye ile gezilebilir.

## 8. Test

- **Kurallar:** her olay türü için birim testleri (tetiklenir / tetiklenmez / sınır değerleri; ilk çalıştırma;
  güvenlik kontrolü; tekrar yazmama).
- **Fotoğraf kurma:** küçük veritabanı fikstürüyle form ve süre durumları.
- **Uçtan uca (veritabanı):** fotoğraf → değişiklik → olay → `GET /briefing` → `POST /read` → `unread` = 0.
- **Zamanlayıcı:** kaçırılan çalıştırma kararı (saf fonksiyon: son çalıştırma zamanı + şimdi → çalıştır mı).
- **Arayüz:** i18n şablon testi (TR/EN, her tür), eslint + build, tarayıcıda deneme (gerçek veriyle bir
  hafif güncelleme çalıştırılıp brifing sayfası).
