# Asistan Paneli (8.5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Asistanı her sayfadan Ctrl+K ile açılan, sayfa bağlamını bilen bir yan panel olarak uygulamaya bağlamak; her soruyu kaydetmek, 👍/👎 almak ve kayıtları Veri sağlığı sayfasında göstermek.

**Architecture:** Bağlam tarayıcıda tutulur, sunucu her soruyu bağımsız işler (`asistan.sor` → `cevap.cevapla`). Yeni `assistant/panel.py` (saf bağlam birleştirme), `assistant/kayit.py` (Postgres kayıt/istatistik), `assistant_routes.py` (3 uç). Arayüzde `frontend/src/assistant/` klasörü + Shell entegrasyonu + Veri sağlığı bölümü.

**Tech Stack:** FastAPI 0.139, psycopg2, pytest; React + React Query + react-router + react-i18next + Tailwind, lucide-react.

**Spec:** `docs/superpowers/specs/2026-10-23-asistan-paneli-design.md`

## Global Constraints

- Claude API / dış hizmet yok; veri dışarı çıkmaz.
- Her arayüz metni iki dilli: `frontend/src/i18n/tr.js` ve `en.js`, anahtarlar `assistant.*` (Veri sağlığı bölümü `data.assistant.*`); sabit Türkçe metin yok.
- `owner` şimdilik `'local'` (hesaplar 10. aşamada).
- Soru: boş olamaz, en fazla 500 karakter; not en fazla 500 karakter; `lang` yalnız `tr`/`en`.
- Geçmiş: `localStorage` anahtarı `koc-asistan`, son 50 mesaj; her erişim `try/catch`.
- Panel geniş ekranda (≥1024px, Tailwind `lg`) ~400px, sayfa daralır; dar ekranda tam ekran.
- `stats` listeleri son 20 kayıt; `days` 1–365, varsayılan 30.
- Backend testleri: `cd backend && PYTHONIOENCODING=utf-8 ../../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`; DB testleri `@pytest.mark.db`.
- Frontend doğrulama: `cd frontend && npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/assistant src/router.jsx src/lazyPages.jsx src/main.jsx && npm run build` (frontend birim test aracı yok; arayüz Chrome'da gerçek veriyle denenir).
- Windows'ta API'yi `--reload` olmadan çalıştır (`uvicorn api:app --port 8000`, backend klasöründen).
- Commit mesajı biçimi `STAGE8 - Assistant panel: ...` + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; push yalnız kullanıcı isteyince.

## Review Focus

1. Sayfa etiketi açıkken soruda başka bir ad geçer ("Icardi'nin sakatlıkları") → sorudaki ad kazanmalı (Task 2 testi `test_sorudaki_ad_etiketi_yener`).
2. Kayıt tablosu yokken / DB düşükken soru → cevap yine gelir, `log_id: null` (Task 3 `test_kayit_hatasinda_cevap_gelir`).
3. 👍 sonra 👎 (fikir değiştirme) → son tıklama geçerli, 👍'de eski neden/not temizlenir (Task 1 `test_geri_bildirim_gunceller_ve_temizler`).
4. Bozuk/eski `localStorage` içeriği (elle düzenlenmiş JSON, eski biçim) → panel boş geçmişle açılır, çökmez (Task 4 Adım 3 `oku()` doğrulaması + Adım 6 tarayıcı denemesi).
5. Ctrl+K bir metin kutusunda yazarken basılırsa → panel açılır, tarayıcının kendi Ctrl+K davranışı (adres çubuğu araması) engellenir; panel açıkken Esc yalnız paneli kapatır (Task 4 Adım 6 tarayıcı denemesi).

---

### Task 1: Kayıt tablosu ve kayıt/istatistik modülü

**Files:**
- Create: `backend/migrations/018_assistant_log.sql`
- Create: `backend/assistant/kayit.py`
- Test: `backend/tests/test_assistant_kayit.py`

**Interfaces:**
- Produces:
  - `kaydet(owner: str, question: str, lang: str, page: str | None, intent: str | None, confidence: float | None, status: str, tool: str | None, ms: int) -> int` — yeni satırın `id`'si; hata olursa istisna atar (yakalamak çağıranın işi).
  - `geri_bildirim(owner: str, log_id: int, rating: int, reason: str | None, note: str | None) -> bool` — satır yoksa `False`. `rating == 1` ise `reason` ve `note` NULL yazılır.
  - `istatistik(owner: str, days: int) -> dict` — spec §2.3'teki biçim (`days`, `summary`, `unclear`, `thumbs_down`); `at` ISO metni.
  - Sabitler: `NEDENLER = ("misunderstood", "wrong_number", "incomplete", "other")`, `LISTE = 20`.

- [ ] **Step 1: Migration'ı yaz** — spec §2.4'teki tablo ve dizin, dosya başında iki satırlık açıklama (`015_watchlist.sql` gibi). Uygula: `cd backend && ../../.venv/Scripts/python.exe migrate.py` → Expected: `018_assistant_log.sql` uygulandı.

- [ ] **Step 2: Failing testleri yaz** (`@pytest.mark.db`; fixture `sahip` benzersiz bir owner döndürür, ör. `f"pytest-{uuid4().hex[:8]}"`, sonunda `DELETE FROM core.assistant_log WHERE owner = %s`)

```python
def test_kaydet_ve_istatistik(sahip):
    a = kaydet(sahip, "vedat muriqi kaç gol attı", "tr", "player:1", "player_goals", 0.97, "ok", "player_goals", 120)
    kaydet(sahip, "asdfgh", "tr", None, "player_info", 0.31, "unclear", None, 40)
    kaydet(sahip, "sakatlıkları ne", "tr", None, "injury_history", 0.95, "need_entity", None, 60)
    assert isinstance(a, int)
    s = istatistik(sahip, 30)
    assert s["days"] == 30
    assert s["summary"] == {"questions": 3, "understood_pct": pytest.approx(2 / 3), "thumbs_up": 0,
                            "thumbs_down": 0, "avg_ms": 73}
    assert [(u["question"], u["kind"]) for u in s["unclear"]] == [("sakatlıkları ne", "need_entity"), ("asdfgh", "unclear")]
    assert s["unclear"][1]["confidence"] == pytest.approx(0.31) and s["unclear"][1]["intent"] == "player_info"

def test_geri_bildirim_gunceller_ve_temizler(sahip):
    a = kaydet(sahip, "soru", "en", None, "player_info", 0.9, "ok", "player_info", 10)
    assert geri_bildirim(sahip, a, -1, "wrong_number", "12 olmalı")
    s = istatistik(sahip, 30)
    assert s["summary"]["thumbs_down"] == 1
    assert s["thumbs_down"][0] | {"at": None} == {"question": "soru", "at": None, "intent": "player_info",
                                                  "reason": "wrong_number", "note": "12 olmalı"}
    assert geri_bildirim(sahip, a, 1, "wrong_number", "x")          # fikir değiştirdi
    s = istatistik(sahip, 30)
    assert s["summary"]["thumbs_up"] == 1 and s["summary"]["thumbs_down"] == 0 and s["thumbs_down"] == []

def test_olmayan_kayit_ve_bos_istatistik(sahip):
    assert geri_bildirim(sahip, 10**12, 1, None, None) is False
    s = istatistik(sahip, 7)
    assert s["summary"]["questions"] == 0 and s["summary"]["understood_pct"] is None and s["summary"]["avg_ms"] is None

def test_gun_filtresi_ve_liste_siniri(sahip):
    for i in range(25):
        kaydet(sahip, f"q{i}", "tr", None, "x", 0.2, "unclear", None, 5)
    eski = kaydet(sahip, "eski", "tr", None, "x", 0.2, "unclear", None, 5)
    # eski kaydı 40 gün geriye çek (doğrudan SQL ile)
    ...
    s = istatistik(sahip, 30)
    assert s["summary"]["questions"] == 25 and len(s["unclear"]) == 20 and s["unclear"][0]["question"] == "q24"
```
(`...` satırı: `UPDATE core.assistant_log SET created_at = now() - interval '40 days' WHERE id = %s`.)

- [ ] **Step 3: Run** `pytest tests/test_assistant_kayit.py -v` → Expected: FAIL (`ModuleNotFoundError: assistant.kayit`).

- [ ] **Step 4: `assistant/kayit.py`'yi yaz** — her fonksiyon `db.get_connection()` açar/kapatır; `istatistik` tek bağlantıda üç sorgu: özet (`count(*)`, `avg(ms)` yuvarlanmış int, `count(*) FILTER (WHERE status <> 'unclear')`, rating sayımları), `unclear` (`status IN ('unclear','need_entity')`, `ORDER BY created_at DESC, id DESC LIMIT 20`, `kind = status`), `thumbs_down` (`rating = -1`, aynı sıra). Hepsi `owner = %s AND created_at >= now() - make_interval(days => %s)`.

- [ ] **Step 5: Run** `pytest tests/test_assistant_kayit.py -v` → Expected: 4 passed.

- [ ] **Step 6: Commit** — `STAGE8 - Assistant panel: question log table and stats`

---

### Task 2: Bağlam birleştirme ve karşılaştırma bağlamı

**Files:**
- Create: `backend/assistant/panel.py`
- Modify: `backend/assistant/asistan.py` (`_oyuncu_listesi` ve `karar`'daki `compare_players` dalı)
- Test: `backend/tests/test_assistant_panel.py`, `backend/tests/test_assistant_asistan.py`

**Interfaces:**
- Produces:
  - `baglam_kur(context: dict) -> dict` — `asistan.sor`'a gidecek bağlam. Girdi anahtarları: `lang`, `my_club_id`, `page` (`{"type": "player"|"club"|"players", "id"?, "ids"?, "label"?}`), `player_id`, `club_id`, `resolve`. Çıktı: `lang` (varsayılan `"tr"`), `my_club_id`, `player_id`, `club_id`, `player_ids`, `resolve` — yalnız dolu olanlar.
  - `sayfa_metni(page: dict | None) -> str | None` — `"player:123"`, `"club:140"`, `"players:1,2"`; bilinmeyen tür ya da `None` → `None`.
  - `donen_baglam(context: dict) -> dict` — `sor`'un döndürdüğü bağlamdan istemciye geri gidecek olan: `page`, `resolve`, `player_ids` çıkarılmış.

- [ ] **Step 1: Failing testleri yaz** (`tests/test_assistant_panel.py`, saf)

```python
def test_etiket_sohbet_baglaminin_yerine_gecer():
    b = baglam_kur({"lang": "en", "my_club_id": 140, "player_id": 9, "club_id": 7,
                    "page": {"type": "player", "id": 123, "label": "Vedat Muriqi"}})
    assert b == {"lang": "en", "my_club_id": 140, "player_id": 123, "club_id": 7}
    assert baglam_kur({"club_id": 7, "page": {"type": "club", "id": 140}})["club_id"] == 140

def test_etiket_yoksa_sohbet_baglami_ve_varsayilan_dil():
    assert baglam_kur({"player_id": 9}) == {"lang": "tr", "player_id": 9}

def test_karsilastirma_etiketi_iki_oyuncu():
    b = baglam_kur({"player_id": 9, "page": {"type": "players", "ids": [1, 2]}})
    assert b["player_ids"] == [1, 2] and b["player_id"] == 9

def test_resolve_gecer_bilinmeyen_tur_yok_sayilir():
    b = baglam_kur({"resolve": {"irfan can": 3986}, "page": {"type": "match", "id": 5}})
    assert b == {"lang": "tr", "resolve": {"irfan can": 3986}}

def test_sayfa_metni_ve_donen_baglam():
    assert sayfa_metni({"type": "player", "id": 123}) == "player:123"
    assert sayfa_metni({"type": "players", "ids": [1, 2]}) == "players:1,2"
    assert sayfa_metni(None) is None and sayfa_metni({"type": "x", "id": 1}) is None
    assert donen_baglam({"lang": "tr", "player_id": 5, "player_ids": [1, 2], "resolve": {}, "page": {}}) == \
        {"lang": "tr", "player_id": 5}
```

`tests/test_assistant_asistan.py`'ye (mevcut `v(...)` yardımcısıyla):

```python
def test_karsilastirma_sayfasi_iki_oyuncu():
    assert karar("compare_players", v(), "", {"player_ids": [1, 2]}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([5, 6]), "", {"player_ids": [1, 2]}) == ("compare_players", {"players": [5, 6]})
    assert karar("player_injuries", v(), "", {"player_ids": [1, 2], "player_id": 9})[1]["player"] == 1

def test_sorudaki_ad_etiketi_yener():
    assert karar("player_injuries", v([77]), "", {"player_id": 123, "player_ids": [1, 2]})[1]["player"] == 77
```

- [ ] **Step 2: Run** `pytest tests/test_assistant_panel.py tests/test_assistant_asistan.py -v` → Expected: FAIL (modül yok; `test_karsilastirma_sayfasi_iki_oyuncu` → `need_entity`/`two_players`).

- [ ] **Step 3: `assistant/panel.py`'yi yaz; `asistan.py`'yi değiştir** — `_oyuncu_listesi`: soruda oyuncu yoksa önce `baglam["player_ids"]` (liste), yoksa `baglam["player_id"]`. `compare_players` dalı oyuncuları kendisi topluyor (spec yalnız `_oyuncu_listesi` diyor): soruda hiç oyuncu yoksa ve `player_ids` varsa `ids = player_ids` satırını mevcut tek-oyuncu tamamlamasından önce ekle.

- [ ] **Step 4: Run** aynı komut → Expected: hepsi PASS; ardından tüm suite yeşil.

- [ ] **Step 5: Commit** — `STAGE8 - Assistant panel: page context merge and compare-page context`

---

### Task 3: API uçları ve model ön yüklemesi

**Files:**
- Create: `backend/assistant_routes.py`
- Modify: `backend/api.py` (router ekle, açılışta ön yükleme), `backend/tests/conftest.py` (dosya başında `import os` + `os.environ.setdefault("KOC_ASISTAN_ONYUKLE", "0")`)
- Test: `backend/tests/test_assistant_routes.py`

**Interfaces:**
- Consumes: Task 1 `kaydet`, `geri_bildirim`, `istatistik`, `NEDENLER`; Task 2 `baglam_kur`, `sayfa_metni`, `donen_baglam`; mevcut `asistan.sor(metin, baglam) -> Cevap`, `Cevap.to_dict()`, `cevap.cevapla(c, dil, soru)`, `cozumle.normalize(metin)`.
- Produces: `router` (prefix `/api/v2/assistant`), modül sabiti `SAHIP = "local"`, `onyukle()` (arka planda `asistan.tahminci()`; `KOC_ASISTAN_ONYUKLE == "0"` ise hiçbir şey yapmaz). Uçlar spec §2.1–2.3 biçiminde.
  - `POST /ask` gövde: `{"question": str (1–500), "context": {...} = {}}`; cevap `{"ok": true, "log_id", "answer", "status", "intent", "confidence", "context"}`.
  - `POST /feedback` gövde: `{"log_id": int, "rating": 1|-1, "reason": NEDENLER|null, "note": str≤500|null}` → `{"ok": true}`; yoksa 404.
  - `GET /stats?days=` → `istatistik(SAHIP, days)` + `"ok": true`.

- [ ] **Step 1: Failing testleri yaz** — `sor`, `kaydet` ve `geri_bildirim` `monkeypatch` ile sahte (`assistant_routes.sor`, `assistant_routes.kaydet`, ...); `client` fixture'ı mevcut.

```python
def sahte_cevap(status="ok"):
    from assistant.asistan import Cevap
    return Cevap("greeting_help", 0.99, status, context={"lang": "tr", "player_id": 123, "player_ids": [1, 2]})

def test_soru_cevaplanir_ve_kaydedilir(client, monkeypatch):
    gelen, yazilan = {}, {}
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: gelen.update(metin=m, baglam=b) or sahte_cevap())
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: yazilan.update(a=a, k=k) or 812)
    r = client.post("/api/v2/assistant/ask", json={"question": "merhaba", "context": {
        "lang": "tr", "player_id": 9, "page": {"type": "player", "id": 123, "label": "Vedat Muriqi"}}}).json()
    assert gelen["baglam"]["player_id"] == 123
    assert r["ok"] and r["log_id"] == 812 and r["status"] == "ok" and r["intent"] == "greeting_help"
    assert r["answer"]["text"] and r["context"] == {"lang": "tr", "player_id": 123}
    # kayda giden: owner, soru, dil, sayfa, niyet, güven, durum, araç, süre
    assert yazilan["a"][:8] == ("local", "merhaba", "tr", "player:123", "greeting_help", 0.99, "ok", None)
    assert isinstance(yazilan["a"][8], int)

def test_kayit_hatasinda_cevap_gelir(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: sahte_cevap())
    def patla(*a, **k): raise RuntimeError("db yok")
    monkeypatch.setattr(assistant_routes, "kaydet", patla)
    r = client.post("/api/v2/assistant/ask", json={"question": "merhaba"}).json()
    assert r["ok"] and r["log_id"] is None and r["answer"]["text"]

def test_beklenmedik_hata_iki_dilli_cevap(client, monkeypatch):
    def patla(m, b): raise ZeroDivisionError
    monkeypatch.setattr(assistant_routes, "sor", patla)
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: 1)
    r = client.post("/api/v2/assistant/ask", json={"question": "x", "context": {"lang": "en"}}).json()
    assert r["status"] == "error" and r["answer"]["text"] == "Something went wrong, could you try again?"

@pytest.mark.parametrize("govde", [{"question": ""}, {"question": "a" * 501}, {"question": "x", "context": {"lang": "de"}}])
def test_gecersiz_soru_422(client, govde):
    assert client.post("/api/v2/assistant/ask", json=govde).status_code == 422

def test_geri_bildirim_ucu(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "geri_bildirim", lambda o, i, r, n, t: i == 5)
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": -1, "reason": "incomplete"}).json() == {"ok": True}
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 6, "rating": 1}).status_code == 404
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": 2}).status_code == 422
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": -1, "reason": "bad"}).status_code == 422

@pytest.mark.db
def test_istatistik_ucu(client):
    r = client.get("/api/v2/assistant/stats", params={"days": 7}).json()
    assert r["ok"] and r["days"] == 7 and set(r["summary"]) == {"questions", "understood_pct", "thumbs_up", "thumbs_down", "avg_ms"}
    assert client.get("/api/v2/assistant/stats", params={"days": 0}).status_code == 422
```

Hata metni (spec §2.5): tr `"Bir hata oldu, tekrar dener misin?"`, en `"Something went wrong, could you try again?"`.

- [ ] **Step 2: Run** `pytest tests/test_assistant_routes.py -v` → Expected: FAIL (`assistant_routes` yok).

- [ ] **Step 3: `assistant_routes.py`'yi yaz** — `ask`: süreyi `time.perf_counter()` ile ölç; `c = sor(question, baglam_kur(context))`; `answer = cevapla(c.to_dict(), dil, normalize(question))`; istisnada `status="error"` ve hata metni (`log.exception`); `kaydet` çağrısını `try/except Exception` ile sar (`log_id=None`, `log.exception`); dönen bağlam `donen_baglam(c.context)`. Pydantic modelleri: `Literal["tr","en"]`, `Literal[1,-1]`, `Literal[*NEDENLER] | None`, `Field(min_length=1, max_length=500)`; `days: int = Query(30, ge=1, le=365)`.

- [ ] **Step 4: `api.py`'yi bağla** — `from assistant_routes import router as assistant_router, onyukle`; `app.include_router(assistant_router)` (diğer v2 router'larının yanına); `@app.on_event("startup")` ile `onyukle()` (iş parçacığı `daemon=True`).

- [ ] **Step 5: Run** `pytest tests/test_assistant_routes.py -v` → Expected: hepsi PASS; tüm suite yeşil. Elle: API'yi başlat, `curl -s -X POST localhost:8000/api/v2/assistant/ask -H "Content-Type: application/json" -d "{\"question\":\"Vedat Muriqi kaç gol attı\"}"` → gerçek cevap + `log_id` sayı.

- [ ] **Step 6: Commit** — `STAGE8 - Assistant panel: ask/feedback/stats API and model preload`

---

### Task 4: Panel iskeleti — sohbet, geçmiş, Ctrl+K

**Files:**
- Create: `frontend/src/assistant/useAsistan.js`, `frontend/src/assistant/AssistantPanel.jsx`, `frontend/src/assistant/Mesaj.jsx`
- Modify: `frontend/src/api/client.js`, `frontend/src/layout/Shell.jsx`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 3 uçları.
- Produces:
  - `api.assistantAsk(question, context)`, `api.assistantFeedback(body)`, `api.assistantStats(days, opts)`.
  - `useAsistan({ sayfa })` → `{ mesajlar, bekliyor, gonder(metin, { resolve }?), yeniSohbet(), tekrarDene() }`. Mesaj: `{ id, rol: "kullanici"|"asistan"|"hata", metin?, cevap?, logId?, soru?, resolve? }`. Bağlam (`lang`, `my_club_id`, son `context`) hook içinde; `sayfa` Task 5'te dolu gelir (bu görevde `null`).
  - `<AssistantPanel acik onKapat sayfa />`; `<Mesaj mesaj onSor onSec />` (Task 6 buraya 👍/👎 ekler).

- [ ] **Step 1: i18n anahtarları** (tr / en): `assistant.title` "Asistan"/"Assistant", `assistant.open` "Asistanı aç (Ctrl+K)"/"Open assistant (Ctrl+K)", `assistant.close` "Kapat"/"Close", `assistant.newChat` "Yeni sohbet"/"New chat", `assistant.placeholder` "Bir soru yaz…"/"Ask a question…", `assistant.send` "Gönder"/"Send", `assistant.thinking` "Düşünüyor…"/"Thinking…", `assistant.networkError` "Bağlantı kurulamadı."/"Could not connect.", `assistant.retry` "Tekrar dene"/"Retry", `assistant.openPage` "Sayfada aç →"/"Open page →", `assistant.welcome` "Merhaba! Oyuncular, rakipler ve taktik hakkında sorabilirsin."/"Hi! Ask me about players, opponents and tactics.", `assistant.examples.general` (3 örnek: oyuncu bulma, benzer oyuncu, sıradaki rakip — TR ve EN).

- [ ] **Step 2: `client.js`'e üç yöntem** (`apiPost` ve `apiGet` ile, mevcut `tactics*` satırlarının yanına).

- [ ] **Step 3: `useAsistan.js`** — `localStorage["koc-asistan"] = { mesajlar: [...son 50], baglam }`; `oku()` JSON'u ve biçimi doğrular (`Array.isArray(mesajlar)`, her öğede `rol` metin), geçersizse boş durum; tüm erişimler `try/catch`. `gonder`: kullanıcı mesajını ekle, `api.assistantAsk(metin, { ...baglam, lang: i18n.language, my_club_id: takim?.id, page: sayfa ?? undefined, resolve })`; cevaptaki `context`'i yeni bağlam yap; ağ hatasında `{ rol: "hata", soru, resolve }` ekle; `tekrarDene` son hata mesajını kaldırıp aynı soruyu gönderir. `yeniSohbet` mesajları ve bağlamı temizler.

- [ ] **Step 4: `Mesaj.jsx`** — kullanıcı balonu; asistan: `cevap.text` paragraf, `cevap.items` (`label` + `detail`) liste, `cevap.link` → `<Link>` "Sayfada aç →" (telefonda `onKapat` çağrılır: `window.matchMedia("(min-width: 1024px)")` değilse), `cevap.suggestions` → düğme (`onSor(metin)`), `cevap.choices` → düğme (`onSec({[c.query]: c.id})` aynı soruyla); hata mesajı + "Tekrar dene".

- [ ] **Step 5: `AssistantPanel.jsx` + Shell** — `role="dialog"`, `aria-label={t("assistant.title")}`, mesaj listesi `aria-live="polite"` ve yeni mesajda en alta kaydırma; boşken karşılama + örnek düğmeleri; alt kısımda form (Enter gönderir, boş/500+ karakter gönderilmez, `maxLength={500}`). Shell: üst çubukta `MessageSquare` simge düğmesi (`aria-label={t("assistant.open")}`), `keydown` dinleyicisi: `(e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k"` → `preventDefault()` + aç/kapa; Esc → kapat; açılınca soru kutusuna odak, kapanınca açan düğmeye. `lg` ve üstünde panel `fixed right-0 top-0 h-dvh w-[400px]`, ana içerik açıkken `lg:pr-[400px]`; altında `fixed inset-0` tam ekran.

- [ ] **Step 6: Doğrula** — Global Constraints'teki eslint + build → Expected: hata yok, `✓ built`. Chrome'da (API + `npm run dev`): Ctrl+K açar/kapatır (adres çubuğu açılmaz), Esc kapatır, "Vedat Muriqi kaç gol attı?" gerçek cevap, öneri düğmesi soru gönderir, sayfa yenilenince geçmiş durur, "Yeni sohbet" temizler, DevTools'ta `localStorage["koc-asistan"]="bozuk{"` yapıp yenile → panel boş açılır, API kapalıyken soru → "Bağlantı kurulamadı" + "Tekrar dene", 390px genişlikte tam ekran ve yatay taşma yok (`scrollWidth === clientWidth`).

- [ ] **Step 7: Commit** — `STAGE8 - Assistant panel: side panel with chat, history and Ctrl+K (TR/EN)`

---

### Task 5: Sayfa etiketi ve sayfaya göre örnek sorular

**Files:**
- Create: `frontend/src/assistant/sayfaBaglami.js`
- Modify: `frontend/src/assistant/AssistantPanel.jsx`, `frontend/src/layout/Shell.jsx`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 4 `useAsistan({ sayfa })`, `<AssistantPanel sayfa />`.
- Produces: `useSayfaBaglami() -> { sayfa: {type, id?, ids?, label} | null, kapat(): void }` — `useLocation` + `useQueryClient().getQueryData`: `/oyuncular/:id` → `["player", id]` verisinden ad; `/rakip?rakip=ID` → `["opponent", ID, *]` önbelleğinden (`getQueriesData({ queryKey: ["opponent", ID] })`) kulüp adı; `/karsilastir?ids=a,b` (tam 2 kimlik) → `["player", String(id)]` verilerinden iki ad (`"A – B"`). Ad yoksa `null` (önbellek dolunca yeniden hesaplanır: `useQueryClient().getQueryCache().subscribe`). `kapat()` o adres için etiketi gizler; adres değişince sıfırlanır.

- [ ] **Step 1: i18n** — `assistant.context` "Bağlam: {{label}}"/"Context: {{label}}", `assistant.removeContext` "Bağlamı kaldır"/"Remove context", `assistant.examples.player` ("Sakatlık geçmişi" / "Benzer ama daha ucuz oyuncular" / "Son 10 maçta kaç gol attı?" ve EN karşılıkları), `assistant.examples.club` ("Bu rakibe karşı nasıl oynamalıyım?" / "Kilit oyuncuları kim?" / "Duran toplarda tehlikeli mi?"), `assistant.examples.players` ("Hangisi daha iyi?"). Oyuncu örnekleri gönderilirken etiket sayesinde oyuncu adı gerekmez.

- [ ] **Step 2: `sayfaBaglami.js`** (yukarıdaki arayüz). Kendi takım sayfası (`/rakip?rakip=` kendi takımla aynı) için de etiket gösterilir; `same_team` cevabı zaten var.

- [ ] **Step 3: Panelde etiket** — soru kutusunun üstünde `MapPin` simgeli küçük etiket + ✕ düğmesi (`aria-label={t("assistant.removeContext")}`); boş panelde örnekler `sayfa?.type`'a göre (`player`/`club`/`players`, yoksa `general`). Shell `useSayfaBaglami()`'nı çağırıp `sayfa`'yı panele ve `useAsistan`'a verir.

- [ ] **Step 4: Doğrula** — eslint + build. Chrome: bir oyuncu sayfasında etiket görünür, "sakatlıkları ne?" o oyuncuyu cevaplar; ✕ sonrası aynı soru sohbet bağlamındaki son oyuncuyu kullanır; cevaptaki bağlantıyla başka oyuncuya geçince etiket yeni oyuncu olur ve panel açık kalır; `/rakip?rakip=140` (kendi takım seçili) "Bu rakibe karşı nasıl oynamalıyım?" taktik önerisi; `/karsilastir?ids=a,b` "Hangisi daha iyi?" iki oyuncuyu karşılaştırır; EN'de etiket ve örnekler İngilizce.

- [ ] **Step 5: Commit** — `STAGE8 - Assistant panel: page context chip and page-aware examples`

---

### Task 6: 👍/👎 geri bildirimi

**Files:**
- Modify: `frontend/src/assistant/Mesaj.jsx`, `frontend/src/assistant/useAsistan.js`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 3 `/feedback`, Task 4 `api.assistantFeedback({ log_id, rating, reason?, note? })`, mesajdaki `logId`.
- Produces: mesaj nesnesine `puan: 1 | -1 | undefined` (geçmişte saklanır; yeniden yüklemede seçili görünür).

- [ ] **Step 1: i18n** — `assistant.good` "İyi cevap"/"Good answer", `assistant.bad` "Kötü cevap"/"Bad answer", `assistant.reason.misunderstood` "Soruyu yanlış anladı"/"Misunderstood the question", `assistant.reason.wrong_number` "Rakam yanlış"/"Wrong number", `assistant.reason.incomplete` "Cevap eksik"/"Incomplete answer", `assistant.reason.other` "Diğer"/"Other", `assistant.notePlaceholder` "İstersen kısa bir not (isteğe bağlı)"/"Optional short note", `assistant.thanks` "Teşekkürler!"/"Thanks!".

- [ ] **Step 2: Mesaj altında düğmeler** (yalnız `logId` varsa; `ThumbsUp`/`ThumbsDown`, `aria-pressed`). 👍 → hemen gönder, "Teşekkürler!". 👎 → hemen `rating:-1` gönder, altında dört neden düğmesi + not kutusu (`maxLength={500}`) + "Gönder" (nedeni/notu aynı kayda ikinci istekle yazar); atlanırsa yalnız 👎 kalır. Gönderim hatası sessizce yok sayılır (kullanıcının sohbetini bölmez).

- [ ] **Step 3: Doğrula** — eslint + build. Chrome: 👎 → "Rakam yanlış" + not → Gönder; sonra 👍'ye geçiş; `GET /api/v2/assistant/stats` son durumu gösterir (👍 1, 👎 listesinde yok). Yeniden yüklemede seçim görünür.

- [ ] **Step 4: Commit** — `STAGE8 - Assistant panel: thumbs feedback with quick reasons`

---

### Task 7: Veri sağlığı sayfasında "Asistan" bölümü

**Files:**
- Modify: `frontend/src/pages-v2/DataHealthPage.jsx`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 4 `api.assistantStats(days, opts)` → spec §2.3 biçimi.

- [ ] **Step 1: i18n** (`data.assistant.*`): `title` "Asistan"/"Assistant", `days` "Son {{n}} gün"/"Last {{n}} days", `questions` "Soru"/"Questions", `understood` "Anlaşılma"/"Understood", `avgMs` "Ort. süre"/"Avg. time", `unclear` "Anlaşılmayan sorular"/"Unclear questions", `thumbsDown` "👎 alan cevaplar"/"Answers with 👎", `kind.unclear` "anlaşılmadı"/"not understood", `kind.need_entity` "eksik bilgi"/"missing info", `guess` "En yakın tahmin"/"Closest guess", `empty` "Henüz soru yok — asistanı Ctrl+K ile açabilirsin."/"No questions yet — open the assistant with Ctrl+K."; neden etiketleri Task 6'daki `assistant.reason.*` anahtarlarından.

- [ ] **Step 2: Bölüm** — "Çalışmalar" panelinin altında `<Panel title={t("data.assistant.title")}>`: 7/30/90 seçim düğmeleri (varsayılan 30, `queryKey: ["assistant-stats", days]`), özet şeridi (oran `f.yuzde`, süre "ms"), iki tablo (mevcut tablo stiliyle; tarih `f`'in tarih biçimiyle; güven yüzde), neden etiketi renkli küçük rozet (`misunderstood` ve `wrong_number` uyarı rengi, diğerleri soluk). Boş durumda `Empty` + `data.assistant.empty`. Yükleniyor/hata `Loading`/`ErrorBox`.

- [ ] **Step 3: Doğrula** — eslint + build. Chrome: Task 4–6'da sorulan sorular ve 👎 bölümde görünür; anlamsız bir soru ("asdfgh") "anlaşılmadı", etiketsiz "sakatlıkları ne?" "eksik bilgi" türünde listelenir; 7/30/90 değişir; EN başlıklar; 390px'de tablolar yatay kaydırılabilir kapta, sayfa taşmıyor.

- [ ] **Step 4: Commit** — `STAGE8 - Assistant panel: assistant section on data health page`

---

### Task 8: Uçtan uca doğrulama ve belgeler

**Files:**
- Modify: `C:\Users\<kullanici>\.claude\plans\merhaba-en-son-ne-calm-flask.md` (8.5 durum satırı; depo dışında)

- [ ] **Step 1: Tüm suite + build** — backend pytest (Global Constraints komutu) → Expected: hepsi geçer; frontend eslint + build → `✓ built`.
- [ ] **Step 2: Kullanıcının 30 sorusundan 10'unu panelden sor** (`docs/asistan_sinav_sorulari.txt`, farklı niyetlerden; oyuncu sorularını etiketli sayfadan), her birinin cevabını ve Veri sağlığı bölümündeki kaydını kontrol et; sonuçları kullanıcıya özetle (kaç tanesi işe yaradı, hangisi anlaşılmadı).
- [ ] **Step 3: Plan dosyasına 8.5 durum satırı** — "Durum (tarih): kod bitti — spec ve plan yolları; açık: kullanıcıyla gözden geçirme".
- [ ] **Step 4: Commit** — yalnız Adım 2'de düzeltme gerektiyse (`STAGE8 - Assistant panel: end-to-end fixes`); yoksa commit yok.
