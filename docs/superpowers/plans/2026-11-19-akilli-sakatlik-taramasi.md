# Akıllı TM Sakatlık Taraması — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Haftalık TM sakatlık adımı her hafta ~14.000 oyuncu yerine yalnız değişmiş olması muhtemel oyuncuları + kadronun 1/12'sini indirsin (~11 saat → ~1 saat 40 dk).

**Architecture:** Seçim mantığı ve sinyal okuyucular yeni `ingest/transfermarkt/secim.py`'de (saf fonksiyonlar, kolay test). `collector.run_injuries` seçilen oyuncuları indirir, önceki anlık görüntüyle birleştirip **tam** lig dosyası yazar ve ayrı bir kontrol kaydı (`transfermarkt/injury_checks`) tutar. Loader değişmez. `--tam-sakatlik` ile eski tam tarama korunur.

**Tech Stack:** Python 3.12, pandas/parquet, BeautifulSoup, psycopg2, pytest.

**Spec:** `docs/superpowers/specs/2026-11-19-akilli-sakatlik-taramasi-design.md`

Çalışma klasörü: `Directory/backend` (komutlar oradan). Python: `..\..\.venv\Scripts\python.exe`. Dal: `akilli-sakatlik`.

## Global Constraints

- Kibar tempo değişmez: TM istemcisi `PoliteHttpClient(min_delay=3.0)`.
- `latest_snapshot("transfermarkt", "injuries", lig)` her zaman o ligin **tam** kümesi olmalı.
- FotMob işareti penceresi: son **14 gün**; sıralı yenileme kotası: `ceil(kadro_sayısı / 12)`, **en eski kontrol önce**.
- Seçilen oyuncu için önbellek süresi **1 gün** (`GUN`).
- Bir işaret çalışmazsa: `logger.warning`, o işaret boş küme, tarama sürer.
- Yeni metinler Türkçe (log/CLI); arayüz metni yok.
- Commit mesajları `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` ile biter.

## Review Focus

1. Seçilen bir oyuncunun indirmesi hata verirse → eski satırları korunur, `checked_at`'i güncellenmez (Task 4 testi).
2. Önceki anlık görüntüsü/kontrol kaydı olmayan lig (ilk kez taranan) → tüm oyuncular "yeni" seçilir (Task 2 + Task 4 testi).
3. Veritabanı kapalıyken → FotMob işareti boş, uyarı, tarama sürer (Task 4 testi).
4. Kadrodan ayrılan oyuncu → sakatlık satırları ve kontrol kaydı düşer (Task 4 testi).
5. Bir hafta atlanınca → en eski kontrol önce seçildiği için geride kalan grup ilk sırada (Task 2 testi).

---

### Task 1: TM lig sakat listesi

**Files:**
- Modify: `ingest/transfermarkt/parsers.py` (sona ekle)
- Modify: `ingest/transfermarkt/collector.py`
- Test: `tests/test_tm_parsers.py`, `tests/test_tm_collector.py`
- Fixture (hazır, 2026-11-19 indirildi): `tests/fixtures/tm_injured_GB1.html.gz` — Premier Lig sakat listesi, 80 benzersiz oyuncu, sayfalama yok.

**Interfaces:**
- Produces: `parse_injured_list(html: str) -> list[int]` (benzersiz tm_id, sayfa sırası korunur; tablo yoksa `[]`).
- Produces: `collect_league_injured(league, client) -> set[int]` — URL `f"{BASE}/x/verletztespieler/wettbewerb/{league.tm_code}"`, `max_age=GUN`.

- [ ] **Step 1: Failing testler**

```python
# test_tm_parsers.py
def test_sakat_listesi_oyuncu_kimliklerini_verir():
    ids = parse_injured_list(sayfa("tm_injured_GB1.html"))
    assert len(ids) == 80 and len(set(ids)) == 80
    assert ids[:3] == [223979, 927353, 362108]

def test_sakat_listesi_tablo_yoksa_bos():
    assert parse_injured_list("<html></html>") == []

# test_tm_collector.py
def test_lig_sakat_listesi_dogru_adresten_okunur():
    istemci = SahteIstemci({"/verletztespieler/wettbewerb/GB1": sayfa("tm_injured_GB1.html")})
    ids = collect_league_injured(BY_KEY["ENG1"], istemci)
    assert len(ids) == 80
    assert istemci.istenenler == ["https://www.transfermarkt.com/x/verletztespieler/wettbewerb/GB1"]
```
(`test_tm_parsers.py`'de `sayfa` yardımcısı yoksa `test_tm_collector.py`'dekiyle aynısını ekle.)

- [ ] **Step 2:** `..\..\.venv\Scripts\python.exe -m pytest tests/test_tm_parsers.py tests/test_tm_collector.py -q` → yeni 3 test FAIL (ImportError).
- [ ] **Step 3:** Uygula. Ayrıştırıcı: `table.items` → yalnız üst seviye satırlar (`:scope > tbody > tr`), her satırda `td.hauptlink a[href*='/profil/spieler/']` → `_SPIELER_RE` ile kimlik.
- [ ] **Step 4:** Aynı komut → PASS.
- [ ] **Step 5:** Commit `TM lig sakat listesi ayrıştırıcı + toplayıcı`.

---

### Task 2: Seçim mantığı (saf)

**Files:**
- Create: `ingest/transfermarkt/secim.py`
- Test: `tests/test_tm_secim.py`

**Interfaces:**
- Produces: `KOTA_BOLEN = 12`, `FOTMOB_PENCERE_GUN = 14`
- Produces: `acik_sakatliklar(onceki: pd.DataFrame | None, bugun: date) -> set[int]` — `date_until` boş (None/NaN) ya da `> bugun` olan satırların `player_tm_id`'leri; `onceki` None/boşsa `set()`.
- Produces: `secilecekler(kadro: list[int], isaretler: dict[str, set[int]], kontroller: dict[int, pd.Timestamp], kota_bolen: int = KOTA_BOLEN) -> dict[int, str]` — tm_id → neden. Nedenler ve öncelik: `isaretler`'in anahtar sırası (çağıran `"fotmob", "tm_listesi", "acik"` sırasıyla verir), sonra `"yeni"` (kontrollerde yok), sonra `"sirali"`: kalanlar `(kontroller[id], id)`'ye göre artan sıralanır, ilk `ceil(len(kadro)/kota_bolen)` tanesi. Kadroda olmayan kimlikler yok sayılır. Kadro boşsa `{}`.

- [ ] **Step 1: Failing testler** (`t = lambda gun: pd.Timestamp("2026-11-19", tz="UTC") - pd.Timedelta(days=gun)`)

```python
def test_isaretler_oncelik_sirasiyla_neden_verir():
    kadro = [1, 2, 3, 4]
    kontrol = {i: t(1) for i in kadro}
    s = secilecekler(kadro, {"fotmob": {1, 2}, "tm_listesi": {2, 3}, "acik": set()}, kontrol, kota_bolen=100)
    assert s == {1: "fotmob", 2: "fotmob", 3: "tm_listesi", 4: "sirali"}   # kota ceil(4/100)=1

def test_kadroda_olmayan_isaret_yok_sayilir():
    s = secilecekler([1], {"fotmob": {99}}, {1: t(1)}, kota_bolen=100)
    assert 99 not in s

def test_hic_kontrol_edilmeyen_yeni_sayilir():
    s = secilecekler([1, 2], {}, {1: t(1)}, kota_bolen=100)
    assert s[2] == "yeni"

def test_kota_en_eskiden_baslar_ve_esitlikte_kimlige_bakar():
    kadro = list(range(1, 25))                                   # 24 oyuncu → kota 2
    kontrol = {i: t(1) for i in kadro} | {7: t(140), 5: t(90), 3: t(90)}
    s = secilecekler(kadro, {}, kontrol)
    assert s == {7: "sirali", 3: "sirali"}                       # atlanan hafta: 140 gün önce olan ilk

def test_isaretle_secilen_kotadan_yemez():
    kadro = list(range(1, 25)); kontrol = {i: t(i) for i in kadro}
    s = secilecekler(kadro, {"acik": {24}}, kontrol)
    assert s == {24: "acik", 23: "sirali", 22: "sirali"}

def test_ilk_kez_taranan_ligde_herkes_yeni():
    assert set(secilecekler([1, 2, 3], {}, {}).values()) == {"yeni"}

def test_acik_sakatlik_bos_veya_ileri_bitis():
    df = pd.DataFrame({"player_tm_id": [1, 2, 3, 4],
                       "date_until": [None, date(2026, 12, 1), date(2026, 11, 1), float("nan")]})
    assert acik_sakatliklar(df, date(2026, 11, 19)) == {1, 2, 4}
    assert acik_sakatliklar(None, date(2026, 11, 19)) == set()
```

- [ ] **Step 2:** `pytest tests/test_tm_secim.py -q` → FAIL.
- [ ] **Step 3:** Uygula (`secim.py` yalnız pandas/stdlib import eder; collector'ı import etmez).
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `Akıllı sakatlık: seçim mantığı`.

---

### Task 3: İşaret okuyucular ve kontrol kaydı

**Files:**
- Modify: `ingest/transfermarkt/secim.py`
- Test: `tests/test_tm_secim.py`

**Interfaces:**
- Consumes: `ingest.parquet_store.latest_snapshot`, `ingest.leagues.LEAGUES`, `db.get_connection`.
- Produces: `fotmob_sakat_fotmob_idleri(bugun: date, gun: int = FOTMOB_PENCERE_GUN) -> set[int]` — `fotmob_id`'si olan her lig için **en yeni** `fotmob/match_info` ve `fotmob/match_unavailable` anlık görüntüsü (bunlar sezonun tamamını tutar), `match_id` ile birleştir, `type == "injury"` ve `date >= bugun - gun` olan `player_fotmob_id`'ler. Dosya yoksa o lig atlanır.
- Produces: `fotmob_to_tm(fotmob_idleri: set[int], connect=get_connection) -> set[int]` — `SELECT tm_id FROM core.players WHERE fotmob_id = ANY(%s) AND tm_id IS NOT NULL;` Boş girişte DB'ye gitmeden `set()`. Bağlantı her durumda kapatılır.
- Produces: `kontrolleri_oku(key: str) -> dict[int, pd.Timestamp] | None` — `latest_snapshot("transfermarkt", "injury_checks", key)`; yoksa None. `checked_at` UTC Timestamp'a çevrilir.
- Produces: `ilk_kontroller(tm_idleri: list[int], cache_yolu: Callable[[int], Path]) -> dict[int, pd.Timestamp]` — dosya varsa `st_mtime` (UTC), yoksa anahtar hiç konmaz.

- [ ] **Step 1: Failing testler**

```python
def test_fotmob_isareti_pencere_ve_tur_filtreler(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    monkeypatch.setattr("ingest.transfermarkt.secim.LEAGUES", [BY_KEY["ENG1"]])
    write_snapshot([{"match_id": 1, "date": date(2026, 11, 10)}, {"match_id": 2, "date": date(2026, 10, 1)}],
                   "fotmob", "match_info", "ENG1", gun=date(2026, 11, 12))
    write_snapshot([{"match_id": 1, "player_fotmob_id": 10, "type": "injury"},
                    {"match_id": 1, "player_fotmob_id": 11, "type": "suspension"},
                    {"match_id": 2, "player_fotmob_id": 12, "type": "injury"}],
                   "fotmob", "match_unavailable", "ENG1", gun=date(2026, 11, 12))
    assert fotmob_sakat_fotmob_idleri(date(2026, 11, 19)) == {10}

def test_fotmob_isareti_dosya_yoksa_bos(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    assert fotmob_sakat_fotmob_idleri(date(2026, 11, 19)) == set()

def test_fotmob_to_tm_sorgular_ve_baglantiyi_kapatir():
    baglanti = SahteBaglanti(satirlar=[(500,), (501,)])
    assert fotmob_to_tm({10, 11}, connect=lambda: baglanti) == {500, 501}
    assert baglanti.kapandi and "fotmob_id = ANY" in baglanti.sorgu
    assert fotmob_to_tm(set(), connect=lambda: 1 / 0) == set()

def test_ilk_kontroller_onbellek_tarihinden(tmp_path):
    (tmp_path / "1.html").write_text("x"); os.utime(tmp_path / "1.html", (1_763_000_000, 1_763_000_000))
    k = ilk_kontroller([1, 2], lambda i: tmp_path / f"{i}.html")
    assert k == {1: pd.Timestamp(1_763_000_000, unit="s", tz="UTC")}

def test_kontrol_kaydi_okunur(tmp_path, monkeypatch):
    monkeypatch.setattr("ingest.parquet_store.PARQUET_DIR", tmp_path)
    assert kontrolleri_oku("ENG1") is None
    write_snapshot([{"tm_id": 1, "checked_at": "2026-11-10T03:00:00+00:00"}], "transfermarkt", "injury_checks", "ENG1")
    assert kontrolleri_oku("ENG1") == {1: pd.Timestamp("2026-11-10T03:00:00Z")}
```
`SahteBaglanti`: `cursor()` → `execute(sql, params)` sorguyu saklar, `fetchall()` satırları döner; `close()` → `kapandi = True`. Cursor context manager da olabilir — `fotmob_to_tm` hangisini kullanıyorsa sahte onu desteklesin.

- [ ] **Step 2:** → FAIL. **Step 3:** Uygula. **Step 4:** → PASS (`pytest tests/test_tm_secim.py -q`).
- [ ] **Step 5:** Commit `Akıllı sakatlık: işaret okuyucular ve kontrol kaydı`.

---

### Task 4: `run_injuries` akıllı mod + birleştirme

**Files:**
- Modify: `ingest/transfermarkt/collector.py` (`collect_injuries`, `run_injuries`)
- Modify: `ingest/transfermarkt/secim.py` (`birlestir`)
- Test: `tests/test_tm_collector.py`

**Interfaces:**
- Consumes: Task 1–3 fonksiyonları.
- Produces: `collect_injuries(player_ids, client, run, max_age=SAKATLIK_MAX_AGE, basarili: set | None = None)` — `basarili` verilirse başarıyla indirilen kimlikler eklenir (mevcut çağrılar değişmeden çalışır).
- Produces: `birlestir(onceki: pd.DataFrame | None, yeni_satirlar: list[dict], yenilenenler: set[int], kadro: list[int]) -> list[dict]` — `onceki`'nin `player_tm_id ∈ kadro` ve `∉ yenilenenler` satırları + `yeni_satirlar`.
- Produces: `run_injuries(league_keys, client=None, tam=False, bugun: date | None = None)`.
- Produces (modül düzeyi, testlerde değiştirilebilir): `_fotmob_sakat_tm(bugun: date) -> set[int]` — `functools.lru_cache` ile gün başına bir kez `fotmob_to_tm(fotmob_sakat_fotmob_idleri(bugun))`.

`run_injuries` her lig için sırası:
1. Kadro kimlikleri (bugünkü gibi). `onceki = latest injuries` (DataFrame ya da None).
2. `kontroller = kontrolleri_oku(key)`; None ise `ilk_kontroller(kadro, lambda i: client._cache_path(f"{BASE}/x/verletzungen/spieler/{i}"))`.
3. `tam` ise `secim = {i: "tam" for i in kadro}`; değilse işaretler `{"fotmob": _fotmob_sakat_tm(bugun), "tm_listesi": collect_league_injured(lig, client), "acik": acik_sakatliklar(onceki, bugun)}` — **her biri ayrı try/except Exception** → `logger.warning("%s: %s işareti alınamadı: %s", key, ad, hata)`, boş küme. Sonra `secilecekler(...)`.
4. `collect_injuries(list(secim), client, run, max_age=GUN if not tam else SAKATLIK_MAX_AGE, basarili=basarili)`.
5. `write_snapshot(birlestir(onceki, satirlar, basarili, kadro), "transfermarkt", "injuries", key)`.
6. Kontrol kaydı: kadrodaki her oyuncu için `checked_at = şimdi` (∈ basarili) ya da `kontroller[id]` (varsa; yoksa satır yok) → `write_snapshot(..., "transfermarkt", "injury_checks", key)`; `checked_at` ISO metin.
7. Log/print: `f"{key}: {len(kadro)} oyuncu, {len(secim)} seçildi ({nedenler}), {len(satirlar)} yeni kayıt, {run.items_failed} hata"`; `nedenler` örn. `fotmob 12, tm_listesi 15, acik 9, yeni 3, sirali 43`.

- [ ] **Step 1: Failing testler** — ortak hazırlık: `PARQUET_DIR` → `tmp_path`; kadro anlık görüntüsü `[{"tm_id": i} for i in (1, 2, 3)]` (ENG1); önceki sakatlık görüntüsü 1 ve 9 için birer **kapanmış** satır (`date_until=date(2025, 1, 1)`; 9 kadroda değil); kontrol kaydı 1, 2, 3 için 1 gün önce; `monkeypatch.setattr(collector, "_fotmob_sakat_tm", lambda bugun: {2})`; `monkeypatch.setattr(collector, "ingest_run", ...)`; sahte istemci: `"/verletztespieler/"` → `"<html></html>"`, `"/verletzungen/spieler/"` → `tm_injuries_salah.html` (her oyuncuya aynı sayfa), `_cache_path` yöntemi gerekmez (kontrol kaydı var). `bugun=date(2026, 11, 19)`, `ingest_run`'ı DB'siz `IngestRun(run_id=0)` döndüren context manager'la değiştir.

```python
def test_akilli_mod_yalniz_secileni_indirir_ve_tam_dosya_yazar(hazirlik):
    run_injuries(["ENG1"], hazirlik.istemci, bugun=date(2026, 11, 19))
    indirilen = [u for u in hazirlik.istemci.istenenler if "/verletzungen/spieler/" in u]
    assert {u.split("/spieler/")[1].split("/")[0] for u in indirilen} == {"2", "1"}   # fotmob 2 + kota ceil(3/12)=1 → en eski 1 (eşitlikte küçük kimlik)
    df = pd.read_parquet(latest_snapshot("transfermarkt", "injuries", "ENG1"))
    assert set(df.player_tm_id) >= {2}       # yeni satırlar
    assert 9 not in set(df.player_tm_id)     # kadrodan ayrılan düştü
    k = kontrolleri_oku("ENG1")
    assert set(k) == {1, 2, 3} and k[2] > k[3]

def test_indirme_hatasinda_eski_satir_ve_eski_kontrol_korunur(hazirlik):
    hazirlik.istemci.hatali = ("/verletzungen/spieler/1",)
    run_injuries(["ENG1"], hazirlik.istemci, bugun=date(2026, 11, 19))
    df = pd.read_parquet(latest_snapshot("transfermarkt", "injuries", "ENG1"))
    assert 1 in set(df.player_tm_id)
    assert kontrolleri_oku("ENG1")[1] == hazirlik.kontroller[1]

def test_isaret_hatasi_taramayi_durdurmaz(hazirlik, monkeypatch, caplog):
    monkeypatch.setattr(collector, "_fotmob_sakat_tm", lambda bugun: 1 / 0)
    run_injuries(["ENG1"], hazirlik.istemci, bugun=date(2026, 11, 19))
    assert "fotmob işareti alınamadı" in caplog.text
    assert latest_snapshot("transfermarkt", "injury_checks", "ENG1") is not None

def test_tam_mod_herkesi_indirir(hazirlik):
    run_injuries(["ENG1"], hazirlik.istemci, tam=True, bugun=date(2026, 11, 19))
    assert sum("/verletzungen/spieler/" in u and "/page/" not in u for u in hazirlik.istemci.istenenler) == 3
```
(Hazırlığı `hazirlik` fixture'ında topla; `hazirlik.kontroller` yazılan ilk kontrol sözlüğü.)

- [ ] **Step 2:** `pytest tests/test_tm_collector.py -q` → yeniler FAIL, eski 2 test PASS.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** `pytest tests/test_tm_collector.py tests/test_tm_secim.py tests/test_tm_parsers.py -q` → PASS.
- [ ] **Step 5:** Commit `Akıllı sakatlık: run_injuries seçerek indirir, tam dosya + kontrol kaydı yazar`.

---

### Task 5: Komutlar, belgeler, gerçek deneme

**Files:**
- Modify: `ingest/pipeline.py` (`haftalik`, `main`, modül docstring)
- Modify: `ingest/transfermarkt/collector.py` (`main`, docstring)
- Modify: `ingest/README.md` ("Kaldığı yerden devam" bölümüne akıllı sakatlık paragrafı), `../docs/veri_kaynaklari.md` (Transfermarkt sakatlık bölümüne bir satır)
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Produces: `haftalik(league_keys=None, kaynaklar=("tm", "fm"), tam_sakatlik=False)` → `run_injuries([key], tm_istemci, tam=tam_sakatlik)`.
- CLI: `python -m ingest.pipeline haftalik --kaynak tm --tam-sakatlik [LIG…]`; `python -m ingest.transfermarkt.collector injuries --tam LIG…` (`--tam --hepsi` de çalışır).

- [ ] **Step 1: Failing test** — `cagrilar` fixture'ındaki `kaydet` kwargs'ı da kaydetsin (`kayit.append((ad, lig))` korunarak ayrı `kwargs_kayit` listesi), sonra:

```python
def test_tam_sakatlik_bayragi_toplayiciya_gecer(cagrilar, kwargs_kayit):
    pipeline.main(["haftalik", "--kaynak", "tm", "--tam-sakatlik", "SRB1"])
    assert ("tm_sakatlik", {"tam": True}) in kwargs_kayit

def test_varsayilan_akilli_mod(cagrilar, kwargs_kayit):
    pipeline.main(["haftalik", "--kaynak", "tm", "SRB1"])
    assert ("tm_sakatlik", {"tam": False}) in kwargs_kayit
```
`main` log dosyası açar ve `_uyanik_tut` çağırır → testte `monkeypatch.setattr(pipeline, "_log_ayarla", lambda e: "x")`, `_uyanik_tut` → no-op.

- [ ] **Step 2:** → FAIL. **Step 3:** Uygula + belgeler. **Step 4:** Tüm paket: `pytest -q` → hepsi PASS (önceki sayı 1478 + yeniler; DB'li testler DB yoksa atlanır).
- [ ] **Step 5:** Commit `Akıllı sakatlık: --tam-sakatlik bayrağı ve belgeler`.
- [ ] **Step 6: Gerçek deneme** — Önce G. Amerika TM taramasının bittiğini doğrula (`tasklist` PID 42744 yok, `pipeline_haftalik_tm_20261119_*.log` sonunda "Haftalık zincir tamamlandı"); iki TM süreci aynı anda çalışmasın. Sonra küçük bir lig: `..\..\.venv\Scripts\python.exe -m ingest.transfermarkt.collector injuries SVN1`. Beklenen: özet satırında seçilen sayısı kadronun ~%10–20'si, süre birkaç dakika; yeni `injuries/date=bugün/SVN1.parquet` satır sayısı önceki dosyanınkinden en fazla birkaç satır farklı; `injury_checks/.../SVN1.parquet` kadro kadar satıra yakın. Ardından `python -m ingest.pipeline` değil, yalnız yükleme: `_yukle("SVN1")` eşdeğeri (`python -c "from ingest.pipeline import _yukle; _yukle('SVN1')"`) ve `python -m ingest.dogrula` → hata yok.
- [ ] **Step 7:** Sonuçları (süre, seçilen sayıları) spec'in sonuna "Uygulama notu" olarak ekle, commit.
