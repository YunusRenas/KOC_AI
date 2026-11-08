# Bundesliga Koşu Verisi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** bundesliga.com oyuncu sayfalarındaki sezon koşu toplamlarını (GER1, GER2) toplayıp `core.player_season_stats`'a yazmak ve profil, karşılaştırma, keşif ve rakip analizinde göstermek.

**Architecture:** Yeni toplayıcı `ingest/bundesliga/` (site haritası → slug ön eşleştirme → sayfa → `ng-state` ayrıştırma → doğum tarihi doğrulama → parquet) ve yükleyici (FotMob dakikasıyla 90 dk, lig+mevki yüzdeliği → `player_season_stats`, source `bundesliga`). Gösterim yolları bu satırı FotMob satırında koşu yoksa birleştirir; takım koşusu sezon toplamlarından.

**Tech Stack:** Python (requests üzerinden `PoliteHttpClient`, rapidfuzz, pandas, psycopg2, FastAPI, pytest), React + Vite, i18n TR/EN.

**Spec:** `docs/superpowers/specs/2026-11-09-bundesliga-kosu-verisi-design.md`

## Global Constraints

- Dal `kosu-bundesliga`; her task sonunda commit + push. main'e alma yok.
- **Asistan koduna dokunulmaz** (`backend/assistant/*`): 8.8 gerçek kullanım ölçümü sürüyor.
- İstek temposu `PoliteHttpClient(min_delay=3.0)`, önbellek `max_age` 6 gün; yalnız `https://www.bundesliga.com/en/player/<slug>` ve `/sitemaps/en/sitemap-player.xml`. `/api` ya da başka uç yok.
- Satır: `source='bundesliga'`, `league_ref ∈ {GER1, GER2}`, `season='2026/2027'` (kaynağın `"2026-2027"` adı `-`→`/`).
- Anahtarlar: `physical_metrics_distance_covered` (value metre = km×1000), `physical_metrics_number_of_sprints`, `physical_metrics_intensive_runs`, `physical_metrics_topspeed` (km/s); her biri `{"value", "per90", "pct90"}`; ayrıca `matches_played`, `dfl_id`.
- 90 dk: FotMob dakikası < 270 → `per90` ve `pct90` null. Yüzdelik: lig + mevki (`core.players.position`), dakika ≥ 450, en az 5 kişi; en yüksek hızda `value` üstünden.
- Yarışma kimlikleri: `DFL-COM-000001` → GER1, `DFL-COM-000002` → GER2.
- Ön eşleştirme benzerlik eşiği 90 (rapidfuzz `ratio`, slug metni üstünde); doğum tarihi tutmazsa eşleşme atılır; `matchesPlayed` 0 → yazılmaz.
- Doğrulama: aktif GER1/GER2 oyuncu eşleşmesi < %85 → UYARI.
- Her yeni metin `tr.js` + `en.js`.
- Testler: `cd backend; PYTHONPATH=. ../../.venv/Scripts/python.exe -m pytest ...`; frontend `npm test`, `npm run build`. Bellek darsa uzun işler ayrı küçültülmüş pencerede.

## Review Focus

1. Aynı adlı iki oyuncu (ör. iki "Gabriel") — slug ön eşleştirmesi yanlış sayfayı seçerse doğum tarihi doğrulaması yazmayı engellemeli (Task 2 testi).
2. Sezon içinde lig değiştiren / kulüp değiştiren oyuncu — yanlış lige ya da takıma yazılmamalı; lig sayfadaki yarışmadan, takım toplamı şu anki kulüpten (Task 1, Task 6 testleri).
3. FotMob'da hem kendi koşusu olan (ENG1) hem Bundesliga satırı olan oyuncu (yaz transferi) — profil ve keşif FotMob değerini korumalı, Bundesliga'yı üstüne yazmamalı (Task 4, Task 5 testleri).
4. Sayfa yapısı değişirse (ng-state yok / istatistik nesnesi yok) — çökme yok, `items_failed`, eski satırlar silinmez (Task 2, Task 3 testleri).
5. Çok az dakikalı oyuncu (2 maç yedek) — 90 dk ve yüzdelik verilmemeli, keşif sıralamasında öne çıkmamalı (Task 3, Task 5 testleri).

---

### Task 1: Ayrıştırıcı

**Files:**
- Create: `backend/ingest/bundesliga/__init__.py`, `backend/ingest/bundesliga/parsers.py`
- Create fixtures: `backend/tests/fixtures/bl_player_harry-kane.html.gz`, `bl_player_bakery-jatta.html.gz`, `bl_player_sael-kumbedi.html.gz`, `bl_sitemap_player.xml.gz` (scratchpad `kaynak/`'taki indirilmiş dosyalar; site haritası ilk 50 `<url>` ile kısaltılır)
- Test: `backend/tests/test_bundesliga_parsers.py`

**Interfaces:**
- Produces: `parse_sitemap(xml: str) -> list[str]` (slug listesi); `parse_player(html: str) -> dict` → `{"dfl_id", "name", "birth_date" (date|None), "club_dfl_id", "league" ("GER1"|"GER2"|None), "season" ("2026/2027"), "matches", "distance_km", "sprints", "intensive_runs", "top_speed"}`; `ParseError` (ng-state ya da oyuncu nesnesi yoksa).

- [ ] **Step 1: Failing tests:** `test_kane`: `name == "Harry Kane"` (alias ya da full), `league == "GER1"`, `season == "2026/2027"`, `(matches, distance_km, sprints, intensive_runs, top_speed) == (9, 89.3, 34, 318, 32.09)`, `birth_date` dolu; `test_jatta_dogum`: `birth_date == date(1998, 6, 6)`, `(matches, distance_km, sprints) == (3, 12.7, 16)`; `test_kumbedi_ger2`: `league == "GER2"`, `(matches, distance_km) == (7, 73.6)`; `test_sitemap`: ilk slug `"terem-moffi"`, uzunluk 50; `test_bozuk_sayfa`: `parse_player("<html></html>")` → `ParseError`; `test_istatistik_yok`: oyuncu nesnesi var istatistik yok → `matches == 0`, değerler None.
- [ ] **Step 2:** FAIL gör. **Step 3:** Uygula: ng-state JSON; oyuncu = `id` `DFL-OBJ-` ile başlayan ve `names` içeren sözlük; istatistik = `distanceCovered` ve `matchesPlayed` anahtarlı sözlük (`{"value": x}`); güncel sezon kimliği = ng-state'te `"seasonState":"running"` olan sezon nesnesinin `seasonId`'si (`DFL-SEA-…`), sezon adı onun `name`'i; lig = `oyuncu.seasons[<o kimlik>].competitions` anahtarlarından `DFL-COM-000001`/`000002` → tek biri varsa `league`, ikisi de varsa `league = None` ve `leagues = {"GER1", "GER2"}` (toplayıcı bizim `competition_key` ile seçer). `parse_player` çıktısına `leagues: set[str]` de eklenir. **Step 4:** PASS. **Step 5:** Commit + push.

### Task 2: Toplayıcı (ön eşleştirme, çekim, doğrulama)

**Files:**
- Create: `backend/ingest/bundesliga/collector.py`
- Test: `backend/tests/test_bundesliga_collector.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `slug(ad: str) -> str` (`matching.normalize_name` + boşluk→`-`); `on_eslestir(sluglar: list[str], oyuncular: list[dict]) -> dict[int, str]` (oyuncu id → slug; birebir, yoksa en iyi ≥ 90; her slug bir kez); `dogrula(oyuncu: dict, sayfa: dict) -> bool` (doğum tarihi eşit ve `matches > 0`); `collect(client, run) -> list[dict]` (satır: sayfa alanları + `player_id`); `main(argv)` → `write_snapshot(satirlar, "bundesliga", "physical", lig)` her lig için. Aktif oyuncular: `core.players` `is_active` ve `current_club_id → clubs.competition_key ∈ {GER1, GER2}`, alanlar `id, name, date_of_birth, competition_key`.

- [ ] **Step 1: Failing tests:** `slug("Bakery Jatta") == "bakery-jatta"`, `slug("Saël Kumbedi") == "sael-kumbedi"`; `on_eslestir(["bakery-jatta", "harry-kane"], [{"id": 1, "name": "Bakery Jatta"}, {"id": 2, "name": "Harry Kane"}, {"id": 3, "name": "Yok Böyle"}]) == {1: "bakery-jatta", 2: "harry-kane"}`; iki "Gabriel" (aynı slug) → yalnız biri alır, `dogrula` doğum tarihi farklıysa False; `matches == 0` → False; `collect` sahte istemciyle (fixture sayfası döndürür) bir hata sayfasında `run.failed` sayar, çökmez.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS. **Step 5:** Commit + push.

### Task 3: Yükleyici (dakika, 90 dk, yüzdelik) + zincir + doğrulama

**Files:**
- Create: `backend/ingest/bundesliga/loader.py`
- Modify: `backend/ingest/pipeline.py` (haftalık: FotMob maç detaylarından sonra, `match_profile`'dan önce `_guvenli("bundesliga koşu", bundesliga.calistir)`), `backend/ingest/dogrula.py`
- Test: `backend/tests/test_bundesliga_loader.py`, `backend/tests/test_dogrula.py`

**Interfaces:**
- Consumes: Task 2 parquet satırları.
- Produces: `stats_satiri(satir: dict, dakika: float|None) -> dict` (Global Constraints anahtarları, `per90` hesaplı, `pct90` None); `yuzdelikleri_ekle(satirlar: list[dict]) -> None` (`satir` = `{"player_id", "league_ref", "position", "minutes", "stats"}`; lig+mevki grubu); `yukle(cur, satirlar) -> int` (bu kaynağın satırlarını siler, yazar); `calistir()` (ingest_run "bundesliga","physical"; son parquet'leri okur, dakikaları FotMob'dan alır); `dogrula.bundesliga_kapsami(cur) -> dict` + `bundesliga_degerlendir(k) -> list[tuple]`.

- [ ] **Step 1: Failing tests:** `stats_satiri({"distance_km": 89.3, "sprints": 34, "intensive_runs": 318, "top_speed": 32.09, "matches": 9, "dfl_id": "X"}, 810)` → `distance value == 89300`, `per90 == 9922.2` (±0,1), `topspeed per90 == 32.09`; dakika 200 → bütün `per90` None; `yuzdelikleri_ekle`: 5 oyuncu ≥450 dk → en yüksek mesafeye `pct90 == 90`, 300 dk'lık oyuncu `pct90` None, 4 kişilik grupta hepsi None; `yukle` (db, rollback): ikinci çalıştırma eski `bundesliga` satırlarını siler, FotMob satırlarına dokunmaz; ParseError'lu boş parquet (0 satır) gelince silme yapılmaz (eski veri korunur); doğrulama: GER1 30/40 aktif eşleşme → `("warn", ...)` (%75 < %85), 38/40 → `("info", ...)`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula; dakika: `player_season_stats` (fotmob, aynı league_ref, season) `minutes`, yoksa `match_player_stats` (`competition_ref`, `season` = başlangıç yılı) toplamı. **Step 4:** PASS + tüm backend testleri. **Step 5:** Commit + push.

### Task 4: Profil ve karşılaştırma uçları + arayüz

**Files:**
- Modify: `backend/players_v2_routes.py` (`get_player` → `current_season`; `get_player_profile_12m`), `frontend/src/lib/stats.js` (`FIZIKSEL` += `physical_metrics_intensive_runs`), `frontend/src/pages-v2/PlayerPage.jsx` (fiziksel bölüm notu, yoğun koşu biçimi), `frontend/src/pages-v2/KarsilastirMacVerisi.jsx` (kaynak etiketi), `frontend/src/i18n/{tr,en}.js`
- Test: `backend/tests/test_bundesliga_gosterim.py` (rota), `frontend/tests/macVerisi.test.mjs`

**Interfaces:**
- Consumes: Task 3 satırları.
- Produces: `current_season.physical_source = "bundesliga"` (eklendiyse); 12 ay `stats.distance|sprints|top_speed` = `{"p90", "value"?, "percentile", "source": "bundesliga"}`. i18n: `physical.bundesligaNote`, `physical.seasonTotal`, `physical.noDataShort` = "koşu verisi yok" / "no running data", `domain.stat.physical_metrics_intensive_runs` = "Yoğun koşu" / "Intensive runs".

- [ ] **Step 1: Failing tests:** rota (geçici oyuncu + fotmob satırı koşusuz + bundesliga satırı): `current_season.stats` içinde `physical_metrics_distance_covered.per90` var ve `physical_source == "bundesliga"`; FotMob satırında koşu varsa Bundesliga eklenmez (`physical_source` yok, değer FotMob'unki); 12 ay: maç koşusu yok → `stats.distance.source == "bundesliga"`, `top_speed.value` dolu; maç koşusu varsa Bundesliga eklenmez. Frontend: `macSatirlari` `source` alanlı `top_speed`'i gösterir (mevcut `value` yolu).
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS, `npm test`, `npm run build`. **Step 5:** Commit + push.

### Task 5: Keşif sıralaması

**Files:**
- Modify: `backend/recommend_routes.py` (sezon istatistiği LATERAL'ı), `frontend/src/pages-v2/DiscoverPage.jsx`, `frontend/src/i18n/{tr,en}.js`
- Test: `backend/tests/test_recommend.py`

**Interfaces:**
- Produces: `fiziksel_birlestir(fotmob: dict|None, bundesliga: dict|None) -> dict` (recommend_routes; FotMob'da `physical_metrics_distance_covered` yoksa Bundesliga'nın `physical_metrics_*` anahtarlarını ekler). URL: `sort_stat`, `sort_per90=1`. i18n: `search.sortLabel`, `search.sort.{default,distance,sprints,topSpeed}`, `search.runningNote`.

- [ ] **Step 1: Failing tests:** `fiziksel_birlestir({"goals": {"value": 3}}, {"physical_metrics_topspeed": {"value": 33.1}})` → iki anahtar da var; FotMob'da koşu varsa Bundesliga'nın değeri yazılmaz; db: `recommend` (sort_stat topspeed, competitions GER1) en az bir oyuncu döner ve değerler azalan; 200 dk'lık oyuncu `sort_per90` mesafede listede yok (mevcut 270 dk şartı).
- [ ] **Step 2:** FAIL. **Step 3:** Uygula (LATERAL iki satır: fotmob + bundesliga, Python'da birleştir). DiscoverPage: "Sırala" `<select>` (mevcut `secim` sınıfı), seçimde satır sonunda değer (km/90, km/s) ve not. **Step 4:** PASS, `npm run build`. **Step 5:** Commit + push.

### Task 6: Takım koşusu sezon toplamından

**Files:**
- Modify: `backend/takim_kosu.py`, `frontend/src/pages-v2/RakipFiziksel.jsx`, `frontend/src/i18n/{tr,en}.js`
- Test: `backend/tests/test_takim_kosu.py`

**Interfaces:**
- Produces: `SEZON_KOSU_LIGLERI = {"GER1", "GER2"}`; `sezon_toplami_siralamasi(cur, lig: str) -> list[dict]` (`{club_id, name, matches, km_per_match, sprints_per_match}`, büyükten küçüğe); `takim_kosu` GER kulübünde maç verisi yoksa `{season, season_label, competition_ref, competition_name, matches, km_per_match, sprints_per_match, sprint_km_per_match: None, rank, league_teams, last5: [], basis: "season_totals"}`. i18n `physical.seasonTotalsNote`.

- [ ] **Step 1: Failing tests (db, rollback):** 3 kulüp (competition_key PYT1 yerine GER1 kullanmadan: testte `SEZON_KOSU_LIGLERI`'ni monkeypatch ile `{"PYT1"}`), her kulübe 2 oyuncu bundesliga satırı (distance value metre), kulüp başına 4 sonuçlu `team_matches` → `km_per_match == Σ/4/1000`, sıra doğru, `last5 == []`, `basis == "season_totals"`; mevcut kulübü değişmiş oyuncu yeni kulübe sayılır; satırı olmayan kulüp `None`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula; rakip kartında `basis` varsa son 5 tablosu yok ve not. **Step 4:** PASS + `npm run build`. **Step 5:** Commit + push.

### Task 7: Gerçek veri, kabul, son inceleme

- [ ] **Step 1:** Boş RAM ≥ 2 GB; toplayıcıyı ayrı küçültülmüş pencerede: `python -m ingest.bundesliga.collector` (log `data_lake/logs/bundesliga_*.log`, ~1 saat) → `python -m ingest.bundesliga.loader` → `python -m features.profile_12m` gerekmez (12 ay rotada birleşiyor) → `python -m ingest.dogrula`: eşleşme ≥ %85.
- [ ] **Step 2:** Çapraz kontrol: Kane, Jatta, Kumbedi site değeri = DB; bir takımın km/maç'ı elle.
- [ ] **Step 3:** API reload'suz + Vite; Kane profili, `/karsilastir?ids=<Kane>,1297`, `/kesif` en yüksek hıza göre GER1, bir Bundesliga rakibi; TR/EN; 1280 px başsız Chrome görüntüsü. Telefon kullanıcıda.
- [ ] **Step 4:** Final bütüncül inceleme (en yetenekli model) `39917cc..HEAD`; Critical/Important düzelt (TDD).
- [ ] **Step 5:** Spec "uygulandı" + kabul notları commit + push; bellek.
