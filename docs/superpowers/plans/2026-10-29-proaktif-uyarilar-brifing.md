# Proaktif uyarılar ve brifing (8.6) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** İzleme listesi ve kendi kadrodaki oyuncularda olan değişiklikleri (10 olay türü) her sabah üretip kenar menüde rozetli bir Brifing sayfasında göstermek.

**Architecture:** Yeni `backend/briefing/` paketi: saf olay kuralları (`kurallar.py`), veritabanından fotoğraf kurma (`fotograf.py`), fotoğraf karşılaştırıp olay yazan üretici (`uretici.py`), günlük hafif güncelleme (`guncelle.py`), API içi zamanlayıcı (`zamanlayici.py`), brifing okuma (`okuma.py`). Arayüz olay türü + sayıları alır, cümleleri i18n şablonlarıyla kurar.

**Tech Stack:** Python 3.12, FastAPI, psycopg2, APScheduler (`BackgroundScheduler`), pandas/parquet (mevcut toplama hattı); React + react-query + i18next + Tailwind.

**Spec:** `docs/superpowers/specs/2026-10-29-proaktif-uyarilar-brifing-design.md`

## Global Constraints

- Claude API / dış hizmet yok; her arayüz metni iki dilli (`frontend/src/i18n/tr.js` ve `en.js`, anahtarlar `briefing.*`, menü `nav.briefing`); sabit Türkçe metin yok.
- `owner` şimdilik `'local'` (hesaplar 10. aşamada).
- Olay türleri (tam bu adlar): `injury_new`, `injury_return`, `injury_extended`, `club_change`, `contract_extended`, `contract_expiring`, `inactive`, `value_change`, `form_up`, `form_down`, `minutes_lost`.
- Eşikler: sakatlık uzaması ≥ 7 gün; sözleşme eşiği 183 gün; değer değişimi ≥ %10; form: sezonda 45+ dk en az 8 maç, son 5 maç ortalaması − sezon ortalaması ≥ +0,6 / ≤ −0,6 (Task 3'te kalibre edilebilir); süre: önceki 5 takım maçının ≥ 4'ünde 60+ dk, son 3'ünde hiç 60+ dk yok; güvenlik kontrolü %20 (en az 10 karşılaştırılan oyuncu).
- Brifing son 30 gün; önem sırası: sakatlık → kulüp/sözleşme/aktiflik → değer → form/süre.
- Hafif güncelleme her gün 06:00 (Europe/Istanbul), pazartesi atlanır; nazik hız: TM `min_delay=3.0`, FotMob `min_delay=2.0`; hafif güncellemede önbellek süresi 12 saat.
- Backend testleri: `cd backend && PYTHONIOENCODING=utf-8 ../../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`; DB testleri `@pytest.mark.db`; testlerde zamanlayıcı kapalı (`KOC_BRIFING_ZAMANLAYICI=0`, `tests/conftest.py`).
- Frontend doğrulama: `cd frontend && npm test && npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/assistant src/router.jsx src/lazyPages.jsx src/main.jsx && npm run build`.
- Windows'ta API'yi `--reload` olmadan çalıştır (`uvicorn api:app --port 8000`, backend klasöründen).
- Commit mesajı `STAGE8 - Briefing: ...` + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; push yalnız kullanıcı isteyince.

## Review Focus

1. İzleme listesindeki oyuncu hafif güncellemede kulübünün kadro sayfasında yoksa (transfer, 30 lig dışı) → "başarılı" sayılmaz, karşılaştırılmaz; yanlış `inactive`/`club_change` üretilmez (Task 4 `test_kadroda_bulunmayan_basarisiz`).
2. Üretici aynı gün iki kez çalışır (hafif + haftalık ya da yeniden başlatma) → aynı olay ikinci kez yazılmaz (Task 2 `test_ikinci_calistirma_tekrar_yazmaz`).
3. İki sekme farklı `upto` ile okundu gönderir → `read_upto` geri gitmez (Task 6 `test_okundu_geri_gitmez`).
4. Oyuncu hem izleme listesinde hem kendi kadromda → yalnız izleme listesi bölümünde, rozet bir kez sayar (Task 6 `test_cift_oyuncu_tek_bolum`).
5. Veritabanı yokken API açılır / zamanlayıcı işi hata verir → API çökmez, hata kayda düşer (Task 5 `test_is_hatasi_yutulur`).

---

### Task 1: Saf olay kuralları

**Files:**
- Create: `backend/briefing/__init__.py`, `backend/briefing/kurallar.py`
- Test: `backend/tests/test_briefing_kurallar.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) Fotograf(taken_on: date, club_id: int | None, contract_until: date | None, is_active: bool, market_value_eur: int | None, injury_key: str | None, injury_from: date | None, injury_until: date | None, form_state: str | None, minutes_state: str | None, form_last5: float | None = None, form_season: float | None = None, last_match_on: date | None = None, minutes_last3: tuple[int, ...] | None = None)` — son dört alan yalnız olay ayrıntısı içindir, DB'de saklanmaz ve karşılaştırılmaz.
  - `@dataclass(frozen=True) Olay(type: str, happened_on: date, details: dict, dedup_key: str)` — `dedup_key` oyuncu kimliği içermez (üretici ekler).
  - `olaylar(eski: Fotograf, yeni: Fotograf, bugun: date) -> list[Olay]`
  - `form_durumu(maclar: list[tuple[date, int, float | None]]) -> tuple[str | None, float | None, float | None]` — (durum, son5_ort, sezon_ort); girdi bu sezonun maçları (tarih, dakika, reyting).
  - `sure_durumu(takim_maclari: list[date], dakikalar: dict[date, int]) -> tuple[str | None, tuple[int, ...] | None]` — takım maçları eskiden yeniye; (durum, son 3 maç dakikaları).
  - Sabitler: `UZAMA_GUN = 7`, `SOZLESME_GUN = 183`, `DEGER_ORAN = 0.10`, `FORM_ESIK = 0.6`, `FORM_EN_AZ_MAC = 8`, `ONEM: dict[str, int]` (sakatlık 0, kulüp/sözleşme/aktiflik 1, değer 2, form/süre 3).

- [ ] **Step 1: Failing testler** — her tür için tetiklenir/tetiklenmez/sınır; örnekler:

```python
B = date(2026, 10, 30)
def f(**k):
    taban = dict(taken_on=date(2026, 10, 29), club_id=1, contract_until=date(2028, 6, 30), is_active=True,
                 market_value_eur=10_000_000, injury_key=None, injury_from=None, injury_until=None,
                 form_state="normal", minutes_state="regular")
    return Fotograf(**{**taban, **k})

def test_yeni_sakatlik():
    o = olaylar(f(), f(injury_key="2026-10-28|Knee injury", injury_from=date(2026, 10, 28),
                      injury_until=date(2026, 11, 18)), B)
    assert [(x.type, x.happened_on, x.dedup_key) for x in o] == [
        ("injury_new", date(2026, 10, 28), "injury_new:2026-10-28|Knee injury")]
    assert o[0].details == {"injury_raw": "Knee injury", "until": "2026-11-18"}

def test_donus_ve_sure():  # 31 gün sonra döndü
    eski = f(injury_key="2026-09-29|Hamstring", injury_from=date(2026, 9, 29), injury_until=date(2026, 10, 25))
    assert olaylar(eski, f(), B)[0].details == {"days": 31, "injury_raw": "Hamstring"}

def test_uzama_esigi():
    eski = f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 1))
    assert olaylar(eski, f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 7)), B) == []
    assert olaylar(eski, f(injury_key="k|x", injury_from=date(2026, 10, 1), injury_until=date(2026, 11, 8)), B)[0].type == "injury_extended"

def test_sozlesme_esigi_eski_fotograf_tarihine_gore():
    # Bitiş değişmese de eski fotoğraf günü 184, bugün 183 gün kaldıysa bir kez tetiklenir
    bitis = B + timedelta(days=183)
    assert olaylar(f(contract_until=bitis), f(contract_until=bitis, taken_on=B), B)[0].type == "contract_expiring"

def test_deger_yuzde_ve_sinir():
    assert olaylar(f(), f(market_value_eur=10_900_000), B) == []
    o = olaylar(f(), f(market_value_eur=11_000_000), B)[0]
    assert o.type == "value_change" and o.details == {"from": 10_000_000, "to": 11_000_000, "pct": 10}

def test_kulup_degisimi_sozlesme_uzatmasi_sayilmaz():
    assert [x.type for x in olaylar(f(), f(club_id=2, contract_until=date(2030, 6, 30)), B)] == ["club_change"]

def test_form_ve_sure_gecisleri():
    assert olaylar(f(), f(form_state="high", form_last5=7.9, form_season=7.1, last_match_on=date(2026, 10, 27)), B)[0].type == "form_up"
    assert olaylar(f(form_state="high"), f(form_state="normal"), B) == []          # geri dönüş olay değil
    assert olaylar(f(form_state=None), f(form_state="low"), B) == []                # önceki bilinmiyorsa olay yok
    assert olaylar(f(), f(minutes_state="lost", minutes_last3=(0, 12, 0)), B)[0].details == {"minutes": [0, 12, 0]}

def test_form_durumu():
    maclar = [(date(2026, 8, i + 1), 90, 7.0) for i in range(10)] + [(date(2026, 9, i + 1), 90, 8.0) for i in range(5)]
    durum, son5, sezon = form_durumu(maclar)      # sezon ortalaması son 5'i de içerir
    assert durum == "high" and son5 == 8.0 and round(sezon, 2) == 7.33
    assert form_durumu(maclar[:7])[0] is None                                       # 8 maçtan az
    assert form_durumu([(d, 30, r) for d, _, r in maclar])[0] is None               # 45 dk altı sayılmaz

def test_sure_durumu():
    gunler = [date(2026, 9, i) for i in range(1, 9)]
    dk = {g: 90 for g in gunler[:5]}
    assert sure_durumu(gunler, dk) == ("lost", (0, 0, 0))
    assert sure_durumu(gunler, {**dk, gunler[6]: 61})[0] == "regular"
    assert sure_durumu(gunler, {g: 90 for g in gunler[:3]})[0] is None             # önceden düzenli değil
    assert sure_durumu(gunler[:6], dk)[0] is None                                   # 8 maçtan az
```

Diğer türler için de benzer: `inactive` (True→False; False→True olay yok), `contract_extended` (aynı kulüp, ileri; geri kayma olay değil), `injury_new` önceki farklı sakatlıkken. `dedup_key` biçimleri: `injury_new:<key>`, `injury_return:<eski key>`, `injury_extended:<key>:<yeni until>`, `club_change:<yeni club>:<bugun>`, `contract_extended:<yeni bitiş>`, `contract_expiring:<bitiş>`, `inactive:<bugun>`, `value_change:<yeni değer>:<bugun>`, `form_up|form_down|minutes_lost:<bugun>`.

- [ ] **Step 2: Çalıştır, başarısız olduğunu gör** — `pytest tests/test_briefing_kurallar.py -q` → ImportError.
- [ ] **Step 3: `kurallar.py`'yi yaz** — `happened_on`: `injury_new` → `injury_from`; form/süre → `last_match_on or bugun`; diğerleri `bugun`. `details` alanları: `injury_new` {injury_raw, until (ISO ya da None)}, `injury_return` {days, injury_raw}, `injury_extended` {from, to}, `club_change` {from_club_id, to_club_id}, `contract_extended` {from, to}, `contract_expiring` {until, days}, `value_change` {from, to, pct (yuvarlanmış tamsayı)}, `form_*` {last5, season}, `minutes_lost` {minutes: liste}. `injury_key` biçimi `"<date_from ISO>|<injury_raw>"`; ham metin anahtardan ayrılarak alınır.
- [ ] **Step 4: Testler geçer** — aynı komut → PASS.
- [ ] **Step 5: Commit** — `STAGE8 - Briefing: pure event rules`.

### Task 2: Tablolar, fotoğraf kurma ve olay üretici

**Files:**
- Create: `backend/migrations/020_briefing.sql`, `backend/briefing/fotograf.py`, `backend/briefing/uretici.py`
- Test: `backend/tests/test_briefing_uretici.py` (DB)

**Interfaces:**
- Consumes: Task 1 `Fotograf`, `olaylar`, `form_durumu`, `sure_durumu`.
- Produces:
  - Tablolar (spec bölüm 3): `core.player_snapshot`, `core.player_events` (`dedup_key` UNIQUE, index `(player_id, created_at DESC)`), `core.briefing_state(owner PK, my_club_id, read_upto BIGINT NOT NULL DEFAULT 0, updated_at)`.
  - `fotograflar(cur, oyuncu_idleri: list[int] | None, bugun: date) -> dict[int, Fotograf]` — `None` → aktif oyuncular ∪ fotoğrafı olan oyuncular.
  - `onceki_fotograflar(cur, oyuncu_idleri: list[int]) -> dict[int, Fotograf]`, `fotograf_yaz(cur, fotolar: dict[int, Fotograf]) -> None` (upsert).
  - `uret(conn, oyuncu_idleri: list[int] | None = None, bugun: date | None = None) -> dict` → `{"karsilastirilan": int, "yeni_fotograf": int, "olay": int, "atlanan_turler": list[str]}`; tek işlem (transaction), `pg_advisory_xact_lock(hashtext('briefing:uret'))`.

- [ ] **Step 1: Migration** — `020_briefing.sql`; `python migrate.py` → uygulanır.
- [ ] **Step 2: Failing DB testleri** (geçici oyuncu/kulüp kayıtlarıyla, test sonunda silinir):
  - `test_ilk_calistirma_olay_yazmaz`: fotoğraf yokken `uret` → `olay == 0`, `yeni_fotograf > 0`.
  - `test_sakatlik_olayi_ve_fotograf_guncellenir`: fotoğraf sonrası açık sakatlık eklenir → `uret` 1 `injury_new`, `dedup_key == f"{pid}:injury_new:..."`; fotoğrafta `injury_key` dolu.
  - `test_ikinci_calistirma_tekrar_yazmaz`: aynı değişiklikle `uret` iki kez → toplam 1 olay (`ON CONFLICT (dedup_key) DO NOTHING`).
  - `test_kulup_degisimi_adlarla`: `details` içinde `from_club`, `to_club` adları ve varsa `fee_eur` (`core.player_transfers` son kaydı, 60 gün içinde).
  - `test_guvenlik_kontrolu`: 12 oyuncudan 3'ü (%25) aktif→pasif → `inactive` yazılmaz, `atlanan_turler == ["inactive"]`, fotoğrafta `is_active` eski değerde kalır.
  - `test_oyuncu_listesi_sinirlar`: `oyuncu_idleri=[a]` iken `b`'nin değişikliği olay üretmez.
  - `test_form_ve_sure_fotograftan`: `core.player_matches` (fotmob) ve `core.team_matches` satırlarıyla `form_state`/`minutes_state` beklenen değerde.
- [ ] **Step 3: Çalıştır** → başarısız.
- [ ] **Step 4: `fotograf.py`** — açık sakatlık: `date_from <= bugun AND (date_until IS NULL OR date_until >= bugun)`, en yeni `date_from`; anahtar `f"{date_from}|{injury_raw}"`. Form: sezon başlangıcı `date(y, 7, 1)` (ay ≥ 7 ise bu yıl, değilse geçen yıl); `player_matches` (source fotmob) bu sezon → `form_durumu`. Süre: takım maçları = `team_matches` (`club_id` = oyuncunun kulübü, `date <= bugun`, son 8) ∪ oyuncunun `player_matches` tarihleri (aynı kulüp dönemi, son 8); dakikalar `player_matches`'ten (yoksa 0) → `sure_durumu`. Toplu sorgular (oyuncu başına sorgu yok).
- [ ] **Step 5: `uretici.py`** — eski fotoğrafı olmayan oyuncu: yalnız fotoğraf. Güvenlik: karşılaştırılan ≥ 10 ve `inactive` ya da `club_change` sayısı > %20 ise o türü at, fotoğrafta ilgili alanı (`is_active` / `club_id`) eskiyle bırak, `logger.warning`. Olayları `player_events`'e yaz, `club_change` ayrıntısına kulüp adlarını ve bonservisi ekle, fotoğrafları yaz.
- [ ] **Step 6: Testler geçer.**
- [ ] **Step 7: Commit** — `STAGE8 - Briefing: snapshots and event generator`.

### Task 3: Form/süre eşik kalibrasyonu (kullanıcıya gösterilir)

**Files:**
- Create: `backend/briefing/kalibrasyon.py` (`python -m briefing.kalibrasyon`)

**Interfaces:**
- Consumes: Task 1 `form_durumu`, `sure_durumu`; Task 2 sorgu yardımcıları (aynı veriyi geçmiş bir "bugün" için kurabilen `fotograflar(cur, None, bugun)`).

- [ ] **Step 1: Betik** — son 52 haftanın her pazartesisi için `fotograflar(cur, None, o_gun)` kur, ardışık haftalar arasında `form_up`/`form_down`/`minutes_lost` geçişlerini say; 50 oyuncu başına haftalık ortalamayı eşik adaylarıyla (`FORM_ESIK` 0,5 / 0,6 / 0,8; süre kuralı mevcut) tablo olarak yaz.
- [ ] **Step 2: Çalıştır** — çıktıyı kaydet; hedef: 50 oyuncu başına haftada ≤ ~5 form+süre olayı.
- [ ] **Step 3: Kullanıcıya göster, eşiği birlikte seç**; gerekiyorsa `kurallar.FORM_ESIK` değiştir, Task 1 testlerini güncelle.
- [ ] **Step 4: Commit** — `STAGE8 - Briefing: threshold calibration`.

### Task 4: Günlük hafif güncelleme

**Files:**
- Modify: `backend/ingest/transfermarkt/collector.py` (`collect_injuries`'e `max_age` parametresi; yeni `collect_club_squad`), `backend/ingest/fotmob/collector.py` (`collect_players`'a `max_age`), `backend/ingest/loader.py` (yeni `load_hafif`)
- Create: `backend/briefing/guncelle.py`
- Test: `backend/tests/test_briefing_guncelle.py`

**Interfaces:**
- Consumes: Task 2 `uret`.
- Produces:
  - `collect_injuries(player_ids, client, run, max_age=SAKATLIK_MAX_AGE)`, `collect_players(player_ids, client, run, max_age=OYUNCU_MAX_AGE)` (varsayılan davranış aynı).
  - `collect_club_squad(club_tm_id: int, club_name: str, competition_key: str, client, max_age: int) -> list[dict]` — adres `f"{BASE}/x/kader/verein/{club_tm_id}/plus/1"`, satır biçimi `collect_squads` ile aynı; boşsa `RuntimeError`.
  - `loader.load_hafif(conn) -> dict` — `HAFIF` anahtarlı son anlık görüntüleri okur; TM kadro satırlarını `competition_key`'e göre gruplayıp `load_tm_squad`, sonra `load_injuries`, `load_season_stats`, `load_fotmob_details`; aynı `loader:core` kilidi.
  - `son_guncelleme(cur) -> dict | None` → `{"at": datetime, "status": "ok"|"partial"|"failed"|"running"}` (`core.ingest_runs`, `source='hafif'`, en yeni); Task 5 ve 6 kullanır.
  - `HAFIF_MAX_AGE = 12 * 3600`; `hedef_oyuncular(cur, owner: str) -> list[dict]` (alanlar: `id, tm_id, fotmob_id, club_id, club_tm_id, club_name, competition_key`; izleme listesi ∪ `briefing_state.my_club_id` kulübünün aktif oyuncuları).
  - `hafif_guncelle(owner: str = "local", tm_istemci=None, fm_istemci=None) -> dict` → `{"hedef": int, "basarili": int, "olay": int}`; `ingest_run("hafif", "briefing", owner)` içinde; `pg_try_advisory_lock(hashtext('briefing:hafif'))` alınamazsa `{"atlandi": "kilit"}`.

- [ ] **Step 1: Failing testler** (ağ yok: sahte istemci + monkeypatch):
  - `test_kadroda_bulunmayan_basarisiz`: hedef oyuncunun kulüp sayfası gelir ama oyuncu içinde yok → `basarili` dışında, `uret`'e verilen listede yok.
  - `test_sakatlik_sayfasi_hatasi_basarisiz`: TM sakatlık `FetchError` → oyuncu başarısız; diğerleri başarılı.
  - `test_fotmob_hatasi_basarili_sayilir`: FotMob hatası yalnız formu etkiler, oyuncu yine başarılı.
  - `test_hedef_birlesimi_tekil` (DB): izleme listesinde ve kadroda olan oyuncu bir kez.
  - `test_hafif_anlik_goruntu_lig_dosyasina_dokunmaz`: yazılan yollar `.../HAFIF.parquet`.
- [ ] **Step 2: Çalıştır** → başarısız.
- [ ] **Step 3: Uygula** — kulüp başına `collect_club_squad`; oyuncu başına `collect_injuries([tm_id], ...)` (başarı `run.items_ok` artışıyla); FotMob için `collect_players([fm_id], ...)`; `write_snapshot(..., "HAFIF")`; `load_hafif`; `uret(conn, basarili_idler)`. Başarılı = kulüp sayfasında görüldü + sakatlık sayfası alındı.
- [ ] **Step 4: Testler geçer.**
- [ ] **Step 5: Gerçek veriyle bir kez çalıştır** — `python -c "from briefing.guncelle import hafif_guncelle; print(hafif_guncelle())"` (izleme listesi + Fenerbahçe); süre ve rapor not edilir (beklenen: birkaç dakika, `basarili` ≈ `hedef`).
- [ ] **Step 6: Commit** — `STAGE8 - Briefing: daily light refresh`.

### Task 5: Zamanlama

**Files:**
- Create: `backend/briefing/zamanlayici.py`
- Modify: `backend/api.py` (`_yasam_dongusu`), `backend/ingest/pipeline.py` (`haftalik` sonu), `backend/tests/conftest.py` (`KOC_BRIFING_ZAMANLAYICI=0`)
- Test: `backend/tests/test_briefing_zamanlayici.py`

**Interfaces:**
- Consumes: Task 4 `hafif_guncelle`, `son_guncelleme`; Task 2 `uret`.
- Produces:
  - `calistirilmali_mi(son_basarili: datetime | None, simdi: datetime, haftalik_suruyor: bool) -> bool` — pazartesi değil, saat ≥ 06:00, haftalık sürmüyor ve son başarılı bugünkü 06:00'dan önce.
  - `baslat() -> BackgroundScheduler | None` — ortam `KOC_BRIFING_ZAMANLAYICI == "0"` ise `None`; her gün 06:00 işi + açılıştan 60 sn sonra tek seferlik "kaçırıldıysa çalıştır"; `max_instances=1`, `coalesce=True`.
  - `durdur(z) -> None` (yaşam döngüsü sonunda).
  - `haftalik` zincirinin sonunda `_guvenli("olay üretici", ...)` ile `uret(conn)`.

- [ ] **Step 1: Failing testler** — `calistirilmali_mi` tablo testi: pazartesi 07:00 → False; salı 05:59 → False; salı 07:00 son başarılı dün → True; salı 07:00 son başarılı bugün 06:05 → False; haftalık sürüyor → False; hiç çalışmamış → True. `test_is_hatasi_yutulur`: iş fonksiyonu istisna atınca `logger.exception` çağrılır, yükselmez.
- [ ] **Step 2: Çalıştır** → başarısız.
- [ ] **Step 3: Uygula** — son başarılı zaman `core.ingest_runs` (`source='hafif'`, `status IN ('ok','partial')`; `son_guncelleme`'nin süzgeçli hali); haftalık sürüyor = `transfermarkt`/`fotmob` `status='running'` ve `started_at > now() - interval '24 hours'`. İş sarmalayıcısı tüm istisnaları kayda yazar.
- [ ] **Step 4: Testler geçer**; `python -c "import api"` zamanlayıcı kapalıyken hatasız.
- [ ] **Step 5: Commit** — `STAGE8 - Briefing: scheduler`.

### Task 6: Brifing API'si

**Files:**
- Create: `backend/briefing/okuma.py`, `backend/briefing_routes.py`
- Modify: `backend/api.py` (router)
- Test: `backend/tests/test_briefing_routes.py` (DB)

**Interfaces:**
- Consumes: Task 2 tabloları; Task 4 `son_guncelleme` (`last_refresh` alanı).
- Produces (spec bölüm 6 biçimleri aynen):
  - `brifing(cur, owner: str, gun: int = 30) -> dict`, `okunmamis(cur, owner: str) -> int`, `okundu(conn, owner: str, upto: int) -> int` (yeni `read_upto`), `kulubumu_yaz(conn, owner: str, club_id: int | None) -> None`.
  - `GET /api/v2/briefing`, `GET /api/v2/briefing/unread` → `{"count": n}`, `POST /api/v2/briefing/read` `{"upto": int ≥ 0}`, `PUT /api/v2/briefing/my-club` `{"club_id": int | null}`.
  - Olay öğesi: `{"id", "type", "happened_on", "player": {"id", "name"}, "details"}`; bölüm sırası: okunmamış önce, sonra `happened_on` yeni→eski, sonra `ONEM`, sonra `id` azalan.

- [ ] **Step 1: Failing testler**:
  - `test_bolumler_ve_sira`: izleme oyuncusu olayları `watchlist`'te, kadro oyuncusu `squad`'da; okunmamış önce.
  - `test_cift_oyuncu_tek_bolum`: hem izlemede hem kadroda → yalnız `watchlist`; `unread` bir kez sayar.
  - `test_kulupten_ayrilan_kadroda`: `club_change` ile kendi kulübümden ayrılan oyuncu `squad`'da.
  - `test_okundu_geri_gitmez`: `read` 50 sonra 40 → `read_upto == 50`.
  - `test_takim_yoksa_squad_bos`: `my_club` null, `squad == []`.
  - `test_otuz_gun_siniri`: 31 gün önceki olay gelmez.
- [ ] **Step 2: Çalıştır** → başarısız.
- [ ] **Step 3: Uygula** (`briefing_state` satırı yoksa ilk yazımda oluşturulur).
- [ ] **Step 4: Testler geçer.**
- [ ] **Step 5: Commit** — `STAGE8 - Briefing: API`.

### Task 7: Arayüz — menü rozeti ve Brifing sayfası

**Files:**
- Create: `frontend/src/lib/brifing.js`, `frontend/src/pages-v2/BriefingPage.jsx`, `frontend/tests/brifing.test.mjs`
- Modify: `frontend/src/api/client.js`, `frontend/src/lib/useMyTeam.js`, `frontend/src/layout/Shell.jsx`, `frontend/src/router.jsx`, `frontend/src/lazyPages.jsx`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 6 uçları.
- Produces:
  - `api.briefing(opts)`, `api.briefingUnread(opts)`, `api.briefingRead(upto)`, `api.briefingMyClub(clubId)`.
  - `lib/brifing.js`: `ONEM` (backend ile aynı), `grupla(olaylar, readUpto) -> {yeni: Olay[], onceki: Olay[]}`, `olayAnahtari(olay) -> string` (i18n anahtarı; ör. ayrıntıda `until` yoksa `briefing.event.injury_new_noDate`, `value_change` yönüne göre `_up`/`_down`), `olayParametreleri(olay) -> object` (ham değerler; biçimlendirme bileşende `useFormat` ile).
  - `useMyTeam` takım değişince `api.briefingMyClub(yeni?.id ?? null)` (hata yutulur); `Shell` açılışta bir kez aynı çağrı.

- [ ] **Step 1: Failing test** `frontend/tests/brifing.test.mjs`: `grupla` (okunmamış ayrımı, sıra), `olayAnahtari` her 11 tür + varyantlar, ve `tr.js`/`en.js`'te `olayAnahtari`'nın üretebileceği her anahtarın bulunduğu.
- [ ] **Step 2: `npm test`** → başarısız.
- [ ] **Step 3: Uygula** — menü: `nav.briefing`, Asistan düğmesinin altında, simge `Bell` (lucide), rozet sayısı `useQuery(["briefing-unread"], ..., {refetchInterval: 300000, refetchOnWindowFocus: true})`, 0 ise gizli, `aria-label` sayıyı içerir. Sayfa: spec bölüm 7 (başlık + son güncelleme / başarısız notu, "İzleme listem" sonra "Kadrom (kulüp)", her birinde "Yeni" ve "Önceki günler", satır = simge + profil bağlantılı ad + cümle + göreli tarih; boş durumlar: takım yok → `/rakip`'e bağlantı (takım orada seçiliyor), izleme boş → `/oyuncular`, olay yok). Açılışta gelen `read_upto` saklanır (yeni etiketleri bu ziyaret boyunca), liste gelince en büyük id ile `briefingRead`, sonra `briefing-unread` sorgusu geçersiz kılınır. 390 px'de tek sütun.
- [ ] **Step 4: Frontend doğrulama** (Global Constraints komutu) → test PASS, eslint temiz, `✓ built`.
- [ ] **Step 5: Commit** — `STAGE8 - Briefing: page and nav badge`.

### Task 8: Uçtan uca doğrulama ve belgeler

**Files:**
- Modify: `C:\Users\<kullanici>\.claude\plans\merhaba-en-son-ne-calm-flask.md` (8.6 durum satırı; depo dışında), `backend/ingest/README.md` (hafif güncelleme ve zamanlayıcı bölümü)

- [ ] **Step 1: Tüm suite + frontend doğrulama** → hepsi geçer.
- [ ] **Step 2: Gerçek akış** — API'yi başlat (zamanlayıcı açık), `hafif_guncelle()` bir kez, `/brifing` sayfası: rozet, iki bölüm, okundu sonrası rozet 0, EN dil, 390 px. Chrome uzantısı ekran görüntüsü alamazsa sayfa DOM'u okunarak ve başsız Chrome ekran görüntüsüyle kontrol edilir.
- [ ] **Step 3: Belgeler** — README'ye hafif güncelleme/zamanlayıcı; plan dosyasına "Durum (tarih): kod bitti — spec/plan yolları; açık: kullanıcıyla gözden geçirme".
- [ ] **Step 4: Commit** — `STAGE8 - Briefing: end-to-end checks and docs`.
