# Premier Lig Koşu Verisi Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FotMob maç sayfalarındaki Premier Lig koşu verisini (mesafe, koşu temposu, sprint, en yüksek hız) maç bazında saklayıp profil, karşılaştırma, rakip analizi ve asistanda göstermek.

**Architecture:** Yaklaşım A — `core.match_player_stats` tablosuna 5 sütun; mevcut özetler (`player_match_profile`, `player_profile_12m`) bunları 90 dk + yüzdelikle taşır; takım koşusu istek anında `takim_kosu.py` ile hesaplanır; asistan mevcut araç/kalıp tablolarına eklenir.

**Tech Stack:** Python 3 (psycopg2, pandas, FastAPI, pytest), PostgreSQL (port 5434), React + Vite + react-query, i18n `frontend/src/i18n/{tr,en}.js`.

**Spec:** `docs/superpowers/specs/2026-11-08-premier-lig-kosu-verisi-design.md`

## Global Constraints

- Dal `kosu-verisi`; her task sonunda commit + `git push` (kullanıcı isteği). main'e alma yok (8.8 kapanmadı).
- Testler `backend` klasöründen: `PYTHONPATH=. ../../.venv/Scripts/python.exe -m pytest ...` (venv `KOC_AI\.venv`). Frontend: `npm test`, `npm run build` (lint'teki eski 25 problem önceden var).
- FotMob'a yeni istek yok; ENG1 maç sayfaları önbellekten (max_age 365 gün). `/api` ucu eklenmez.
- Sütun adları: `distance`, `running_distance`, `sprint_distance`, `sprints`, `top_speed` (m, m, m, adet, km/s).
- Fiziksel sıfır kuralı: `distance` varsa eksik `running_distance`/`sprint_distance`/`sprints` = 0, eksik `top_speed` = null; `distance` yoksa beşi null; genel "maçta görünen anahtar = 0" kuralı bu beşe işlemez.
- `top_speed` toplanmaz: dönemin en büyüğü; yüzdelik bu değerden.
- Ortalamalar yalnız koşu verisi olan maçlardan; verisiz maç ortalamayı düşürmez.
- Benzer oyuncu modeline (`ml/similarity*`) dokunulmaz; taktik kuralı eklenmez.
- Her yeni arayüz metni hem `tr.js` hem `en.js`'e; sabit Türkçe metin yok.
- Veri yok mesajı TR: "Koşu verisi yalnız Premier Lig maçlarında var" / EN: "Running data is only available for Premier League matches".
- Deneme/tarama sorularında yazma yapan niyetler (izleme listesine ekle/çıkar) çalıştırılmaz.

## Review Focus

1. Oynamayan yedek ve verisiz 39 maç — "0 km" görünmemeli, ortalamaya ve takım toplamına girmemeli (Task 1, Task 4 testleri).
2. Az dakikalı oyuncu (ör. 15 dk, 2,7 km → 90 dk'da 16 km) — sıralama ve yüzdelikte öne geçmemeli: listelerde 270 dk, yüzdelikte 450 dk şartı (Task 3, Task 6 testleri).
3. PL dışı oyuncu/takım/lig istenince — liste, sayı ya da 0 değil, "yalnız Premier Lig" notu (Task 4, Task 6 testleri).
4. Sezon başı (bu sezon <5 verili maç) — geçen sezona düşülmeli ve sezon etiketi yazılmalı (Task 4 testi).
5. Hem sezon istatistiğinde hem maç profilinde koşu olan oyuncu — profilde iki ayrı "90 dk mesafe" görünmemeli (Task 3 rota testi).

---

### Task 1: Ayrıştırma, migration, yükleyici

**Files:**
- Modify: `backend/ingest/fotmob/oyuncu_mac.py`
- Create: `backend/migrations/023_match_player_physical.sql`
- Test: `backend/tests/test_fm_oyuncu_mac.py`, `backend/tests/test_match_loader.py`

**Interfaces:**
- Produces: `FIZIKSEL_ISTATISTIK: dict[str, str]` (FotMob anahtarı → sütun, spec tablosu), `FIZIKSEL: frozenset[str]` (5 sütun adı); `ISTATISTIK_SUTUNLARI` artık 5 fiziksel sütunu da içerir (loader `ISTATISTIK_TABLO_SUTUNLARI` bunu kendiliğinden alır).

- [ ] **Step 1: Failing tests** — `test_fm_oyuncu_mac.py`'ye mevcut test yardımcılarıyla oyuncu sözlükleri kurarak:
  - `test_fiziksel_degerler_okunur`: grup `physical_metrics` içinde distance 11032, running `{"value": 2769, "total": 11032}`, sprinting `{"value": 35, "total": 11032}`, sprints 3, topspeed 26.8 → satırda `distance == 11032`, `running_distance == 2769`, `sprint_distance == 35`, `sprints == 3`, `top_speed == 26.8`.
  - `test_mesafe_var_sprint_yok_sifir`: distance + topspeed + running var, sprints/sprinting yok → `sprints == 0`, `sprint_distance == 0`.
  - `test_mesafe_var_hiz_yok_null`: topspeed yok → `top_speed is None`.
  - `test_oynamayan_yedek_fiziksel_null`: aynı maçta A'da fiziksel var, B'de hiç yok → B'nin beş alanı `None` (genel 0 kuralı işlemiyor).
  - `test_fiziksel_sutunlar_listede`: `{"distance","running_distance","sprint_distance","sprints","top_speed"} <= set(ISTATISTIK_SUTUNLARI)`.
  - `test_match_loader.py`: mevcut fotmob_tablolari testine fiziksel sütunlu bir oyuncu satırı ekle → `player_stats` satırında `distance` taşınıyor; sütunu olmayan eski parquet satırında `distance` `None`.
- [ ] **Step 2:** Çalıştır → FAIL (`KeyError`/eksik anahtar).
- [ ] **Step 3: Implement** — `_oyuncu_degerleri` fiziksel anahtarları `FIZIKSEL_ISTATISTIK` ile de okur (yalnız `value`); `oyuncu_istatistikleri` döngüsünde fiziksel adlar ayrı dalda sıfır kuralını uygular. `ISTATISTIK_SUTUNLARI` sonuna 5 ad. Migration: `ALTER TABLE core.match_player_stats ADD COLUMN distance REAL, ADD COLUMN running_distance REAL, ADD COLUMN sprint_distance REAL, ADD COLUMN sprints REAL, ADD COLUMN top_speed REAL;` + başlık yorumu.
- [ ] **Step 4:** `pytest tests/test_fm_oyuncu_mac.py tests/test_match_loader.py -q` → PASS; `python migrate.py` → 023 uygulandı.
- [ ] **Step 5:** Tüm backend testleri (`pytest -q`) yeşil; commit `STAGE8 - koşu verisi: FotMob fiziksel alanlar, migration 023` + push.

### Task 2: ENG1 verisini doldurma + doğrulama satırı

**Files:**
- Modify: `backend/ingest/dogrula.py`
- Test: `backend/tests/test_dogrula.py`

**Interfaces:**
- Produces: `dogrula.kosu_kapsami(cur) -> list[tuple[str, int, int]]` (lig, koşu verili maç, toplam maç; yalnız verili > 0 olan ligler); rapora BİLGİ satırı "koşu verisi: ENG1 421/460 maç".

- [ ] **Step 1: Failing test** `test_kosu_kapsami_bilgi`: mevcut dogrula test düzeneğiyle iki ENG1 maçı (biri distance dolu) + bir TUR1 maçı (boş) → `[("ENG1", 1, 2)]`, raporda BİLGİ seviyesinde, KALDI/UYARI değil.
- [ ] **Step 2:** FAIL gör. **Step 3:** Uygula (`count(DISTINCT match_id) FILTER (WHERE distance IS NOT NULL)`). **Step 4:** PASS.
- [ ] **Step 5: Gerçek veri** (boş RAM ≥ 2 GB kontrol et): `cd backend; PYTHONPATH=. python -m ingest.fotmob.matches ENG1` (log `data_lake/logs/kosu_eng1_*.log`; istek sayısı loga bakılarak birkaç taneyi geçmemeli) → `python -m ingest.match_loader` → `SELECT count(*) FILTER (WHERE distance IS NOT NULL), count(DISTINCT match_id) FILTER (WHERE distance IS NOT NULL) FROM core.match_player_stats WHERE competition_ref='ENG1'` → ~12.700 oyuncu-maç, ~421 maç. TUR1'de 0.
- [ ] **Step 6:** Commit + push.

### Task 3: Oyuncu özetleri (sezon + 12 ay) ve profil uçları

**Files:**
- Modify: `backend/features/match_profile.py`, `backend/features/profile_12m.py` (yalnız gerekirse), `backend/players_v2_routes.py`
- Test: `backend/tests/test_match_profile.py`, `backend/tests/test_profile_12m.py`, `backend/tests/test_match_profile_route.py`

**Interfaces:**
- Consumes: Task 1 sütunları.
- Produces:
  - `PROFIL_ISTATISTIKLERI` += `distance`, `running_distance`, `sprint_distance`, `sprints` (90 dk, mevcut mantık).
  - `EN_BUYUK = {"top_speed"}`: `stats["top_speed"] = {"p90": None, "value": <dönem en büyüğü>, "pct": None, "percentile": ...}`; `yuzdelikleri_ekle` değer olarak `p90`, yoksa `value` kullanır.
  - `players_v2_routes.GRUPLAR["physical"] = ["distance", "running_distance", "sprint_distance", "sprints", "top_speed"]`, grup sırasının sonunda (GK dahil). Grup filtresi `p90` **ya da** `value` dolu olanı kabul eder.
  - `GET /players/{id}/match-profile`: oyuncunun en yeni `core.player_season_stats` satırında `physical_metrics_distance_covered` varsa `physical` grubu çıkarılır (sezon bloğu zaten gösteriyor).
  - `GET /players/{id}/physical-matches?n=5` → `{"ok": True, "matches": [{"date","competition","opponent","minutes","distance","sprints","top_speed"}]}` — yalnız `distance IS NOT NULL`, yeniden eskiye; rakip adı `core.team_matches` (`source, match_id, team_ref` ile) `opponent_name`.

- [ ] **Step 1: Failing tests:**
  - `test_mesafe_90dk_yalniz_dolu_maclardan`: 90 dk 10.000 m + 90 dk mesafesiz maç → `distance.p90 == 10000`.
  - `test_en_yuksek_hiz_en_buyuk`: maçlarda 30.1, 34.2, None → `top_speed.value == 34.2`, `p90 is None`.
  - `test_hiz_yuzdeligi`: 5+ oyunculu grupta (≥450 dk) en hızlıya en yüksek yüzdelik.
  - `test_az_dakikali_yuzdelige_girmez`: 200 dk'lık oyuncu `percentile is None` (ESIK_DAKIKA 450 korunur).
  - `test_profile_12m` için aynı top_speed kuralı 12 ayda (iki ligde 31.0 ve 33.5 → 33.5).
  - Rota: `test_fiziksel_grup_sezonda_varsa_gizli`, `test_fiziksel_grup_sezonda_yoksa_gorunur`, `test_physical_matches_yalniz_verili_maclar` (mesafesiz maç listede yok, rakip adı dolu).
- [ ] **Step 2:** FAIL gör. **Step 3:** Uygula. **Step 4:** PASS + tüm backend testleri.
- [ ] **Step 5: Gerçek veri:** `python -m features.match_profile` ve `python -m features.profile_12m` (ön planda; bellek). Kontrol: bir PL oyuncusunun `stats->'distance'->>'p90'` değeri `player_season_stats` `physical_metrics_distance_covered.per90` ile %10'dan az farklı (aynı sezon); bulguyu ledger'a yaz.
- [ ] **Step 6:** Commit + push.

### Task 4: Takım koşusu (`takim_kosu.py`) ve rakip ucu

**Files:**
- Create: `backend/takim_kosu.py`
- Modify: `backend/opponent_routes.py`
- Test: `backend/tests/test_takim_kosu.py`

**Interfaces:**
- Produces:
  - `mac_toplamlari(satirlar) -> list[dict]` (saf): girdi `[(match_id, date, season, competition_ref, team_ref, distance, sprints, sprint_distance)]` → maç×takım başına toplam; takımında hiç `distance` dolu oyuncu olmayan maç×takım dışarıda.
  - `lig_siralamasi(cur, lig: str, sezon: int) -> list[dict]` → `[{club_id, team_ref, name, matches, km_per_match, sprints_per_match, sprint_km_per_match}]` büyükten küçüğe (km 1 ondalık).
  - `takim_kosu(cur, club_id: int) -> dict | None` → `{season, season_label, competition_ref, matches, km_per_match, sprints_per_match, sprint_km_per_match, rank, league_teams, last5: [{date, opponent, km, opponent_km}]}`; takım `clubs.fotmob_id` → `team_ref = f"fm:{fotmob_id}"`; en yeni verili sezon, verili maç < 5 ise bir önceki sezon; veri yoksa `None`.
  - `GET /opponent/{club_id}/physical?mine=<club_id>` → `{"ok": True, "team": takim_kosu|None, "mine": takim_kosu|None}` (`mine` verilmezse ya da aynı kulüpse `None`).

- [ ] **Step 1: Failing tests** (`mac_toplamlari` ve sıralama saf veriyle; `takim_kosu` için sahte cursor ya da mevcut DB test düzeneği):
  - `test_verisiz_mac_ortalamaya_girmez`: 2 maç 110.000 m + 1 verisiz maç → `km_per_match == 110.0`, `matches == 2`.
  - `test_oynamayan_yedek_toplami_bozmaz`: null mesafeli oyuncu toplamı değiştirmez.
  - `test_sira`: 3 takım → en çok koşan `rank == 1`, `league_teams == 3`.
  - `test_son5_rakip_km`: aynı maçtaki diğer team_ref'in toplamı `opponent_km`.
  - `test_sezon_dususu`: bu sezon 3 verili maç, geçen sezon 30 → geçen sezon seçilir, `season_label` geçen sezonun.
  - `test_pl_disi_none`: verisi olmayan takım → `None`; rota `team: None`.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula (sezon etiketi `players_v2_routes.sezon_etiketi`, ad `opponent_routes.gorunen_ad`). **Step 4:** PASS.
- [ ] **Step 5: Çapraz kontrol:** Arsenal (44) için `last5[0].km` = elle `SELECT sum(distance)/1000 ... WHERE match_id=... AND team_ref=...`.
- [ ] **Step 6:** Commit + push.

### Task 5: Arayüz — profil, karşılaştırma, rakip kartı

**Files:**
- Modify: `frontend/src/lib/macVerisi.js`, `frontend/src/pages-v2/KarsilastirMacVerisi.jsx`, `frontend/src/pages-v2/OyunBolumu.jsx`, `frontend/src/pages-v2/PlayerPage.jsx`, `frontend/src/pages-v2/OpponentPage.jsx`, `frontend/src/api/client.js`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`
- Create: `frontend/src/pages-v2/RakipFiziksel.jsx`
- Test: `frontend` mevcut `node --test` dosyalarının yanına `src/lib/macVerisi.test.js` (yoksa oluştur)

**Interfaces:**
- Consumes: Task 3 `physical` grubu + `/physical-matches`; Task 4 `/opponent/{id}/physical`.
- Produces: `MAC_GRUPLARI` += `{grup: "physical", anahtarlar: ["distance","running_distance","sprint_distance","sprints","top_speed"]}` (sıra sonunda, GK dahil); `fizikselMetin(k, s, f, t)` → mesafeler km (1 ondalık; `sprint_distance` m), `sprints` 1 ondalık, `top_speed` "34,2 km/s"; `api.playerPhysicalMatches(id, opts)`, `api.opponentPhysical(id, mine, opts)`.

- [ ] **Step 1: Failing test:** `macSatirlari` fiziksel grubu yalnız `value` dolu `top_speed` olan profilde de döndürür; `fizikselMetin("distance", {p90: 10432})` → `"10,4 km"` (TR biçim yardımcısıyla).
- [ ] **Step 2:** FAIL. **Step 3:** Uygula:
  - `macSatirlari` grup filtresi `p90 != null || value != null`; `StatHucre` `top_speed`'te `value`'yu "km/s" ile, mesafelerde km ile gösterir; verisi olmayan oyuncu hücresinde `t("physical.noData")`.
  - `PlayerPage`: oyuncu sayfasında "Son 5 maç (koşu)" paneli — tablo: tarih, rakip, dk, km, sprint, en yüksek hız; boş listede panel çizilmez.
  - `RakipFiziksel.jsx`: `km_per_match` + "ligde N." , sprint sayısı/mesafesi, `mine` varsa yan sütun, `last5` satırları (biz/rakip km); `team === null` → `t("physical.noData")` notu. `OpponentPage` sağ sütununda `Eksikler` panelinin altına.
  - i18n anahtarları (`physical.title`, `physical.last5`, `physical.noData`, `physical.rank`, `physical.ours`, `physical.kmPerMatch`, `physical.sprints`, `physical.sprintKm`, `domain.stat.distance`, `running_distance`, `sprint_distance`, `sprints`, `top_speed`, `matchProfile.groups.physical`) TR+EN.
- [ ] **Step 4:** `npm test` + `npm run build` yeşil.
- [ ] **Step 5: Tarayıcı** (API reload'suz + Vite): Saka profili (sezon bloğu var → maç profili fiziksel grubu gizli; son 5 maç tablosu), 2025/26'da sezon verisi olmayan bir PL oyuncusu (fiziksel grup görünür), `/karsilastir` Saka – bir Süper Lig oyuncusu ("yalnız Premier Lig"), `/rakip?rakip=44` kart + bir Süper Lig rakibi not; TR/EN; 1280 px ekran görüntüsü. Telefon görünümü kullanıcıya.
- [ ] **Step 6:** Commit + push.

### Task 6: Asistan ve oyuncu arama

**Files:**
- Modify: `backend/recommend_routes.py`, `backend/assistant/konu.py`, `backend/assistant/araclar.py`, `backend/assistant/cevap.py`, `backend/assistant/asistan.py`
- Test: `backend/tests/test_recommend.py`, `backend/tests/test_assistant_konu.py`, `backend/tests/test_assistant_araclar.py`, `backend/tests/test_assistant_cevap.py`, `backend/tests/test_assistant_tarama.py`

**Interfaces:**
- Consumes: Task 3 özet anahtarları, Task 4 `takim_kosu`, `lig_siralamasi`.
- Produces:
  - `recommend_routes.M12_KARSILIK` += `physical_metrics_distance_covered → distance`, `physical_metrics_number_of_sprints → sprints`, `physical_metrics_topspeed → top_speed`; `stat_degeri` `top_speed`'te 12 ay `value` kullanır; `oranli_olcut` `topspeed` için False (en az 1 maç yeter).
  - Ortak desenler `konu.py`'de (cevap.py buradan alır): `KOSU = r"\bkos(?!ova)\w*|\bkm\b|kilometre|distance covered|\bran\b|\brunning\b"`, `SPRINT = r"\bsprint\w*"`, `HIZ = r"en hizli|\bsurat\w*|\bhiz(?:i|ini|lari)?\b|top speed|fastest"` — "Kosova" ve "hızlı kanat bul" eşleşmez (testler: `kosu_sorusu("kosova ligi") is False`; `istenenler("hizli bir kanat bul", ISTENEN_STAT)` fiziksel anahtar içermez).
  - `konu.LISTE_OLCUTLERI` += `(KOSU, "physical_metrics_distance_covered")`, `(SPRINT, "physical_metrics_number_of_sprints")`, `(HIZ, "physical_metrics_topspeed")`; mesafe ve sprintte varsayılan `sort_per90=True`.
  - `konu.LIDER_OLCUTLERI` += aynı desenler → `distance`, `sprints`, `top_speed`; `araclar.LIDER_SUTUNLARI` += bu üçü; `top_speed`'te `max()`, diğerlerinde toplam.
  - `konu.TAKIM_OLCUTLERI` += `(kosu deseni, "running")`; `TakimOlcumGirdi.metrics` Literal'ine `"running"`; `takim_olcumu` `running` için `takim_kosu` sonucunu `a["running"]`'e koyar.
  - Yeni araç `team_running` (`KosuGirdi(league: str | None)`): `lig_siralamasi` ilk 10; lig verilmezse ENG1 + `note: "only_premier_league"`; PL dışı lig → `{"ok": False, "reason": "no_running_data"}`.
  - `konu.kosu_sorusu(norm) -> bool`; asistan: takım adı yok + kosu_sorusu + takım kalıbı ("takim", "team", "sirala") → `team_running`.
  - `cevap.ISTENEN_STAT` başına `(KOSU, ["physical_metrics_distance_covered"])`, `(SPRINT, ["physical_metrics_number_of_sprints"])`, `(HIZ, ["physical_metrics_topspeed"])`; `MAC_ISTENEN` += `(KOSU, ["distance"])`, `(SPRINT, ["sprints"])`, `(HIZ, ["top_speed"])`; `son_maclar` (players_v2_routes) bu üç sütunu da döndürür.
  - Not: koşu istenip oyuncunun/ligin verisi yoksa cevaba `KOSU_YOK` cümlesi (Global Constraints'teki metin); koşu ölçütlü liste PL dışı lig için `list_refused` + aynı not.

- [ ] **Step 1: Failing tests:**
  - `liste_olcutu("premier ligde en cok kosan orta sahalar")` → `{"sort_stat": "physical_metrics_distance_covered", "sort_per90": True}`; "en hizli 10 bek" → topspeed.
  - `stat_degeri` 12 ay düşüşü: sezonsuz oyuncuda `distance` p90 döner; `top_speed` `value`.
  - Liste: 200 dk'lık 16 km/90 oyuncu sıralamaya girmez (270 dk).
  - `lider_olcutu("arsenalin en cok kosan oyuncusu")` → `distance`; `lider_satirlari` top_speed en büyüğü alır.
  - `takim_olcutleri("arsenal mac basi kac km kosuyor")` → `["running"]`.
  - `team_running` lig yok → ENG1 + not; "super lig" → `no_running_data`.
  - Cevap: Süper Lig oyuncusu "son macta kac km kostu" → metinde `KOSU_YOK`, sayı yok; PL oyuncusu → km değeri.
  - `test_assistant_tarama.py`'ye 6 koşu sorusu (beklenen niyet + araç), yazma niyeti yok.
- [ ] **Step 2:** FAIL. **Step 3:** Uygula. **Step 4:** PASS + tüm backend testleri.
- [ ] **Step 5:** Commit + push.

### Task 7: Niyet modeli şablonları + yeniden eğitim

**Files:**
- Modify: `backend/assistant/veri_uret.py` (`SINAV_SONRASI` yanına `KOSU_SABLONLARI` sözlüğü, aynı döngüyle eklenir)
- Test: `backend/tests/test_assistant_konu.py::test_kosu_sorulari_modelle` (yeni)

**Interfaces:**
- Consumes: Task 6 araç/niyet eşlemesi.

- [ ] **Step 1:** Test: 8 koşu sorusu (oyuncu son maç km → player_stats; en çok koşan oyuncular → find_players; takım km / en çok koşan takım → team_analysis; iki oyuncunun koşusu → compare_players) modelle beklenen niyet.
- [ ] **Step 2:** Eski modelle FAIL gör. **Step 3:** Şablonları ekle (her niyet için 10–15, adsız/adlı karışık, TR+EN). Model yedeği: `models/intent_dl`, `models/intent_ml.joblib` → oturum scratchpad `niyet_yedek_kosu/`. Boş RAM'e bak; `python -m assistant.niyet` (log `data_lake/logs/niyet_kosu_*.log`).
- [ ] **Step 4:** Ölçüt: geliştirme seti 30/30, test macro-F1 ≥ 0,80, yeni test PASS, tüm backend testleri. Tutmazsa yedeği geri koy ve kullanıcıya sor.
- [ ] **Step 5:** Commit (model ağırlıkları git dışı; yalnız kod + rapor) + push.

### Task 8: Kabul ve kapanış

- [ ] **Step 1:** API reload'suz + Vite; asistanda 6 soru (Saka son maç km; PL'de en çok koşan orta sahalar; Arsenal maç başı km; en çok koşan takım; Süper Lig'de en hızlı oyuncu → yalnız PL notu; Saka – Ödegaard koşu karşılaştırması). Deneme kayıtlarını `core.assistant_log`'dan sil (id'leri not et).
- [ ] **Step 2:** Final bütüncül inceleme (bağımsız, en yetenekli model) `883db2b..HEAD`; Critical/Important düzelt.
- [ ] **Step 3:** Spec durumunu "uygulandı" yap, kabul notları commit'i (`STAGE8 - koşu verisi: kabul notları`) + push.
- [ ] **Step 4:** 8.8 ölçüm tabanını yeniden koy: o anki zaman damgası belleğe; kullanıcıya bildir.
