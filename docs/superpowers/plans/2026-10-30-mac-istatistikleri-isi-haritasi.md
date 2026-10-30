# Maç başı istatistikler ve ısı haritası (8.7a) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** FotMob maç sayfalarından maç başı oyuncu istatistiklerini ve ısı haritası noktalarını toplayıp saklamak, oyuncu × sezon × lig özetini (90 dk, yüzdelik, ısı ızgarası, ortalama pozisyon) hesaplamak ve oyuncu profilinde iki panelde göstermek.

**Architecture:** Mevcut FotMob maç toplayıcısı (`ingest/fotmob/matches.py`) aynı sayfadan `playerStats`'ı ayrıştırır, sayfada `heatmapUrl` varsa ısı haritası ucunu da indirir; iki yeni parquet `match_loader` ile iki ham tabloya yüklenir; yeni `features/match_profile.py` haftalık zincirde özet tabloyu yazar; yeni API ucu özet satırını okur; `OyunBolumu.jsx` profilde iki panel çizer.

**Tech Stack:** Python 3.12, psycopg2, pandas/parquet, FastAPI, PostgreSQL (port 5434), React + react-query + i18next, SVG.

**Spec:** `docs/superpowers/specs/2026-10-30-mac-istatistikleri-isi-haritasi-design.md`

## Global Constraints

- Backend testleri: `bash -c 'cd backend && PYTHONIOENCODING=utf-8 ../../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider'` (her task sonunda tam paket yeşil).
- Frontend: `bash -c 'cd frontend && npm test && npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/assistant src/router.jsx src/lazyPages.jsx src/main.jsx && npm run build'`.
- Her arayüz metni iki dilli: `frontend/src/i18n/tr.js` ve `en.js`; bileşende sabit Türkçe metin yok.
- Dosyalar CRLF satır sonlu; düzenlemede satır sonu korunur.
- FotMob istekleri yalnız `PoliteHttpClient(min_delay=2.0)` ile; biten maç sayfası ve ısı haritası `max_age=365 * GUN`.
- İstatistik eşlemesi FotMob'un sabit `key` alanıyla yapılır, görünen etiketle değil.
- **Sıfır kuralı:** maçta herhangi bir oyuncuda görünen anahtar, görünmediği oyuncu için 0 (kesirde ok=0, total=0); maçta hiçbir oyuncuda görünmeyen anahtar null.
- Yüzdelik: aynı sezon + lig + mevki grubu, **≥450 dakika**, grupta **en az 5** oyuncu; `dispossessed`, `dribbled_past`, `fouls`, `goals_conceded` ters.
- Isı ızgarası **21 sütun × 14 satır**, satır satır (index = satır × 21 + sütun); sütun x (0–105, 5 m), satır y (0–68).
- Saha çizimi dikey, hücum yukarı: FotMob (x, y) → SVG (cx = y, cy = 105 − x).
- Maç toplayıcısının varsayılan sezon sayısı **2**.
- Ağdan uzun tarama (Task 8) kullanıcı onayıyla başlar.

## Review Focus

- Ligde hiç verilmeyen istatistik (SRB1'de xG) 0 değil null kalmalı; profilde satır olarak hiç görünmemeli → Task 1 ve Task 4 testleri.
- `playerStats`'ta görünen ama dakikası 0/None olan oyuncu (oyuna girmeyen yedek) bölme hatası vermemeli, özete girmemeli → Task 4 testi.
- `core.players`'ta eşleşmeyen FotMob oyuncusu (player_id null) ham tabloya yazılmalı, özette atlanmalı, hata vermemeli → Task 3 ve Task 4 testleri.
- Sezon içinde iki takip edilen lig arasında transfer olan oyuncu: profil şu anki kulübün ligindeki satırı göstermeli → Task 5 testi.
- Sınırdaki nokta (x=105, y=68) ve aralık dışı nokta (x<0) ızgaranın kenar hücresine düşmeli, IndexError vermemeli → Task 4 testi.

---

### Task 1: Maç başı oyuncu istatistiklerini ayrıştırma

**Files:**
- Create: `backend/ingest/fotmob/oyuncu_mac.py`
- Modify: `backend/ingest/fotmob/parsers.py` (`parse_match`)
- Test: `backend/tests/test_fm_oyuncu_mac.py`

**Interfaces:**
- Produces (`ingest/fotmob/oyuncu_mac.py`):
  - `FOTMOB_ISTATISTIK: dict[str, str]` — FotMob `key` → temel ad. Tam liste:
    `minutes_played→minutes, rating_title→rating, goals→goals, assists→assists, total_shots→total_shots, expected_goals→xg, expected_assists→xa, accurate_passes→passes, passes_into_final_third→passes_final_third, chances_created→chances_created, long_balls_accurate→long_balls, accurate_crosses→crosses, touches→touches, touches_opp_box→touches_opp_box, dribbles_succeeded→dribbles, dispossessed→dispossessed, matchstats.headers.tackles→tackles, interceptions→interceptions, clearances→clearances, shot_blocks→blocks, recoveries→recoveries, dribbled_past→dribbled_past, defensive_actions→defensive_actions, ground_duels_won→ground_duels, aerials_won→aerial_duels, duel_won→duels_won, duel_lost→duels_lost, fouls→fouls, was_fouled→was_fouled, saves→saves, saves_inside_box→saves_inside_box, goals_conceded→goals_conceded, goals_prevented→goals_prevented, expected_goals_on_target_faced→xgot_faced, keeper_diving_save→diving_saves, keeper_high_claim→high_claims, keeper_sweeper→sweeper_actions, punches→punches, player_throws→throws`
  - `KESIRLI: frozenset[str]` = `{"passes", "long_balls", "crosses", "dribbles", "ground_duels", "aerial_duels"}` → sütunlar `<ad>_ok`, `<ad>_total`.
  - `ISTATISTIK_SUTUNLARI: list[str]` — eşlemedeki sırayla, kesirliler iki sütuna açılmış.
  - `oyuncu_istatistikleri(content: dict, match_id: int) -> list[dict]` — satır: `match_id, team_fotmob_id, player_fotmob_id, opta_id (str|None), name, is_goalkeeper` + `ISTATISTIK_SUTUNLARI`. `stats` listesi boş oyuncu atlanır.
- Produces (`parse_match`): dönen sözlüğe `"player_stats": oyuncu_istatistikleri(content, mac_id)`; `"match"` sözlüğüne `"heatmap_path": content.get("heatmapUrl")` (göreli yol ya da None).

- [ ] **Step 1: Failing tests** (`tests/fixtures/fm_match_TUR1_5904767.html.gz`, `fm_match_SRB1_1000015153.html.gz`, `fm_match_MKD1_5804949.html.gz`)

```python
def test_tur1_oyuncu_istatistikleri():
    v = parse_match(_fixture("fm_match_TUR1_5904767.html"))
    s = v["player_stats"]
    assert len(s) >= 29 and all(r["match_id"] == 5904767 for r in s)
    r = next(r for r in s if not r["is_goalkeeper"] and r["passes_total"])
    assert r["passes_ok"] <= r["passes_total"] and r["minutes"] > 0 and r["opta_id"]
    # Sıfır kuralı: ortası olmayan oyuncu 0/0, xG'si olmayan 0
    orta_yok = [r for r in s if not r["is_goalkeeper"] and r["crosses_total"] == 0]
    assert orta_yok and all(r["crosses_ok"] == 0 for r in orta_yok)
    assert all(r["xg"] is not None for r in s if not r["is_goalkeeper"])
    assert v["match"]["heatmap_path"].startswith("/api/data/heatmap/match/5904767/")

def test_srb1_xg_yok_null():
    s = parse_match(_fixture("fm_match_SRB1_1000015153.html"))["player_stats"]
    assert s and all(r["xg"] is None and r["xa"] is None for r in s)
    assert parse_match(_fixture("fm_match_SRB1_1000015153.html"))["match"]["heatmap_path"] is None

def test_kalecide_kalecilik_saha_oyuncusunda_null():
    s = parse_match(_fixture("fm_match_TUR1_5904767.html"))["player_stats"]
    kaleci = [r for r in s if r["is_goalkeeper"]]
    assert len(kaleci) == 2 and all(r["saves"] is not None for r in kaleci)

def test_mkd1_istatistik_yok():
    assert parse_match(_fixture("fm_match_MKD1_5804949.html"))["player_stats"] == []

def test_bilinmeyen_anahtar_atlanir():
    content = {"playerStats": {"1": {"id": 1, "teamId": 9, "optaId": "77", "name": "X", "isGoalkeeper": False,
               "stats": [{"key": "attack", "stats": {"Yeni": {"key": "brand_new", "stat": {"value": 3}},
                                                     "Touches": {"key": "touches", "stat": {"value": 40}}}}]}}}
    (r,) = oyuncu_istatistikleri(content, 5)
    assert r["touches"] == 40 and "brand_new" not in r and r["passes_ok"] is None
```

Kalecilik anahtarları saha oyuncusunda: maçta bir kalecide görünüyorsa sıfır kuralı saha oyuncusuna 0 yazar — **kalecilik sütunları (`saves` … `throws`) sıfır kuralının dışındadır**, kaleci olmayan oyuncuda null kalır. Test: `assert all(r["saves"] is None for r in s if not r["is_goalkeeper"])` ilk teste eklenir.

- [ ] **Step 2: Run** `... pytest tests/test_fm_oyuncu_mac.py -q` → FAIL (modül yok).
- [ ] **Step 3: Implement** `oyuncu_mac.py` ve `parse_match` eklemesi. Kesir: `stat["value"]` → `_ok`, `stat["total"]` → `_total`; sayı: `stat["value"]` (float/int). Sıfır kuralı iki geçiş: önce maçtaki tüm anahtarları topla, sonra satırları doldur.
- [ ] **Step 4: Run** aynı komut → PASS; tam backend paketi yeşil (`test_fm_parsers.py` eski beklentileri bozulmamalı).
- [ ] **Step 5: Commit** `git commit -m "STAGE8 - 8.7a: parse per-match player stats"`

### Task 2: Isı haritası toplama + maç toplayıcısı

**Files:**
- Modify: `backend/ingest/fotmob/oyuncu_mac.py` (`parse_heatmap`)
- Modify: `backend/ingest/fotmob/matches.py` (`VERILER`, `SEZON_SAYISI`, `collect`, `run_league`, `main`)
- Create: `backend/tests/fixtures/fm_heatmap_5904767.json.gz` (bir kez ağdan: `PoliteHttpClient().get_text(BASE + heatmap_path, max_age=365*GUN)` → gzip)
- Test: `backend/tests/test_fm_oyuncu_mac.py`, `backend/tests/test_fm_matches.py` (yeni)

**Interfaces:**
- Consumes: Task 1 `parse_match` (`player_stats`, `match["heatmap_path"]`).
- Produces:
  - `parse_heatmap(metin: str, opta_esleme: dict[str, int], match_id: int) -> tuple[list[dict], int]` — satır `{match_id, player_fotmob_id, xs: list[float], ys: list[float]}`; ikinci değer eşleşmeyen Opta anahtarı sayısı. Anahtar `"p<optaId>"`, noktalar `<circle cx=".." cy="..">`. Geçersiz JSON → `ParseError`.
  - `matches.VERILER = ("teams", "lineups", "events", "shots", "unavailable", "player_stats", "touches")`; `matches.SEZON_SAYISI = 2` (`collect`, `run_league`, `main` varsayılanı).
  - `collect`: `heatmap_path` varsa `BASE + heatmap_path` indirilir; `FetchError`/`ParseError` → `run.failed(f"{key} maç {id} ısı haritası: {hata}")`, maçın diğer verisi yine eklenir. Döngü sonunda maç var ama `player_stats` boşsa `run.skipped(f"{key}: maç başı oyuncu istatistiği kaynakta yok")`.

- [ ] **Step 1: Failing tests**

```python
def test_parse_heatmap_opta_eslesmesi():
    metin = _gz("fm_heatmap_5904767.json")
    stats = parse_match(_fixture("fm_match_TUR1_5904767.html"))["player_stats"]
    esleme = {r["opta_id"]: r["player_fotmob_id"] for r in stats if r["opta_id"]}
    satirlar, eslesmeyen = parse_heatmap(metin, esleme, 5904767)
    assert len(satirlar) >= 25 and eslesmeyen == 0
    assert all(len(r["xs"]) == len(r["ys"]) > 0 for r in satirlar)
    assert all(0 <= x <= 105 and 0 <= y <= 68 for r in satirlar for x, y in zip(r["xs"], r["ys"]))

def test_parse_heatmap_eslesmeyen_sayilir():
    metin = json.dumps({"players": {"p1": '<circle cx="1" cy="2" r="7.5"/>', "p2": '<circle cx="3" cy="4" r="7.5"/>'}})
    satirlar, eslesmeyen = parse_heatmap(metin, {"1": 10}, 7)
    assert satirlar == [{"match_id": 7, "player_fotmob_id": 10, "xs": [1.0], "ys": [2.0]}] and eslesmeyen == 1
```

`test_fm_matches.py` — `matches.fikstur_topla`'yı iki bitmiş maç döndüren sahteyle değiştir; sahte istemci URL → metin (TUR1 sayfası + ısı haritası; ikinci maç SRB1 sayfası). Durumlar:
  - `test_isi_haritasi_ve_istatistik_toplanir`: `sonuc["player_stats"]` iki maçtan, `sonuc["touches"]` yalnız TUR1 maçından.
  - `test_isi_haritasi_hatasi_maci_dusurmez`: ısı haritası URL'si `FetchError` atar → `run.items_failed == 1`, `sonuc["player_stats"]` yine TUR1 satırlarını içerir.
  - `test_istatistiksiz_lig_kaynakta_yok`: yalnız MKD1 sayfası → `run.items_skipped == 1`.
  - `test_varsayilan_iki_sezon`: `inspect.signature(matches.collect).parameters["sezon_sayisi"].default == 2`.

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** Isı haritası fixture'ını bir kez indir ve kaydet (ağ: tek istek).
- [ ] **Step 4: Run** → PASS; tam paket yeşil.
- [ ] **Step 5: Commit** `"STAGE8 - 8.7a: collect heatmaps, two seasons by default"`

### Task 3: Ham tablolar + yükleme

**Files:**
- Create: `backend/migrations/021_match_player_stats.sql`
- Modify: `backend/ingest/match_loader.py` (`fotmob_tablolari`, `yaz`, sütun listeleri, `calistir` çıktısı)
- Test: `backend/tests/test_match_loader.py`

**Interfaces:**
- Consumes: Task 1 `ISTATISTIK_SUTUNLARI`; Task 2 parquet'leri `match_player_stats`, `match_touches` (`_fotmob_oku` `VERILER` üzerinden okur).
- Produces:
  - `core.match_player_stats (source, match_id, team_ref, player_ref, player_id, club_id, opta_id, name, is_goalkeeper, date, season, competition_ref, <ISTATISTIK_SUTUNLARI>)`, PK `(source, match_id, player_ref)`, indeks `(player_id, season)`; sayı sütunları `REAL`.
  - `core.match_player_touches (source, match_id, team_ref, player_ref, player_id, club_id, date, season, competition_ref, xs REAL[], ys REAL[])`, PK `(source, match_id, player_ref)`, indeks `(player_id, season)`.
  - `core.player_match_profile` (spec §5; `heat_season INTEGER[]`, `heat_last5 INTEGER[]`, `avg_season JSONB`, `avg_last5 JSONB`, `stats JSONB`), PK `(player_id, season, competition_ref)`.
  - `fotmob_tablolari(veri)` sözlüğüne `"player_stats"`, `"touches"` (satırda `source='fotmob'`, `team_ref='fm:<id>'`, `player_ref='fm:<id>'`, `date/season/competition_ref` maçın `info` satırından, `season = sezon_kimligi(info.season)`); `xs/ys` Python `list[float]`.
  - `yaz`: iki tabloyu `source` bazında silip yazar; `player_id = esleme["oyuncu"].get(player_ref)`, `club_id = esleme["kulup"].get(team_ref)`.

- [ ] **Step 1: Failing tests**
  - `test_fotmob_tablolari_oyuncu_istatistikleri` (saf): TUR1 fixture → `parse_match` → DataFrame'ler → `fotmob_tablolari` → `player_stats` satırlarında `team_ref` `"fm:"` ile başlar, `season` ve `competition_ref` dolu, `touches` boş liste (fixture'da touches DataFrame'i boş).
  - `@pytest.mark.db test_yaz_eslesmeyen_oyuncu_null`: geçici kulüp + oyuncu (fotmob_id eşleşen) ve eşleşmeyen bir satır `yaz(cur, "pytest_fm", ...)` → eşleşen satırda `player_id` dolu, diğerinde NULL; `xs` diziden okunur. `source='pytest_fm'` satırları test sonunda silinir.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** migration + yükleyici. Migration'ı uygula: `cd backend && ../../.venv/Scripts/python.exe migrate.py` → `021_match_player_stats.sql` uygulandı.
- [ ] **Step 4: Run** → PASS; tam paket yeşil.
- [ ] **Step 5: Commit** `"STAGE8 - 8.7a: match player stats and touches tables"`

### Task 4: Sezon özeti (90 dk, yüzdelik, ızgara)

**Files:**
- Create: `backend/features/match_profile.py`
- Modify: `backend/ingest/pipeline.py` (`haftalik`: `match_loader`'dan hemen sonra `_guvenli("maç profili", match_profile.calistir)`)
- Test: `backend/tests/test_match_profile.py`, `backend/tests/test_pipeline.py`

**Interfaces:**
- Consumes: Task 3 tabloları; `core.players.position` (Goalkeeper/Defender/Midfield/Attack).
- Produces:
  - Sabitler: `ESIK_DAKIKA = 450`, `EN_AZ_GRUP = 5`, `SUTUN, SATIR = 21, 14`, `TERS = {"dispossessed", "dribbled_past", "fouls", "goals_conceded"}`,
    `PROFIL_ISTATISTIKLERI = ["passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa", "touches", "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed", "tackles", "interceptions", "recoveries", "clearances", "blocks", "dribbled_past", "duels_won", "ground_duels", "aerial_duels", "was_fouled", "fouls", "saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions", "punches"]` (kesirliler `KESIRLI`'den: 90 dk = `_ok` toplamı, `pct` = Σok/Σtotal×100 yuvarlanmış int, total 0 → None).
  - `mevki_grubu(position: str | None) -> str | None` → `GK/DEF/MID/ATT`.
  - `p90(toplam: float, dakika: float) -> float | None` (dakika ≤ 0 → None; 2 ondalık).
  - `yuzdelik(deger: float, grup: list[float], ters: bool = False) -> int` = round(100 × (#küçük + 0,5 × #eşit) / n); ters ise değerler negatiflenir.
  - `izgara(xs, ys) -> list[int]` (uzunluk 294; sütun = min(max(int(x / 5), 0), 20), satır = min(max(int(y / (68/14)), 0), 13)).
  - `ortalama(xs, ys) -> dict | None` (`{"x", "y"}` 1 ondalık).
  - `ozetle(cur) -> int` — her `competition_ref`'in en yeni iki sezonu için satırları yazar (önce `DELETE FROM core.player_match_profile`); yazılan satır sayısını döner. İstatistiğin 90 dk paydası yalnız o istatistiğin null olmadığı maçların dakikası; dakikası 0/None maç ve `player_id` NULL satır atlanır. "Son 5 maç" = satırın sezon + liginde noktası olan en yeni 5 maç.
  - `calistir()` — `ingest_run("features", "match_profile")` içinde `ozetle`, `run.ok(n)`.

- [ ] **Step 1: Failing tests** (saf)

```python
def test_yuzdelik_ve_ters():
    assert yuzdelik(5, [1, 2, 3, 4, 5]) == 90
    assert yuzdelik(1, [1, 2, 3, 4, 5], ters=True) == 90

def test_izgara_sinirlar():
    g = izgara([0, 105, 104.9, -3], [0, 68, 34, 70])
    assert len(g) == 294 and sum(g) == 4
    # (0,0) → 0; (105,68) → son hücre; (104.9,34) → satır 7 son sütun; (-3,70) → kenara kırpılır
    assert g[0] == 1 and g[13 * 21 + 20] == 1 and g[7 * 21 + 20] == 1 and g[13 * 21 + 0] == 1

def test_p90_ve_ortalama():
    assert p90(9, 180) == 4.5 and p90(3, 0) is None
    assert ortalama([10, 20], [30, 40]) == {"x": 15.0, "y": 35.0} and ortalama([], []) is None
```

  DB testleri (`@pytest.mark.db`, geçici kulüp/oyuncular + `source='fotmob'` olmayan, `competition_ref='PYT1'` satırları; sonda silinir):
  - `test_ozet_esik_ve_grup`: 6 orta saha (5'i ≥450 dk, biri 300 dk) → 300 dk'lık oyuncunun `percentile` null, `p90` dolu; diğerlerinde yüzdelik dolu; `peer_count == 5`.
  - `test_grupta_bes_kisiden_az`: 4 oyunculuk grup → herkesin `percentile` null.
  - `test_null_istatistik_ozette_null`: `xg` hep NULL → `stats["xg"]["p90"] is None`; bazı maçlarda NULL → payda yalnız dolu maçların dakikası.
  - `test_dakikasiz_ve_eslesmeyen_atlanir`: `minutes=0` satırı ve `player_id NULL` satırı hata vermez, sayılmaz.
  - `test_son5_ve_izgara`: 7 maçlık noktalar → `heat_matches_last5 == 5`, `heat_matches_season == 7`, `avg_last5` son 5 maçın noktalarından.
  - `test_transferli_iki_satir`: aynı sezonda iki lig → iki satır.
  - `test_pipeline.py`: `cagrilar` fikstürüne `match_profile.calistir` sahtesi; `test_mac_detaylari_fiksturden_sonra_yukleme_en_sonda` → `adlar[-3:] == ["mac_yukle", "mac_profili", "olay_uret"]`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS, tam paket yeşil.
- [ ] **Step 5: Commit** `"STAGE8 - 8.7a: per-season match profile"`

### Task 5: API ucu

**Files:**
- Modify: `backend/players_v2_routes.py` (`GET /{player_id}/match-profile`)
- Test: `backend/tests/test_match_profile_route.py`

**Interfaces:**
- Consumes: Task 4 `core.player_match_profile`, `PROFIL_ISTATISTIKLERI`, `SUTUN`, `SATIR`, `ESIK_DAKIKA`.
- Produces: spec §7 biçimi. Grup tanımı ucun yanında: `GRUPLAR = {"goalkeeping": ["saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions", "punches"], "passing": ["passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa"], "attack": ["touches", "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed"], "defense": ["tackles", "interceptions", "recoveries", "clearances", "blocks", "dribbled_past"], "duels": ["duels_won", "ground_duels", "aerial_duels", "was_fouled", "fouls"]}`; sıra GK → `goalkeeping, passing`, diğer → `passing, attack, defense, duels`. `p90` None olan istatistik listeye girmez; boş kalan grup listeye girmez.
- Satır seçimi: oyuncunun kulübünün `competition_key`'i ile eşleşen en yeni sezon satırı; yoksa en yeni sezonda en çok dakikalı satır; hiç yoksa `coverage` iki alanı false, diğer alanlar null.
- `coverage.stats` = en az bir istatistik dolu; `coverage.heatmap` = `heat_matches_season > 0`; ısı haritası yoksa `heatmap: null`.

- [ ] **Step 1: Failing tests** (`client` fikstürü + geçici satırlar): biçim ve grup sırası (orta saha); kaleci grup sırası `["goalkeeping", "passing"]`; transferli oyuncuda kulübün ligindeki satır seçilir; özet yoksa `coverage == {"stats": False, "heatmap": False}`; olmayan oyuncu 404.
- [ ] **Step 2–4:** FAIL → implement → PASS, tam paket yeşil.
- [ ] **Step 5: Commit** `"STAGE8 - 8.7a: match-profile endpoint"`

### Task 6: Profil panelleri

**Files:**
- Create: `frontend/src/lib/oyunStili.js`, `frontend/src/pages-v2/OyunBolumu.jsx`, `frontend/tests/oyunStili.test.mjs`
- Modify: `frontend/src/components/pitch.jsx` (`HeatMap`), `frontend/src/api/client.js` (`playerMatchProfile`), `frontend/src/pages-v2/PlayerPage.jsx` ("Bu sezon" panelinin altına `<OyunBolumu playerId={id} />`), `frontend/src/i18n/tr.js`, `en.js`

**Interfaces:**
- Consumes: Task 5 cevabı.
- Produces:
  - `oyunStili.js`: `hucre(i, cols, rows) -> {x, y, w, h}` (SVG, dikey saha; sütun c → y = 105 − (c+1)×105/cols, satır r → x = r×68/rows), `nokta({x, y}) -> {cx: y, cy: 105 - x}`, `yuzdelikTonu(p) -> "high" | "mid" | "low" | null` (≥67 / 34–66 / ≤33 / null), `ISTATISTIK_ANAHTARLARI` (Task 5'teki 30 anahtar), `GRUP_ANAHTARLARI` (5 grup).
  - `pitch.jsx`: `export function HeatMap({ grid, cols, rows, avg, className })` — hücre opaklığı `sayı / max`, `feGaussianBlur` ile yumuşatma, ortalama pozisyon dairesi; `role="img"` + `aria-label` çeviriden.
  - `OyunBolumu.jsx`: `export default function OyunBolumu({ playerId })` — `useQuery(["player", id, "match-profile"])`; iki `Panel`: ısı haritası (düğmeler "Bu sezon"/"Son 5 maç", `role="tablist"`, ok tuşları) ve maç istatistikleri (üst not, grup başlıkları, satır: ad, 90 dk değeri, varsa `%pct` isabet, yüzdelik çubuğu + sayı; ton renkleri mevcut tema değişkenlerinden). Veri yok → tek not.
  - i18n: `player.matchProfile.{heatTitle, statsTitle, season, last5, matchesNote, attackUp, noHeatmap, noStats, peersNote, minMinutesNote, accuracy}` ve `player.matchProfile.group.<grup>`, `player.matchProfile.stat.<anahtar>` (tr + en).

- [ ] **Step 1: Failing tests** (`oyunStili.test.mjs`)

```js
assert.deepEqual(nokta({ x: 15, y: 9 }), { cx: 9, cy: 90 });          // sol bek solda, kendi yarısında
assert.deepEqual(hucre(0, 21, 14), { x: 0, y: 100, w: 68 / 14, h: 5 });
assert.equal(yuzdelikTonu(67), "high"); assert.equal(yuzdelikTonu(50), "mid");
assert.equal(yuzdelikTonu(33), "low"); assert.equal(yuzdelikTonu(null), null);
for (const k of ISTATISTIK_ANAHTARLARI) for (const d of [tr, en]) assert.equal(typeof bul(d, `player.matchProfile.stat.${k}`), "string");
assert.equal(ISTATISTIK_ANAHTARLARI.length, 30);
```
- [ ] **Step 2–4:** FAIL → implement → frontend komutu (Global Constraints) yeşil.
- [ ] **Step 5: Görsel kontrol** — API + Vite açıkken başsız Chrome ile (`chrome.exe --headless=new --window-size=1280,2200 --screenshot`) bir TUR1 ve bir SRB1 oyuncu profili, ayrıca 390 px; görüntüler scratchpad'e. Taşma yok, ısı haritası dikey, düğmeler çalışıyor (DOM ile).
- [ ] **Step 6: Commit** `"STAGE8 - 8.7a: heatmap and match stats panels"`

### Task 7: Doğrulama raporu + belgeler

**Files:**
- Modify: `backend/ingest/dogrula.py` (yeni bölüm "Maç başı istatistik ve ısı haritası kapsamı"), `backend/ingest/README.md`
- Test: `backend/tests/test_dogrula.py`

**Interfaces:**
- Produces: `mac_istatistik_kapsami(cur) -> dict[str, dict]` — lig → `{"mac": int, "istatistik_mac": int, "isi_mac": int, "eslesme": float | None}` (en yeni sezon; `eslesme` = player_id dolu satır oranı). `istatistik_degerlendir(key, k) -> list[tuple[str, str]]`: `istatistik_mac == 0` → `("info", f"{key}: maç başı istatistik kaynakta yok")`; `eslesme < 0.8` → `("warn", ...)`; aksi boş.
- [ ] **Step 1: Failing test** `istatistik_degerlendir` için üç durum (yok → info, düşük eşleşme → warn, iyi → []).
- [ ] **Step 2–4:** FAIL → implement (bölüm `main`'de tablo olarak yazılır) → PASS.
- [ ] **Step 5: README** — `ingest/README.md`'de maç detayları bölümüne: iki yeni parquet, ısı haritası ucu, sıfır kuralı, 2 sezon varsayılanı, `features.match_profile` adımı.
- [ ] **Step 6: Commit** `"STAGE8 - 8.7a: validation coverage and docs"`

### Task 8: Gerçek veri ve kabul (kullanıcı onayıyla)

- [ ] **Step 1:** Kullanıcıya tarama süresini (6–8 saat) söyle, onay al; `python -m ingest.fotmob.matches` (tüm ligler, 2 sezon) arka planda; bekçi (Monitor) log + hata satırlarını izler.
- [ ] **Step 2:** `python -m ingest.match_loader` → `python -m features.match_profile` → `python -m ingest.dogrula`; 0 KALDI.
- [ ] **Step 3: Yön kontrolü** — TUR1'de `sub_position = 'Left-Back'` olan ve `avg_season` dolu oyuncuların ortalama `y` değeri < 34, `Right-Back` olanların > 34; forvetlerin ortalama `x`'i defanslardan büyük. Sonuç ledger'a.
- [ ] **Step 4:** API + Vite açık; kullanıcıyla tanıdığı oyuncuların profillerine bakılır (ısı haritası, yüzdelikler). İstenen düzeltmeler ayrı commit.
