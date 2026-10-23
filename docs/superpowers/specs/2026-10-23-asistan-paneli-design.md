# Asistan paneli (Aşama 8.5) — Tasarım

Tarih: 2026-10-23 · Durum: kullanıcı onayı bekliyor

## 1. Amaç ve kapsam

Asistanın beyni (8.1 araçlar, 8.2 niyet modeli, 8.3 cevap şablonları, 8.4 taktik motoru) hazır ama arayüzden
ulaşılamıyor: API ucu da paneli de yok. Bu aşama asistanı **her sayfadan Ctrl+K ile açılan, bulunduğun sayfayı
bilen** bir yan panel olarak uygulamaya bağlar; cevaplara 👍/👎 verilebilir, anlaşılmayan sorular kaydedilir ve
modeli iyileştirmek için Veri sağlığı sayfasında görünür.

Kullanıcı kararları (2026-10-23):
- **Sağdan açılan yan panel** (ortada kutu ve ayrı sayfa reddedildi): sayfa görünür kalır, takip soruları rahat.
- **Sohbet geçmişi tarayıcıda** (son 50 mesaj, "Yeni sohbet" ile temizlenir); sunucuda geçmiş hesaplar gelince (10. aşama).
- **Sayfa bağlamı otomatik + görünür etiket** ("📍 Vedat Muriqi ✕"): asistan neyi varsaydığını hep gösterir.
- **Kayıtlar Veri sağlığı sayfasında** ayrı bölüm (ayrı "karne" sayfası yok).
- **👎'de hızlı nedenler + isteğe bağlı not** (atlanabilir).
- **Yaklaşım A:** bağlam tarayıcıda, sunucu her soruyu bağımsız işler (sunucu oturumu ve websocket reddedildi).
- Claude API yok, veri dışarı çıkmaz (8. aşama kararı); her metin iki dilli (TR/EN).

Kapsam dışı: proaktif uyarılar ve sabah brifingi (8.6), eksik FotMob verileri (8.7), kör sınav (8.8),
sesli komut, cevabın akarak yazılması, sunucuda sohbet geçmişi, kayıtları dışa aktarma düğmesi.

## 2. Arka uç

Yeni dosya `backend/assistant_routes.py` (router `api.py`'de diğerleri gibi eklenir).

### 2.1 `POST /api/v2/assistant/ask`

İstek:
```json
{"question": "sakatlıkları ne?",
 "context": {"lang": "tr", "my_club_id": 140,
             "page": {"type": "player", "id": 123, "label": "Vedat Muriqi"},
             "player_id": 456, "club_id": null, "resolve": {"irfan can": 3986}}}
```
- `page.type`: `player` (`id`), `club` (`id`; Rakip sayfası), `players` (`ids`: iki oyuncu; Karşılaştırma sayfası).
  Etiket kapalıysa `page` gönderilmez.
- `player_id` / `club_id`: bir önceki cevabın döndürdüğü sohbet bağlamı ("onun yedeği").
- `resolve`: belirsiz bir ad için kullanıcının seçtiği aday (mevcut `asistan.sor` biçimi).
- Doğrulama: `question` boş olamaz, en fazla 500 karakter; `lang` yalnız `tr`/`en` → aksi halde 422.

Cevap:
```json
{"ok": true, "log_id": 812,
 "answer": {"text": "...", "items": [...], "link": "...", "suggestions": [...], "choices": [...]},
 "status": "ok", "intent": "injury_history", "confidence": 0.97,
 "context": {"lang": "tr", "my_club_id": 140, "player_id": 123}}
```
- `answer` olduğu gibi mevcut `cevap.cevapla(c, dil, soru)` çıktısıdır; şablonlara dokunulmaz.
- Dönen `context` bir sonraki soruyla geri gönderilir (`page` ve `resolve` içermez).
- `log_id`: kayıt yazılamadıysa `null` (👍/👎 düğmeleri o cevapta gizlenir).

**Bağlam birleştirme** (`baglam_kur(context)`, saf fonksiyon, testli) — `asistan.sor`'a giden bağlamı kurar:
1. Sorunun içinde ad geçiyorsa her zaman o kullanılır (bu zaten `sor` içinde: önce varlıklar, sonra bağlam).
2. `page` varsa aynı türdeki sohbet bağlamının **yerine geçer**: `player` → `player_id`, `club` → `club_id`,
   `players` → `player_ids` (iki oyuncu). Etiket ekranda göründüğü için varsayım hep görünürdür.
3. `page` yoksa (etiket ✕ ile kapatıldı ya da sayfanın etiketi yok) sohbet bağlamı kullanılır.

`asistan._oyuncu_listesi`'ne küçük ekleme: soruda oyuncu yoksa ve bağlamda `player_ids` varsa onlar
(Karşılaştırma sayfasında "hangisi daha iyi?" iki oyuncuyu karşılaştırır); yoksa bugünkü gibi `player_id`.

### 2.2 `POST /api/v2/assistant/feedback`

```json
{"log_id": 812, "rating": -1, "reason": "wrong_number", "note": "gol sayısı 12 olmalı"}
```
- `rating`: `1` ya da `-1`. `reason` (yalnız −1'de, isteğe bağlı): `misunderstood` | `wrong_number` | `incomplete` | `other`.
  `note` isteğe bağlı, en fazla 500 karakter.
- Aynı kayda ikinci kez gönderilirse öncekinin yerine geçer (son tıklama geçerli). Bilinmeyen `log_id` → 404.

### 2.3 `GET /api/v2/assistant/stats?days=30`

`days` 1–365 (varsayılan 30). Cevap:
```json
{"days": 30,
 "summary": {"questions": 140, "understood_pct": 0.88, "thumbs_up": 31, "thumbs_down": 6, "avg_ms": 210},
 "unclear": [{"question": "...", "at": "...", "intent": "...", "confidence": 0.41, "kind": "unclear"}],
 "thumbs_down": [{"question": "...", "at": "...", "intent": "...", "reason": "wrong_number", "note": "..."}]}
```
- `understood_pct`: durumu `unclear` olmayan soruların payı (soru yoksa `null`).
- `unclear`: son 20 kayıt; `kind` = `unclear` (model emin değil) ya da `need_entity` (anlaşıldı ama oyuncu/kulüp yok).
- `thumbs_down`: 👎 alan son 20 kayıt.

### 2.4 Veritabanı: `migrations/018_assistant_log.sql`

```sql
CREATE TABLE core.assistant_log (
    id          BIGSERIAL   PRIMARY KEY,
    owner       TEXT        NOT NULL DEFAULT 'local',   -- hesaplar gelince (10. aşama) kullanıcı kimliği
    question    TEXT        NOT NULL,
    lang        TEXT        NOT NULL,
    page        TEXT,                                   -- "player:123", "club:140", "players:1,2"
    intent      TEXT,
    confidence  REAL,
    status      TEXT        NOT NULL,                   -- ok, unclear, need_entity, ambiguous, not_found, tool_error, ...
    tool        TEXT,
    ms          INTEGER     NOT NULL,
    rating      SMALLINT,                               -- 1 / -1 / NULL
    reason      TEXT,
    note        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON core.assistant_log (created_at DESC);
```
Cevabın tamamı saklanmaz (özet yeter). Kayıtlar kendi Postgres'imizde kalır.

### 2.5 Açılış ve hatalar

- API açılırken niyet modeli **arka planda** yüklenir (`asistan.tahminci()`, ayrı iş parçacığı) — ilk soru beklemez,
  API'nin açılması da gecikmez. Testlerde kapalı: `KOC_ASISTAN_ONYUKLE=0` (tests/conftest.py ayarlar).
- Kayıt yazılamazsa (veritabanı hatası) soru yine cevaplanır, `log_id: null`, hata sunucu günlüğüne yazılır.
- Araç hata verirse mevcut `tool_error` cevabı döner. `sor` beklenmedik bir istisna atarsa 500 yerine
  `status: "error"` ve iki dilli "Bir hata oldu, tekrar dener misin?" cevabı (kayda `status = error`).

## 3. Panel (arayüz)

Klasör `frontend/src/assistant/`:

| Dosya | Görev |
|---|---|
| `AssistantPanel.jsx` | Yan panel: başlık ("Asistan", "Yeni sohbet", kapat), mesaj listesi, sayfa etiketi, soru kutusu |
| `Mesaj.jsx` | Tek cevap: metin, maddeler, "Sayfada aç →", öneri düğmeleri, seçenek düğmeleri, 👍/👎 |
| `useAsistan.js` | Mesajlar + bağlam durumu, gönderme, tarayıcıya kaydetme |
| `sayfaBaglami.js` | Adresten etiket: `/oyuncular/:id` → oyuncu, `/rakip?rakip=` → kulüp, `/karsilastir?ids=a,b` → iki oyuncu |

`Shell.jsx` paneli ve Ctrl+K dinleyicisini barındırır; `api/client.js`'e `assistantAsk`, `assistantFeedback`,
`assistantStats` eklenir.

**Açma/kapama:** Ctrl+K (Mac'te ⌘K) aç/kapa; üst çubukta asistan simgesi; Esc kapatır; açılınca imleç soru kutusunda,
kapanınca odak açan düğmeye döner. Geniş ekranda (≥1024px) sayfa sağdan ~400px daralır (panel sayfanın üstüne
binmez); dar ekranda/telefonda panel tam ekran.

**Sayfa etiketi:** soru kutusunun üstünde "📍 <ad> ✕". Adlar sayfanın zaten yüklediği React Query verisinden
(`["player", id]`, Rakip sayfasında `["opponent", id, son]`) okunur; veri henüz yoksa etiket ad gelince görünür (ek istek atılmaz).
✕ yalnız o sayfa için kapatır; sayfa değişince yeni etiket gelir. Etiketi olmayan sayfalarda etiket yok.

**Gönderme:** dil (`i18n.language`), kendi takım (`useMyTeam`), etiket ve son cevaptan dönen bağlam gönderilir.

**Cevap çizimi:**
- `text` paragraf; `items` etiket + ayrıntı listesi; `link` → "Sayfada aç →" (masaüstünde panel açık kalır,
  telefonda panel kapanır).
- `suggestions` düğme: tıklanınca o metni soru olarak gönderir.
- `choices` (belirsiz ad) düğme: aynı soruyu `resolve: {query: id}` ile yeniden gönderir.
- 👍/👎 (`log_id` varsa): 👎'de dört hızlı neden ("Soruyu yanlış anladı", "Rakam yanlış", "Cevap eksik", "Diğer")
  + isteğe bağlı not + "Gönder"; atlanabilir (yalnız 👎 da kaydedilir). Sonra "Teşekkürler".
- Beklerken "…" göstergesi; ağ hatasında "Bağlantı kurulamadı" + "Tekrar dene".

**Boş panel:** kısa karşılama + sayfaya göre örnek sorular (düğme):
- Oyuncu sayfası: "Sakatlık geçmişi", "Benzer ama daha ucuz oyuncular", "Son 10 maçta kaç gol attı?"
- Rakip sayfası: "Bu rakibe karşı nasıl oynamalıyım?", "Kilit oyuncuları kim?", "Duran toplarda tehlikeli mi?"
- Karşılaştırma sayfası: "Hangisi daha iyi?"
- Diğer: genel örnekler (oyuncu bulma, benzer oyuncu, sıradaki rakip).

**Geçmiş:** tarayıcıda (`localStorage`, anahtar `koc-asistan`): son 50 mesaj + bağlam; "Yeni sohbet" temizler.
Her okuma/yazma `try/catch` içinde; depolama kapalıysa panel çalışır, yalnız geçmiş kalmaz.

**İki dil ve erişilebilirlik:** tüm arayüz metinleri `i18n/{tr,en}.js` içinde `assistant.*`; panel `role="dialog"`,
mesaj listesi `aria-live="polite"`, tüm düğmeler klavyeyle kullanılabilir, simge düğmelerinde `aria-label`.

## 4. Veri sağlığı: "Asistan" bölümü

`DataHealthPage.jsx`'te "Ligler" ve "Çalışmalar"ın altına yeni `Panel`:
- Süre seçimi 7 / 30 / 90 gün (varsayılan 30).
- Özet şeridi: toplam soru, anlaşılma oranı, 👍, 👎, ortalama süre.
- "Anlaşılmayan sorular" tablosu (son 20): soru, tarih, en yakın tahmin + güven, tür (anlaşılmadı / eksik bilgi).
- "👎 alan cevaplar" tablosu (son 20): soru, niyet, neden (renkli küçük etiket), not, tarih.
- Boş durum: "Henüz soru yok — asistanı Ctrl+K ile açabilirsin."
- Başlık ve etiketler iki dilli; sorular yazıldıkları dilde gösterilir.

Model iyileştirme: anlaşılmayan sorular ayda bir (ya da yeterince birikince) veritabanından okunup eğitim
verisine eklenir ve niyet modeli yeniden eğitilir (elle, Claude ile). Dışa aktarma düğmesi yok.

Gizlilik notu: şimdilik `/veri`'yi açan herkes soruları görür (tek kullanıcı). 10. aşamada bu bölüm yalnız
yönetici hesabına açılacak.

## 5. Testler ve doğrulama

Arka uç (pytest):
- `baglam_kur`: etiket sohbet bağlamının yerine geçer; etiket yokken sohbet bağlamı; `players` → `player_ids`;
  `page`/`resolve` dönen bağlama sızmaz.
- `_oyuncu_listesi`: `player_ids` iki oyuncu verir; soruda ad varsa o kazanır.
- `/assistant/ask` (sahte `sor`): kayıt satırı yazılır (niyet, durum, süre, sayfa); kayıt hatasında cevap gelir ve
  `log_id: null`; `sor` istisnasında `status: error`; boş/uzun soru ve geçersiz dil 422.
- `/assistant/feedback`: kaydeder, ikinci gönderim günceller, bilinmeyen kayıt 404, geçersiz `rating`/`reason` 422.
- `/assistant/stats`: özet sayıları, `unclear`/`need_entity` ayrımı, 👎 listesi, gün filtresi, boş tabloda `null` oran.

Arayüz: eslint + build; Chrome'da gerçek veriyle — oyuncu sayfasında etiketli soru, etiketi kapatıp sohbet bağlamı,
Rakip sayfasında taktik sorusu, Karşılaştırma'da "hangisi daha iyi?", belirsiz ad seçimi, 👎 nedeni ve Veri sağlığı
bölümünde görünmesi, TR/EN geçişi, sayfa yenileyince geçmişin kalması, 390px genişlikte yatay taşma olmaması.

Bitti tanımı (plan kalite kuralları): testler yerelde ve CI'da geçer; arayüzde gerçek veriyle denendi; kayıt/veri
hatasında sistem çökmez; aşama sonunda kullanıcıyla gözden geçirme.
