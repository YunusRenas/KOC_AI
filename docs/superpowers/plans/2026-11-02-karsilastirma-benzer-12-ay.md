# 8.7d — Karşılaştırma + benzer oyuncu (son 12 ay) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 8.7a maç verisinden oyuncu başına "son 12 ay" özeti hesaplayıp karşılaştırma ekranında göstermek ve benzer oyuncu modeline ikinci (maç verili) bir model eklemek.

**Architecture:** `features/profile_12m.py` 12 ay özetini `core.player_profile_12m`'ye yazar (8.7a yardımcıları yeniden kullanılır). Yeni API ucu bu tabloyu okur; karşılaştırma sayfasına yeni bir tablo bölümü eklenir. `ml/similarity.py` iki model kurar (`sezon` = bugünkü, `mac12` = yeni), raporlar, kayıtlı kazanana göre `core.player_similar`'ı tek işlemde yazar.

**Tech Stack:** Python 3.12, psycopg2, pandas/numpy, scikit-learn, FastAPI; React + TanStack Query + react-i18next, Vite, `node --test`.

**Spec:** `docs/superpowers/specs/2026-11-02-karsilastirma-benzer-12-ay-design.md`

## Global Constraints

- Dal: `karsilastir-benzer-8-7d`. Commit mesajı `STAGE8 - …` ile başlar, `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` ile biter. Push yalnız kullanıcı "github'a gönder" deyince.
- Komutlar `backend/` içinden: `PYTHONIOENCODING=utf-8 PYTHONPATH=. ../../.venv/Scripts/python.exe -m pytest -q -p no:warnings <yol>`; Bash'te `python -` kullanılırsa `< /dev/null`.
- Frontend: `cd frontend && npm test && npm run lint && npm run build`.
- Pencere: `window_end` = `core.match_player_stats` içinde `minutes > 0` olan en son `date`; `window_start = window_end - 365 gün`; dahil olan: `window_start <= date <= window_end`.
- Yüzdelik: aynı **ana lig** + aynı mevki grubu, pencerede `minutes >= 450` (`ESIK_DAKIKA`), grupta en az 5 (`EN_AZ_GRUP`), `TERS` istatistiklerde ters yön. Lig gücü düzeltmesi YOK.
- Isı ızgarası 21×14 (`izgara`), bölge özeti `opponent_play.izgara_ozeti`.
- Bütün yeni arayüz metinleri `frontend/src/i18n/tr.js` ve `en.js`'ye; TR/EN anahtar kümesi aynı.
- Ağır işlerden (profil hesabı, benzerlik eğitimi) önce boş RAM kontrol edilir; API `--reload` olmadan çalışır; API/Vite kullanıcı istemeden yeniden başlatılmaz.
- `ml/roles.py` `ml.similarity`'den `PROFIL, profil_matrisi, veri` alıyor: bu adlar ve davranışları değişmez.
- Spec'te "Transfermarkt mevkisi" diye geçen konum `core.player_positions` (`is_main`) tablosudur; `pitch_x` 0–1 soldan sağa, `pitch_y` 0–1 yukarıdan aşağıya (0 = rakip kale; forvet ≈0,10, stoper ≈0,74). Dokunuşlarda `y` küçük = sol (sol bek ort. y ≈ 12), bu yüzden `pitch_x < 1/3` = sol.

## Review Focus

1. **Lig değiştiren oyuncu (ENG2 → ENG1 gibi)** — dakikalar toplanır, ana lig en çok dakikalı lig, eşitlikte son maçın ligi; yüzdelik yalnız ana ligdeki akranlara göre. Test: Task 1 `test_lig_degistiren_oyuncu`, `test_esit_dakikada_son_macin_ligi`.
2. **Isı haritası olmayan lig + olan lig karışık oyuncu** — `heat_matches` yalnız dokunuşlu maçları sayar, `zones` o ızgaradan; dokunuşsuz oyuncuda `heat`/`zones` null. Test: Task 1 `test_isi_haritasi_kismi_ve_yok`.
3. **Karşılaştırmada oyunculardan birinin 12 ay satırı yok / istek hata verdi** — diğer sütunlar çizilir, o sütunda boş durum ya da hata. Test: Task 4 `satirlar` boş profili yok sayar; Task 5'te elle 4 durum kontrolü.
4. **450 dk altı oyuncu** — 90 dk değerleri görünür, çubuk yok, "450 dk" notu; benzerlik modelinde kapsam dışı. Test: Task 1 `test_esik_alti_satir_yazilir_yuzdelik_yok`, Task 6 `test_mac12_matrisi_kapsam`.
5. **Benzerlik eğitimi yarıda hata verirse** — `core.player_similar` eski haliyle kalır. Test: Task 7 `test_yaz_hata_verirse_tablo_degismez`.

---

### Task 1: `core.player_profile_12m` tablosu ve hesap modülü

**Files:**
- Create: `backend/migrations/022_player_profile_12m.sql`
- Create: `backend/features/profile_12m.py`
- Modify: `backend/features/match_profile.py` (yardımcıları dışa aç)
- Test: `backend/tests/test_profile_12m.py`

**Interfaces:**
- Produces (match_profile, alt çizgisiz yeni adlar; eski çağrılar güncellenir, davranış aynı):
  - `istatistik_toplamlari(stats: DataFrame, anahtar: list[str] = ["player_id", "season", "competition_ref"]) -> DataFrame` (eski `_istatistik_toplamlari`, gruplama anahtarı parametre)
  - `oyuncu_istatistikleri(toplam: Series | None) -> dict` (eski `_oyuncu_istatistikleri`)
  - `yuzdelikleri_ekle(profiller: list[dict], anahtar: Callable[[dict], tuple] | None = None) -> None` (eski `_yuzdelikleri_ekle`; `None` → `(season, competition_ref, position_group)`)
  - `tum_sutunlar() -> list[str]` (eski `_tum_sutunlar`)
- Produces (profile_12m):
  - `PENCERE_GUN = 365`
  - `pencere(cur, oyuncular: list[int] | None = None) -> tuple[date, date] | None` → `(window_start, window_end)`
  - `ana_lig(ligler: list[dict]) -> str` — her eleman `{competition_ref, minutes, matches, son_tarih}`; en çok dakika, eşitlikte en büyük `son_tarih`
  - `ozetle(cur, oyuncular: list[int] | None = None, bitis: date | None = None) -> int` — tabloyu (ya da yalnız verilen oyuncuların satırlarını) siler ve yazar; yazılan satır sayısı
  - `calistir() -> None` — `ingest_run("features", "profile_12m")`
- Tablo sütunları (Task 2, 3, 6 okur): `player_id, window_start, window_end, competition_ref, club_id, position_group, matches, minutes, leagues, stats, peer_count, heat, heat_matches, zones, updated_at`

- [ ] **Step 1: Migration'ı yaz**

`022_player_profile_12m.sql`: spec §2 tablosu (`player_id BIGINT PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE`, `window_start/window_end DATE NOT NULL`, `competition_ref TEXT`, `club_id BIGINT REFERENCES core.clubs(id) ON DELETE SET NULL`, `position_group TEXT`, `matches INTEGER NOT NULL DEFAULT 0`, `minutes REAL NOT NULL DEFAULT 0`, `leagues JSONB NOT NULL DEFAULT '[]'`, `stats JSONB NOT NULL DEFAULT '{}'`, `peer_count INTEGER`, `heat INTEGER[]`, `heat_matches INTEGER NOT NULL DEFAULT 0`, `zones JSONB`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`) + `CREATE INDEX ON core.player_profile_12m (competition_ref, position_group);` + `ALTER TABLE core.player_similar ADD COLUMN model TEXT NOT NULL DEFAULT 'sezon';` (Task 7 kullanır). Uygula: `cd backend && ../../.venv/Scripts/python.exe migrate.py`; `--durum` ile 022 uygulanmış görünür.

- [ ] **Step 2: Başarısız testleri yaz**

`test_match_profile.py`'deki `cur`, `_oyuncu`, `_stat`, `_nokta` yardımcılarıyla aynı kalıp (tek işlem, sonda rollback; `source='pytest'`; ligler `PYT1`, `PYT2`). Hepsi `ozetle(cur, oyuncular=[...], bitis=date(2026, 11, 1))` çağırır ve `core.player_profile_12m`'den okur. Bütün DB testleri `@pytest.mark.db`.

```python
def test_ana_lig_en_cok_dakika_esitlikte_son_mac():
    assert ana_lig([{"competition_ref": "A", "minutes": 900, "matches": 10, "son_tarih": date(2026, 1, 1)},
                    {"competition_ref": "B", "minutes": 400, "matches": 5, "son_tarih": date(2026, 10, 1)}]) == "A"
    assert ana_lig([{"competition_ref": "A", "minutes": 450, "matches": 5, "son_tarih": date(2026, 1, 1)},
                    {"competition_ref": "B", "minutes": 450, "matches": 5, "son_tarih": date(2026, 10, 1)}]) == "B"

def test_pencere_sinirlari(cur):
    # bitis 2026-11-01: 2025-11-01 (365. gün) içeride, 2025-10-31 (366.) dışarıda
    # tek oyuncu, iki maç: 2025-11-01 ve 2025-10-31, 90'ar dk
    # → matches == 1, minutes == 90, window_start == date(2025, 11, 1), window_end == date(2026, 11, 1)

def test_pencere_sonu_en_son_mac(cur):
    # bitis verilmezse: pencere(cur, oyuncular=[o]) == (son - 365 gün, son), son = oyuncunun son maç tarihi

def test_lig_degistiren_oyuncu(cur):
    # 5 PYT1 akranı (450 dk, tackles 1..5) + oyuncu X: PYT1'de 5×90 dk tackles=4, PYT2'de 2×90 dk tackles=0
    # → X: competition_ref == "PYT1", minutes == 630, matches == 7
    #   leagues == [{"competition_ref": "PYT1", "minutes": 450, "matches": 5}, {"competition_ref": "PYT2", "minutes": 180, "matches": 2}]
    #   stats["tackles"]["p90"] == round(20 / 630 * 90, 2)
    #   stats["tackles"]["percentile"] yalnız PYT1 akranlarına göre (6 kişilik grup), peer_count == 6
    #   club_id == PYT1'deki son maçın club_id'si

def test_esit_dakikada_son_macin_ligi(cur):
    # PYT1 2×90 (2026-03-01), PYT2 2×90 (2026-09-01) → competition_ref == "PYT2"

def test_esik_alti_satir_yazilir_yuzdelik_yok(cur):
    # 5 akran 450 dk + 300 dk oyuncu → satır var, p90 dolu, percentile None, peer_count == 5

def test_grupta_bes_kisiden_az(cur):
    # 4 akran ≥450 dk → percentile None hepsinde

def test_isi_haritasi_kismi_ve_yok(cur):
    # X: PYT1'de 2 maç dokunuşlu (sol şerit noktaları, y=5), PYT2'de 3 maç dokunuşsuz
    # → heat_matches == 2, sum(heat) == nokta sayısı, zones["lanes"]["left"] == 100
    # Y: hiç dokunuş yok → heat is None, zones is None, heat_matches == 0

def test_yeniden_calisinca_satirlar_tekrar_yazilir(cur):
    # ozetle iki kez → satır sayısı aynı (eski satırlar silinir)
```

- [ ] **Step 3: Testlerin başarısız olduğunu gör**

Run: `PYTHONIOENCODING=utf-8 PYTHONPATH=. ../../.venv/Scripts/python.exe -m pytest -q -p no:warnings tests/test_profile_12m.py`
Expected: FAIL (`ModuleNotFoundError: features.profile_12m`)

- [ ] **Step 4: match_profile yardımcılarını dışa aç**

Adları değiştir, `istatistik_toplamlari`'na `anahtar`, `yuzdelikleri_ekle`'ye `anahtar` parametresi ekle; `match_profile` içindeki çağrıları güncelle. `tests/test_match_profile.py` değişmeden geçmeli.

- [ ] **Step 5: `features/profile_12m.py`'yi yaz**

Bellek için lig lig çalışır (pencerede ~240 bin istatistik satırı, ~5,5 milyon dokunuş noktası):
1. `pencere` → yoksa 0 döner.
2. Pencerede istatistiği olan ligler; her lig için o ligin pencere satırlarını oku (`tum_sutunlar()` + `player_id, competition_ref, match_id, date, club_id, minutes`) → `istatistik_toplamlari(df, ["player_id", "competition_ref"])`; lig toplamları birleştirilir.
3. Oyuncu toplamı = lig toplamlarının `groupby("player_id").sum()` (bütün sütunlar toplam olduğu için toplanabilir) → `oyuncu_istatistikleri`.
4. `(player_id, competition_ref)` başına son maç tarihi ve kulüp: `DISTINCT ON (player_id, competition_ref) ... ORDER BY player_id, competition_ref, date DESC, match_id DESC`. `leagues` = lig toplamlarından `{competition_ref, minutes, matches}`, dakikaya göre azalan; `ana_lig` → `competition_ref`, `club_id` = o ligdeki son kulüp.
5. Dokunuşlar lig lig okunur; oyuncu başına `izgara(xs, ys)` sonuçları `np.add` ile biriktirilir, `len(xs) > 0` olan maçlar `heat_matches`'e sayılır. `zones = izgara_ozeti(heat)`.
6. `position_group = mevki_grubu(core.players.position)`; `yuzdelikleri_ekle(profiller, anahtar=lambda p: (p["competition_ref"], p["position_group"]))`.
7. Silme + `execute_values` ile yazma (JSONB'ler `Json`). `oyuncular` verilirse okuma ve silme o oyuncularla sınırlı.

- [ ] **Step 6: Testlerin geçtiğini gör**

Run: `... -m pytest -q -p no:warnings tests/test_profile_12m.py tests/test_match_profile.py tests/test_opponent_play.py`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/migrations/022_player_profile_12m.sql backend/features/profile_12m.py backend/features/match_profile.py backend/tests/test_profile_12m.py
git commit -m "STAGE8 - 8.7d: son 12 ay profil tablosu ve hesabı"
```

---

### Task 2: Haftalık zincir ve `dogrula`

**Files:**
- Modify: `backend/ingest/pipeline.py:123` (maç profilinden sonra)
- Modify: `backend/ingest/dogrula.py` (yeni bölüm 6)
- Modify: `backend/ingest/README.md` (çalışma sırası)
- Test: `backend/tests/test_dogrula.py`, `backend/tests/test_pipeline.py`

**Interfaces:**
- Consumes: `profile_12m.calistir`, tablo `core.player_profile_12m`
- Produces: `profil_12m_kapsami(cur) -> dict` → `{"satir": int, "window_end": date|None, "son_mac": date|None, "yuzdelik_disi": int, "lig_esik": {lig: int}}`; `profil_12m_degerlendir(k: dict) -> list[tuple[str, str]]`

- [ ] **Step 1: Başarısız testleri yaz**

```python
def test_profil_12m_bos_tablo_kaldi():
    assert profil_12m_degerlendir({"satir": 0, "window_end": None, "son_mac": date(2026, 11, 1),
                                   "yuzdelik_disi": 0, "lig_esik": {}})[0][0] == "fail"

def test_profil_12m_eski_pencere_kaldi():
    # window_end 2026-10-25, son_mac 2026-11-01 → ("fail", ...) mesajında iki tarih

def test_profil_12m_yuzdelik_disi_kaldi():
    # yuzdelik_disi 3 → ("fail", ...)

def test_profil_12m_saglam_bilgi_satirlari():
    # satir 9000, tarihler eşit, yuzdelik_disi 0, lig_esik {"ENG1": 310, "TUR2": 250}
    # → fail yok; her lig için ("info", "ENG1: 450+ dk oyuncu 310") biçiminde satır
```

`test_pipeline.py`'de mevcut sıra testi kalıbıyla: FotMob dalında `match_profile.calistir`'dan hemen sonra `profile_12m.calistir` çağrılır.

- [ ] **Step 2: Başarısız olduğunu gör**

Run: `... -m pytest -q -p no:warnings tests/test_dogrula.py tests/test_pipeline.py`
Expected: FAIL (`ImportError: profil_12m_degerlendir`)

- [ ] **Step 3: Uygula**

`profil_12m_kapsami`: `count(*)`, `max(window_end)`, en son maç tarihi (`minutes > 0`), `stats` içinde `percentile` 0–100 dışında olan değer sayısı (`jsonb_each`), ana lig başına `minutes >= 450` sayısı. `main()`'e "== 6. Son 12 ay profili ==" bölümü (lig tablosu + sonuçlar). Pipeline: `_guvenli("12 ay profili", profile_12m.calistir)`. README'de sıra: `features.match_profile → features.profile_12m → ml.similarity` (benzerlik eğitimi diğer ML modelleri gibi tarama sonrası adım olarak kalır; haftalık zincire eklenmez).

- [ ] **Step 4: Geçtiğini gör**

Run: `... -m pytest -q -p no:warnings tests/test_dogrula.py tests/test_pipeline.py`
Expected: PASS

- [ ] **Step 5: Commit** — `STAGE8 - 8.7d: 12 ay profili haftalık zincirde ve doğrulamada`

---

### Task 3: API ucu `GET /api/v2/players/{id}/profile-12m`

**Files:**
- Modify: `backend/players_v2_routes.py` (`get_player_match_profile`'ın altına)
- Test: `backend/tests/test_profile_12m_route.py`

**Interfaces:**
- Consumes: tablo (Task 1), `son_maclar(cur, player_id, n=5)`, `competition_name`, `ESIK_DAKIKA`, `SUTUN`, `SATIR`
- Produces (Task 4–5 okur):
```
{ok: true, player: {id, name},
 coverage: {stats: bool, heatmap: bool},
 window: {start: "YYYY-MM-DD", end} | null,
 competition, competition_name, club: {id, name} | null, position_group,
 matches, minutes, min_minutes: 450, peer_count,
 leagues: [{competition_ref, competition_name, minutes, matches}],
 stats: {anahtar: {p90, pct, percentile}}   // yalnız p90'ı dolu olanlar
 heat: {grid, cols: 21, rows: 14, matches} | null,
 zones: {lanes: {left, center, right}, thirds: {own, middle, final}} | null,
 recent: son_maclar çıktısı}
```
Satır yoksa aynı anahtarlar, `coverage` iki false, diğerleri null / boş liste, `min_minutes: 450`. Oyuncu yoksa 404 (`_oyuncu_var_mi`).

- [ ] **Step 1: Başarısız testleri yaz** (`test_match_profile_route.py`'deki `_gecici_oyuncu` kalıbı: commit + çıkışta silme)

```python
def test_dolu_profil_bicimi(client):
    # 2 ligli satır (PYT1 450 dk ana, PYT2 180 dk), heat dolu, 2 maç satırı
    # → coverage == {"stats": True, "heatmap": True}; leagues[0]["competition_ref"] == "PYT1"
    #   heat["cols"] == 21 and heat["rows"] == 14; zones["lanes"] toplam 100
    #   stats'ta p90'ı null olan anahtar yok; recent en yeni maç önce; min_minutes == 450

def test_isi_haritasi_yok(client):
    # heat null → coverage["heatmap"] is False, heat is None, zones is None

def test_satir_yoksa_bos_kapsam(client):
    # → status 200, ok True, coverage iki False, leagues == [], recent == []

def test_olmayan_oyuncu_404(client): ...
```

- [ ] **Step 2: Başarısız olduğunu gör** — Expected: 404 (uç yok)
- [ ] **Step 3: Ucu yaz** (`_sorgula` + `RealDictCursor`; kulüp adı `core.clubs` join; `recent` için ayrı bağlantıda `son_maclar`)
- [ ] **Step 4: Geçtiğini gör** — `... tests/test_profile_12m_route.py tests/test_match_profile_route.py` PASS
- [ ] **Step 5: Commit** — `STAGE8 - 8.7d: 12 ay profil ucu`

---

### Task 4: Frontend saf yardımcılar

**Files:**
- Create: `frontend/src/lib/macVerisi.js`
- Modify: `frontend/src/pages-v2/ComparePage.jsx` (yerel `TERS` ve `enIyiler` buradan import)
- Modify: `frontend/src/api/client.js` (`playerProfile12m: (id, opts) => apiGet(\`/api/v2/players/${id}/profile-12m\`, null, opts)`)
- Test: `frontend/tests/macVerisi.test.mjs`

**Interfaces:**
- Produces:
  - `TERS: Set<string>` = `dispossessed, dribbled_past, fouls, goals_conceded`
  - `MAC_GRUPLARI` = backend `GRUPLAR` ile aynı beş grup ve sıra (`passing, attack, defense, duels, goalkeeping`)
  - `enIyiler(degerler: (number|null)[], yuksekIyi = true): Set<number>` (ComparePage'deki fonksiyon taşınır, davranış aynı)
  - `macSatirlari(profiller: (object|null)[]): {grup: string, anahtarlar: string[]}[]` — `null` ya da kapsamı olmayan profil yok sayılır; kaleci grubu yalnız en az bir `position_group === "GK"` varsa; hepsi GK ise sıra `goalkeeping, passing`, değilse `passing, attack, defense, duels` (+ kaleci varsa sonda `goalkeeping`); hiçbir profilde `p90` olmayan anahtar ve boş kalan grup çıkar.
  - `bolgeMetni(zones, t): string|null` → `"Sol %28 · Orta %32 · Sağ %40"` (çeviri anahtarları `compare.match.lane.left|center|right`)

- [ ] **Step 1: Başarısız testi yaz**

```js
const p = (grup, anahtarlar) => ({ coverage: { stats: true }, position_group: grup,
  stats: Object.fromEntries(anahtarlar.map((k) => [k, { p90: 1, pct: null, percentile: 50 }])) });

assert.deepEqual(macSatirlari([p("ATT", ["xg", "tackles"]), p("MID", ["passes"])]).map((g) => g.grup),
                 ["passing", "attack", "defense"]);
assert.deepEqual(macSatirlari([p("ATT", ["xg"]), null]), [{ grup: "attack", anahtarlar: ["xg"] }]);
assert.deepEqual(macSatirlari([p("GK", ["saves", "passes"]), p("GK", ["saves"])]).map((g) => g.grup),
                 ["goalkeeping", "passing"]);
assert.deepEqual(macSatirlari([p("GK", ["saves"]), p("DEF", ["tackles"])]).map((g) => g.grup),
                 ["defense", "goalkeeping"]);
assert.deepEqual(macSatirlari([{ coverage: { stats: false } }]), []);
assert.deepEqual([...enIyiler([1, 3, null])], [1]);
assert.deepEqual([...enIyiler([2, 1], false)], [1]);
assert.deepEqual([...enIyiler([2, 2])], []);
// bolgeMetni: TR ve EN çevirisiyle; zones null → null
```

- [ ] **Step 2: Başarısız olduğunu gör** — `cd frontend && npm test` FAIL (modül yok)
- [ ] **Step 3: Uygula**
- [ ] **Step 4: Geçtiğini gör** — `npm test && npm run lint` PASS
- [ ] **Step 5: Commit** — `STAGE8 - 8.7d: maç verisi yardımcıları`

---

### Task 5: Karşılaştırma ekranı "Maç verisi — son 12 ay" bölümü

**Files:**
- Create: `frontend/src/components/dilim.jsx` (`DilimCubugu` ComparePage'den taşınır)
- Create: `frontend/src/pages-v2/KarsilastirMacVerisi.jsx`
- Modify: `frontend/src/pages-v2/ComparePage.jsx`
- Modify: `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: `api.playerProfile12m`, `macSatirlari`, `enIyiler`, `TERS`, `bolgeMetni`, `HeatMap` (`components/pitch.jsx`), `useDomain().statName` yerine `t("player.matchProfile.stat.<anahtar>")` (maç verisi anahtarları)
- Produces: `export default function MacVerisiBolumu({ oyuncular }: { oyuncular: {id}[] })` — `<tbody>` içine konan satırlar (fragment) döner; ComparePage `Tablo`'da sezon bölümünden önce çağırır.
- `DilimCubugu({ pct, per90, value, birim, enIyi })`: `pct == null` ve değer de yoksa "—"; `pct == null` ama değer varsa yalnız değer (çubuk yok); diğer durumlar bugünkü gibi.

- [ ] **Step 1: i18n anahtarları** (TR / EN aynı küme):
  - `compare.match.title`: "Maç verisi — son 12 ay" / "Match data — last 12 months"
  - `compare.match.period`, `periodValue`: "{{matches}} maç · {{minutes}} dk · {{league}}"; `leagueSplit`: "{{league}} {{minutes}} dk"
  - `compare.match.form`, `formTitle` (title: "{{date}} · {{league}}")
  - `compare.match.heat`, `noHeatmap`: "Bu ligde ısı haritası yok" / "No heat map for this league"
  - `compare.match.lane.left|center|right`: "Sol/Orta/Sağ" · "Left/Centre/Right"
  - `compare.match.empty`: "Son 12 ayda maç verisi yok"
  - `compare.match.minMinutes`: "Yüzdelik için en az {{min}} dk gerekiyor (şu an {{minutes}} dk)"
  - `compare.match.group.passing|attack|defense|duels|goalkeeping`: "Pas / Hücum / Savunma / İkili mücadele / Kaleci"
  - `compare.match.leagueNote`: "Yüzdelikler oyuncunun kendi liginde aynı mevkiye göre; ham değerleri lig gücüyle birlikte okuyun." (EN karşılığı)
  - `compare.percentiles` değeri: "Sezon istatistikleri (FotMob, bu sezon)" / "Season stats (FotMob, this season)"

- [ ] **Step 2: Bileşeni yaz** — `useQueries` (`queryKey: ["profile-12m", String(id)]`); satırlar: başlık (`Bolum` kalıbı), Dönem, Form (son 5 reyting, yeni → eski, `f.ondalik(r, 1)`), her grup için alt başlık + istatistik satırları (`DilimCubugu`, `pct` = `percentile`, kesirlilerde isabet `pct` küçük metin; en iyi `enIyiler(p90'lar, !TERS.has(k))`), Isı haritası satırı (`HeatMap grid cols rows count`, `className="mx-auto w-full max-w-[9rem]"`, altında `bolgeMetni`). Hücre durumları: yükleniyor → küçük `animate-pulse` blok, hata → kısa hata metni + yeniden dene, `coverage.stats` false → Dönem hücresinde `compare.match.empty`, diğer hücreler "—". 450 dk altı → stat hücresinin altında `minMinutes` notu (yalnız ilk stat satırında değil, Dönem hücresinde bir kez). Not satırı: farklı ana lig varsa `compare.match.leagueNote`.
- [ ] **Step 3: ComparePage'e bağla** — `DilimCubugu` import, `<MacVerisiBolumu oyuncular={oyuncular} />` sezon bölümünden önce; `compare.leagueWarning` sonuna `leagueNote` eklenmez (bölümün kendi notu var).
- [ ] **Step 4: Doğrula** — `npm test && npm run lint && npm run build` PASS. API açıksa (kullanıcıya sorarak) /karsilastir'da Saka + Mbappé ile 1280 px ve 390 px'te yükleniyor/dolu/boş/hata durumlarına bak.
- [ ] **Step 5: Commit** — `STAGE8 - 8.7d: karşılaştırma ekranında son 12 ay maç verisi`

---

### Task 6: `mac12` benzerlik özellikleri

**Files:**
- Create: `backend/ml/similarity_mac12.py`
- Modify: `backend/ml/similarity.py` (`gomme`'ye ağırlık parametresi)
- Test: `backend/tests/test_similarity_mac12.py`

**Interfaces:**
- Produces:
  - `MAC12_PROFIL: dict[str, list[str]]` — anahtarlar `ATT, MID, DEF, GK`, listeler spec §4.1 tablosu
  - `BOLGE_SUTUNLARI = ["bolge_left", "bolge_center", "bolge_right", "bolge_own", "bolge_middle", "bolge_final"]`
  - `BOLGE_AGIRLIGI = KONUM_AGIRLIGI * sqrt(2 / 6)` (6 sütunun toplam ağırlığı eski 2 konum sütununa eşit)
  - `tm_bolgeleri(pitch_x: float|None, pitch_y: float|None) -> list[float]` — 6 sayı; eksik koordinat 0,5
  - `mac12_veri(conn) -> DataFrame` — `player_id, position_group, sub_position, minutes, stats, zones, pitch_x, pitch_y, competition_ref` (aktif oyuncular, `core.player_profile_12m` + ana `player_positions`)
  - `mac12_matrisi(df: DataFrame, istatistikler: list[str]) -> DataFrame` — index `player_id`; sütunlar istatistik yüzdelikleri + `BOLGE_SUTUNLARI`; kapsam `minutes >= 450` ve en az `MIN_ISTATISTIK` (8) yüzdelik dolu; eksik → 50; bölge `zones`'tan, yoksa `tm_bolgeleri`
  - `similarity.gomme(M, agirliklar: dict[str, float] | None = None)` — `None` → `{"konum_x": KONUM_AGIRLIGI, "konum_y": KONUM_AGIRLIGI}` (bugünkü davranış)

`tm_bolgeleri` kuralı: şerit `pitch_x < 1/3` sol, `> 2/3` sağ, diğer orta; üçte bir için `d = 1 - pitch_y`, `d < 1/3` kendi, `> 2/3` hücum, diğer orta. Düşen dilim 100, komşu dilim(ler) 25, diğer 0; her üçlü toplamı 100 olacak şekilde normalize.

- [ ] **Step 1: Başarısız testleri yaz**

```python
def test_tm_bolgeleri_ornekler():
    assert tm_bolgeleri(0.17, 0.74) == pytest.approx([80, 20, 0, 80, 20, 0])           # sol bek
    assert tm_bolgeleri(0.50, 0.10) == pytest.approx([100/6, 400/6, 100/6, 0, 20, 80])  # santrafor
    assert tm_bolgeleri(0.83, 0.26) == pytest.approx([0, 20, 80, 0, 20, 80])           # sağ kanat
    assert tm_bolgeleri(None, None) == tm_bolgeleri(0.5, 0.5)

def test_mac12_matrisi_kapsam():
    # 3 oyuncu: tam (900 dk, 8 yüzdelik), 7 yüzdelikli, 300 dk → yalnız 1. kalır; eksik istatistik 50

def test_mac12_matrisi_bolge_kaynagi():
    # zones dolu → bolge_left == zones["lanes"]["left"]; zones None → tm_bolgeleri(pitch_x, pitch_y)

def test_gomme_varsayilan_agirlik_degismedi():
    # eski konum sütunlu M ile gomme(M) == gomme(M, {"konum_x": 2.0, "konum_y": 2.0})
```
`tests/test_similarity.py` ve `tests/test_roles.py` değişmeden geçmeli.

- [ ] **Step 2: Başarısız olduğunu gör** — `... tests/test_similarity_mac12.py` FAIL (modül yok)
- [ ] **Step 3: Uygula**
- [ ] **Step 4: Geçtiğini gör** — `... tests/test_similarity_mac12.py tests/test_similarity.py tests/test_roles.py` PASS
- [ ] **Step 5: Commit** — `STAGE8 - 8.7d: maç verili benzerlik özellikleri`

---

### Task 7: İki model, karşılaştırma raporu, kazanan ve `player_similar` yazımı

**Files:**
- Modify: `backend/ml/similarity.py` (`main` yeniden düzenlenir)
- Modify: `backend/players_v2_routes.py` (`get_similar_players` cevabına `model`)
- Modify: `frontend/src/pages-v2/PlayerPage.jsx` (`Benzerler` altına not), `frontend/src/i18n/{tr,en}.js`
- Test: `backend/tests/test_similarity.py`, `backend/tests/test_similar_level.py` (ya da uç testinin olduğu dosya)

**Interfaces:**
- Consumes: Task 6 (`MAC12_PROFIL`, `mac12_veri`, `mac12_matrisi`, `BOLGE_SUTUNLARI`, `BOLGE_AGIRLIGI`), mevcut `PROFIL`, `veri`, `profil_matrisi`, `komsular`
- Produces:
  - `kur(M: DataFrame, agirliklar: dict) -> dict` → `{"ids": ndarray, "sira": ndarray, "skor": ndarray, "bilesen": int}`
  - `uyum_kumede(ids, sira, alt_poz: dict[int, str], secili: set[int], n=5) -> float|None` — yalnız `secili` oyuncuların satırları; boş küme → None
  - `satirlar(sonuc: dict, model: str) -> list[tuple]` → `(player_id, similar_id, score, rank, model)`
  - `birlestir(kazanan: list[tuple], diger: list[tuple]) -> list[tuple]` — kazananın kapsadığı oyuncular için kazananın satırları + yalnız diğerinin kapsadıkları için diğerinin satırları
  - `yaz(conn, satirlar: list[tuple]) -> None` — DELETE + INSERT tek işlemde; hata → rollback, hata günlüğe, yeniden fırlatılır
  - CLI: `python -m ml.similarity [--kazanan sezon|mac12]`; argüman yoksa `models/similarity.json`'daki `winner`, o da yoksa `sezon` (ve rapor "kazanan seçilmedi" der)
  - `/similar` cevabı: `{ok, level, candidates, players, model: "sezon"|"mac12"|null}`

- [ ] **Step 1: Başarısız testleri yaz**

```python
def test_birlestir_kazanan_onceligi():
    k = [(1, 2, 0.9, 1, "mac12"), (3, 4, 0.8, 1, "mac12")]
    d = [(1, 5, 0.7, 1, "sezon"), (6, 7, 0.6, 1, "sezon")]
    assert sorted(birlestir(k, d)) == sorted(k + [(6, 7, 0.6, 1, "sezon")])

def test_uyum_kumede_yalniz_ortak_oyuncular():
    # ids [10, 11, 12, 13], alt poz RW RW LW LW, sira n=1 komşuları; secili {10, 11} → 1.0; secili {} → None

@pytest.mark.db
def test_yaz_hata_verirse_tablo_degismez():
    # geçici bağlantıda: önce yaz(conn, geçerli 1 satır) sonra yaz(conn, [var olmayan player_id ile satır]) → hata
    # tablodaki satırlar ilk yazımla aynı; test sonunda temizlik (geçici oyuncular silinir)
```
Uç testi: `player_similar`'a `model='mac12'` satırı olan geçici oyuncu → `/similar` cevabında `model == "mac12"`; satırı olmayan → `model is None`.

- [ ] **Step 2: Başarısız olduğunu gör** — Expected: ImportError / `model` anahtarı yok
- [ ] **Step 3: `ml/similarity.py`'yi düzenle**

`main(argv=None)`: `rng = np.random.default_rng(0)`; her grup için `sezon` (`PROFIL`, `profil_matrisi`, konum ağırlığı) ve `mac12` (`MAC12_PROFIL`, `mac12_matrisi`, `{c: BOLGE_AGIRLIGI for c in BOLGE_SUTUNLARI}`) modelini `kur`; grup eşleşmesi `Attack↔ATT, Midfield↔MID, Defender↔DEF, Goalkeeper↔GK`; grupta `KOMSU + 5`'ten az oyuncu → o model o grupta yok. Alt mevki `core.players.sub_position` (eksik "?"). Rapor her model + grup için `oyuncu, pca_bilesen, alt_pozisyon_uyumu_top5, rastgele`; ortak kümede iki modelin uyumu; lig başına kapsam (oyuncunun kulübünün `competition_key`'i); örnekler Haaland, Saka (ad `ILIKE`), TUR2 ve SRB1'de `mac12` kapsamındaki en çok dakikalı oyuncu, iki modelin ilk 5 adı. `models/similarity.json` (`meta_yaz`): `metrics: {sezon: {...}, mac12: {...}}`, `common`, `coverage`, `examples`, `winner`, `min_minutes`, `neighbors`. Model kartı `docs/models/similarity.md` iki modeli ve kararı anlatır (mevcut kartın "Sınırlar" bölümü güncellenir: TUR2 gibi ligler artık `mac12` ile kapsanıyor). Sonra `yaz(conn, birlestir(...))`.

- [ ] **Step 4: Uç ve profil notu** — `get_similar_players`: `SELECT model FROM core.player_similar WHERE player_id = %s LIMIT 1`. `Benzerler` listesinin altına `t(\`player.similarModel.${model}\`)` (model null ise yok): `sezon` "Sezon istatistiklerine göre" / "Based on season stats", `mac12` "Son 12 ayın maç verisine göre" / "Based on the last 12 months of match data".
- [ ] **Step 5: Geçtiğini gör** — backend tam test takımı (`... -m pytest -q -p no:warnings`) ve `cd frontend && npm test && npm run lint && npm run build` PASS
- [ ] **Step 6: Commit** — `STAGE8 - 8.7d: iki benzerlik modeli, rapor ve kazanan seçimi`

---

### Task 8: Gerçek veri ve kullanıcıyla kabul

**Files:** `models/similarity.json`, `docs/models/similarity.md` (üretilen), ledger / plan notları

- [ ] **Step 1:** Boş RAM'e bak; `python -m features.profile_12m` → satır sayısı; `python -m ingest.dogrula` → bölüm 6'da 0 KALDI (tüm rapor için mevcut BİLGİ'ler beklenir).
- [ ] **Step 2:** Boş RAM'e bak; `python -m ml.similarity` (kazanan argümansız → `sezon` yazılır). Raporu kullanıcıya Türkçe özetle: grup bazında iki modelin ortak kümedeki uyumu, kapsam farkı (TUR2/SRB1/ROU1/CRO1), örnek ilk 5'ler. Öneri: `mac12` ortak kümede uyumda kötü değilse `mac12`. **Kullanıcı seçer**; `python -m ml.similarity --kazanan <seçim>`.
- [ ] **Step 3:** Kullanıcı onayıyla API ve Vite'ı başlat (`uvicorn api:app --port 8000`, reload yok). /karsilastir: Saka – Mbappé, Osimhen – bir TUR2 forveti, iki kaleci; TR ve EN; 1280 px ekran görüntüsü; telefon görünümünü kullanıcı kontrol eder. Profil sayfasında benzer listesi ve model notu.
- [ ] **Step 4:** Bulunan sorunlar düzeltilir (her düzeltme testli). Üretilen model dosyaları commit: `STAGE8 - 8.7d: benzerlik modeli kararı ve raporu`. Final inceleme (tüm dal), sonra kullanıcıya özet; push yalnız "github'a gönder" ile.
