# Rakip oyun yapısı (8.7b) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rakip sayfasına dört bölüm eklemek: gerçek ortalama diziliş, oynadıkları bölgeler, kilit pasörler, zayıf halkalar.

**Architecture:** Saf hesap fonksiyonları yeni `backend/opponent_play.py`'de (DataFrame/sözlük girer, sözlük çıkar). `opponent_routes.py`'ye yeni uç `GET /api/v2/opponent/{club_id}/play`: mevcut `takim_analizi` ile maçları ve muhtemel 11'i alır, `core.match_player_stats`, `core.match_player_touches`, `core.player_match_profile`'dan bu takımın satırlarını okur, `opponent_play.oyun_yapisi` ile cevabı kurar. Arayüzde yeni `RakipOyunBolumu.jsx` kendi sorgusuyla dört panel çizer. Yeni tablo/migration yok.

**Tech Stack:** Python 3.12, pandas, psycopg2, FastAPI, PostgreSQL (port 5434), React + react-query + i18next, SVG.

**Spec:** `docs/superpowers/specs/2026-10-31-rakip-oyun-yapisi-design.md`

## Global Constraints

- Dal: `mac-istatistik-8-7a` üstünde yeni dal `rakip-oyun-8-7b`; main'e alma 8.7a kapanmadan yok; push yalnız kullanıcı "github'a gönder" deyince.
- Backend testleri: `bash -c 'cd backend && PYTHONIOENCODING=utf-8 ../../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider'` (her task sonunda tam paket yeşil).
- Frontend: `bash -c 'cd frontend && npm test && npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/assistant src/router.jsx src/lazyPages.jsx src/main.jsx && npm run build'`.
- Her arayüz metni iki dilli (`frontend/src/i18n/tr.js`, `en.js`); bileşende sabit Türkçe metin yok.
- Dosyalar CRLF satır sonlu; düzenlemede satır sonu korunur.
- Eşikler (kullanıcı onaylı): sapma notu **>10 m**, en büyük **3** not; ortalama için **≥30 dokunuş**; kilit pasör ve zayıf halka adayı son N maçta **≥180 dk**; zayıf halka sinyali **≤25**; sezon kıyası **≥450 dk**, akran grubu **≥5**; listeler en çok **5**.
- Koordinatlar: dokunuş 0–105 × 0–68 (soldan sağa hücum, y=0 sol kenar); muhtemel 11 `x, y` 0–1 → metre `x × 105`, `y × 68`. Saha çizimi dikey, hücum yukarı: mevcut `nokta({x, y})` (`lib/oyunStili.js`).
- Izgara 21 × 14, 8.7a'nın `features.match_profile.izgara` fonksiyonuyla aynı (yeniden yazılmaz, çağrılır).
- Yüzdelik: 8.7a'nın `features.match_profile.yuzdelik(deger, grup, ters)` fonksiyonu çağrılır.
- Yalnız `source = 'fotmob'` maçlar; oyuncu satırları `team_ref` ile analiz edilen takımınkiler.
- Gerçek veriyle denemeler (Task 5) tarama + `match_loader` + `features.match_profile` bittikten sonra.

## Review Focus

- Son N maçın bir kısmı Kaggle/Transfermarkt kaynaklı (`tm:` team_ref) ya da FotMob'da istatistiksiz: `based_on` gerçek sayıyı vermeli, hata olmamalı → Task 3 `test_based_on_karisik_kaynak`.
- Muhtemel 11'deki oyuncunun son N maçta hiç dokunuşu yok (yeni transfer, ilk maçı): `real` null, not üretilmemeli, bölge hesabı bozulmamalı → Task 1 `test_dokunussuz_oyuncu`.
- Takımın kalecisi `is_goalkeeper` bilgisi olmadan gelir (null): kanat/üçte bir yüzdesinden düşmeli, ama bölge ızgarasında kalmalı → Task 1 `test_kaleci_bilgisi_yok_ama_xi_kaleci`.
- `pass_share` için takımın `passes_total` toplamı 0 ya da null (pas istatistiği vermeyen lig): bölme hatası yok, null → Task 2 `test_pas_toplami_sifir`.
- Zayıf halka adayının `player_match_profile` satırı başka ligde (sezon içinde transfer): yalnız şu anki kulübün ligindeki satır kullanılmalı, yoksa kıyas dışı → Task 3 `test_zayif_halka_baska_lig_satiri`.

---

### Task 1: Dokunuş tabanlı hesaplar — ortalama diziliş ve bölgeler

**Files:**
- Create: `backend/opponent_play.py`
- Test: `backend/tests/test_opponent_play.py`

**Interfaces:**
- Consumes: `features.match_profile.izgara(xs, ys) -> list[int]` (21×14, satır satır), `opponent.muhtemel_11(...)` çıktısı:
  `{"formation": str, "based_on_matches": int, "players": [{"player_ref", "player_id", "name", "position", "x", "y", "confidence", ...}]}` ya da None.
- Produces (`opponent_play.py`):
  - Sabitler: `SAPMA_M = 10`, `NOT_SAYISI = 3`, `EN_AZ_DOKUNUS = 30`, `EN_AZ_DAKIKA = 180`, `ZAYIF_ESIK = 25`, `LISTE = 5`, `SAHA_X = 105`, `SAHA_Y = 68`.
  - `ortalama_dizilis(xi: dict | None, dokunuslar: pd.DataFrame, takim_ref: str) -> dict | None` —
    `dokunuslar` sütunları `match_id, team_ref, player_ref, xs, ys` (liste). Dönen:
    `{"formation", "players": [{"player_id", "name", "position", "paper": {"x","y"}, "real": {"x","y"} | None, "touches": int}], "notes": [{"player_id", "name", "kind", "meters"}]}`.
    `xi` None ya da takımın dokunuşu yoksa None. Değerler 1 ondalık.
  - `bolgeler(dokunuslar: pd.DataFrame, takim_ref: str, kaleci_refler: frozenset[str]) -> dict | None` —
    `{"grid": list[float], "cols": 21, "rows": 14, "lanes": {"left","center","right"}, "thirds": {"own","middle","final"}}`; takımın dokunuşu yoksa None.

- [x] **Step 1: Yön ön koşulu (gerçek veri, kod değil).** TUR1 parquet'lerinden (`data_lake/parquet/fotmob/match_lineups`, `match_touches`, en yeni anlık görüntü) bir maç seç; ilk 11'de `y` (0–1) en küçük olan saha oyuncusunun (sol taraf) dokunuş ortalamasının y'si < 34 olmalı, en büyük olanınki > 34. Sonucu commit mesajına yaz. Ters çıkarsa dönüşümü `y_m = (1 - y) × 68` yap ve aşağıdaki testteki beklenen değeri buna göre değiştir.
- [x] **Step 2: Failing tests**

```python
def test_kagit_metreye_cevrilir():          # xi oyuncusu x=0.3, y=0.85 → paper {"x": 31.5, "y": 57.8}
def test_gercek_yer_dokunus_ortalamasi():   # iki maçta xs=[40,50], ys=[60,62] + [44], [58] → real {"x": 44.7, "y": 60.0}, touches 3
def test_az_dokunus_real_null():            # 29 nokta → real None, touches 29; 30 nokta → real dolu
def test_dokunussuz_oyuncu():               # xi'de var, dokunuşu yok → real None, touches 0, notes'ta yok
def test_sapma_notlari():                   # sapmalar 9.9, 10.5, 12, 20, 15 m → 3 not, sırası 20, 15, 12; 9.9 not değil
def test_sapma_yonu():                      # dx=+14,dy=+3 → ("forward", 14); dx=-2,dy=-11 → ("left", 11); dx=-12 → "back"; dy=+11 → "right"
def test_karsi_takim_haric():               # aynı match_id'de team_ref "fm:2" satırları ortalamaya ve bölgeye girmez
def test_bolge_yuzdeleri():                 # y=10 (sol), 30 (orta), 50 (sağ) noktaları 2/1/1 → lanes {left: 50, center: 25, right: 25}
def test_bolge_ucte_bir_sinirlari():        # x=34.9 own, 35 middle, 70 final, 105 final
def test_bolge_toplam_100():                # 1/1/1 dağılım → 33/33/34 ya da benzeri, toplam tam 100, fark en büyük dilimde
def test_kaleci_bilgisi_yok_ama_xi_kaleci(): # kaleci_refler boş ama xi'de x=0.05 olan ref → yüzdelere girmez; grid'de var
def test_izgara_mac_sayisina_bolunur():     # 2 maç, aynı hücrede 4 nokta → o hücre 2.0
def test_dokunus_yoksa_none():              # boş DataFrame → ortalama_dizilis None, bolgeler None
```

- [x] **Step 3: Run** `... -m pytest tests/test_opponent_play.py -q` → FAIL (modül yok).
- [x] **Step 4: Implement** `ortalama_dizilis`, `bolgeler`. Kaleci kümesi = `kaleci_refler` ∪ xi'de kâğıt `x < 0.1` olan ref (xi `position` FotMob `positionId` metnidir, "GK" değil; kâğıtta kale önündeki oyuncu kalecidir). Yüzde yuvarlaması: tam sayıya yuvarla, `100 - toplam` farkını en büyük dilime ekle. Not uzaklığı Öklid; `kind` baskın eksen (|dx| ≥ |dy| → `forward` dx>0 / `back`; değilse `right` dy>0 / `left`), `meters` = o eksendeki |fark| yuvarlanmış.
- [x] **Step 5: Run** aynı komut → PASS; tam backend paketi yeşil.
- [x] **Step 6: Commit** `STAGE8 - 8.7b: average shape and zones` (+ Step 1 sonucu).

### Task 2: İstatistik tabanlı hesaplar — kilit pasörler, zayıf halkalar, cevap

**Files:**
- Modify: `backend/opponent_play.py`
- Test: `backend/tests/test_opponent_play.py`

**Interfaces:**
- Consumes: Task 1 fonksiyonları; `features.match_profile.yuzdelik`, `ESIK_DAKIKA` (450), `EN_AZ_GRUP` (5).
- Produces:
  - `kilit_pasorler(istatistik: pd.DataFrame, takim_ref: str) -> list[dict]` — `istatistik` = `core.match_player_stats` satırları (sütun adları tablodakiyle aynı). Satır: `{"player_id", "name", "minutes", "chances_created", "passes_final_third", "xa", "pass_pct", "pass_share"}` (p90'lar 2 ondalık; `pass_pct`, `pass_share` tam sayı ya da None).
  - `aday_oyuncular(xi: dict | None, istatistik: pd.DataFrame, takim_ref: str) -> list[dict]` — `{"player_id", "name"}`; xi ∪ ≥180 dk; kaleci (`is_goalkeeper` true ya da xi'de kâğıt `x < 0.1`) ve `player_id` null olanlar hariç; tekrarsız.
  - `zayif_halkalar(adaylar: list[dict], profiller: dict[int, dict], akran_pct: dict[tuple, dict[str, list[int]]]) -> list[dict]` —
    `profiller[player_id]` = o oyuncunun **şu anki kulübünün ligindeki bu sezon** profil satırı `{"season", "competition_ref", "position_group", "minutes", "stats"}`;
    `akran_pct[(season, competition_ref, position_group)]` = `{"aerial_duels": [pct, …], "ground_duels": [pct, …]}` (≥450 dk akranlar).
    Satır: `{"player_id", "name", "position_group", "signal", "percentile", "season_minutes"}`; `signal` ∈ `dribbled_past`, `dispossessed`, `aerial_lost`, `ground_lost`.
  - `oyun_yapisi(xi, istatistik, dokunuslar, profiller, akran_pct, takim_ref: str, istenen: int) -> dict` — spec §5 gövdesi (`ok` hariç): `coverage`, `based_on`, `average_shape`, `zones`, `playmakers`, `weak_links`.

- [x] **Step 1: Failing tests**

```python
def test_kilit_pasor_180_dk_esigi():        # 179 dk dışarıda, 180 dk içeride
def test_kilit_pasor_p90_ve_pay():          # 2 maç 90+90 dk, chances 3+1 → 2.0; passes_total 40+60 / takım 500 → pass_share 20; ok 80/100 → pass_pct 80
def test_kilit_pasor_siralama():            # chances eşit → pass_share büyük önce; ikisi de eşit → dakika büyük önce; en çok 5
def test_kilit_pasor_kaleci_haric():
def test_xa_yoksa_null():                   # xa sütunu tümüyle null → "xa": None
def test_pas_toplami_sifir():               # takım passes_total toplamı 0/None → pass_share None, pass_pct None
def test_aday_oyuncular_birlesim():         # xi'deki 11 + xi dışı 200 dk oynayan 1 → 12; kaleci ve player_id null yok
def test_zayif_halka_esik():                # dribbled_past percentile 25 → girer, 26 → girmez
def test_zayif_halka_en_kotu_sinyal():      # dispossessed 20, aerial 10 → signal "aerial_lost", percentile 10
def test_zayif_halka_isabet_yuzdeligi():    # aerial pct 40, akranlar [50,60,70,45,55] → yuzdelik(40, …) = 10 → aerial_lost 10
def test_zayif_halka_kucuk_grup():          # akran listesi 4 elemanlı → aerial/ground sinyali yok
def test_zayif_halka_450_alti():            # profil minutes 449 → listede yok
def test_zayif_halka_siralama_ve_sinir():   # 7 aday ≤25 → 5 satır, yüzdelik artan, eşitlikte season_minutes azalan
def test_oyun_yapisi_kapsam():              # istatistik boş → coverage {"stats": False, "touches": False}, listeler [], bölümler None
def test_oyun_yapisi_dokunussuz_lig():      # istatistik var, dokunuş yok → touches False, average_shape None, zones None, playmakers dolu
def test_oyun_yapisi_based_on():            # istenen 10, istatistikli 9 maç, dokunuşlu 7 → {"stats": 9, "touches": 7, "requested": 10}
```

- [x] **Step 2: Run** → FAIL.
- [x] **Step 3: Implement.** `dribbled_past` ve `dispossessed` sinyali profildeki `stats[ad]["percentile"]` (zaten ters); `aerial_lost`/`ground_lost` = `yuzdelik(stats[ad]["pct"], akran_pct[...][ad])` (pct null ya da grup < `EN_AZ_GRUP` → sinyal yok). Profilde `minutes < ESIK_DAKIKA` → kıyas dışı.
- [x] **Step 4: Run** → PASS; tam paket yeşil.
- [x] **Step 5: Commit** `STAGE8 - 8.7b: playmakers, weak links, response`.

### Task 3: API ucu

**Files:**
- Modify: `backend/opponent_routes.py` (yeni `oyun_verisi`, `get_opponent_play`)
- Test: `backend/tests/test_opponent_play_route.py` (`test_match_profile_route.py`'deki geçici kayıt düzeniyle; kulüp, maçlar, istatistik, dokunuş, profil satırları ekle → çıkışta sil)

**Interfaces:**
- Consumes: `takim_analizi(conn, club_id, last)` (mevcut; `analysis.probable_xi` ve `frames[0]` maçlar), Task 2 `oyun_yapisi`, `aday_oyuncular`.
- Produces:
  - `oyun_verisi(conn, club_id: int, last: int) -> dict` — sorgular:
    istatistik/dokunuş: `JOIN unnest(match_id[]) … WHERE source='fotmob' AND team_ref = %s` (takım ref'i maçların `fotmob` satırlarındaki `team_ref`; yoksa istatistik boş);
    profiller: adayların `player_match_profile` satırlarından `competition_ref = kulübün competition_key` olan en yeni sezon;
    akranlar: aynı `(season, competition_ref, position_group)` için `minutes >= 450` satırların `stats->'aerial_duels'->>'pct'`, `stats->'ground_duels'->>'pct'`.
  - `GET /api/v2/opponent/{club_id}/play?last=` (`Query(default=10, ge=3, le=60)`) → `_temiz({"ok": True, **oyun_verisi(...)})`.

- [x] **Step 1: Failing tests**

```python
def test_bicim():                           # 200; anahtarlar ok, coverage, based_on, average_shape, zones, playmakers, weak_links
def test_404():                             # olmayan kulüp → 404
def test_istatistiksiz_lig():               # maç var, istatistik yok → coverage.stats False, playmakers []
def test_dokunussuz_lig():                  # istatistik var, dokunuş yok → coverage.touches False, zones None
def test_based_on_karisik_kaynak():         # son 4 maçın 1'i 'tm:' kaynaklı → based_on {"stats": 3, …, "requested": 4}
def test_zayif_halka_baska_lig_satiri():    # adayın profili yalnız başka ligde → weak_links'te yok
def test_last_sinirlari():                  # last=2 → 422, last=61 → 422
```

- [x] **Step 2: Run** `... -m pytest tests/test_opponent_play_route.py -q` → FAIL.
- [x] **Step 3: Implement** `oyun_verisi` + uç. `takim_analizi` iki uçta da çalışır (sayfa iki istek atar); kabul edilen maliyet, değiştirme.
- [x] **Step 4: Run** → PASS; tam paket yeşil.
- [x] **Step 5: Commit** `STAGE8 - 8.7b: opponent play endpoint`.

### Task 4: Arayüz — dört panel

**Files:**
- Create: `frontend/src/pages-v2/RakipOyunBolumu.jsx`, `frontend/src/lib/rakipOyun.js`, `frontend/tests/rakipOyun.test.mjs`
- Modify: `frontend/src/api/client.js` (`opponentPlay`), `frontend/src/components/pitch.jsx` (`AverageShapePitch`, `HeatMap`), `frontend/src/pages-v2/OpponentPage.jsx`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`

**Interfaces:**
- Consumes: Task 3 cevabı; `nokta`, `hucre` (`lib/oyunStili.js`); `Panel`, `Empty`, `Loading`, `ErrorBox` (`components/ui`).
- Produces:
  - `api.opponentPlay(id, last, opts)` → `apiGet(`/api/v2/opponent/${id}/play`, { last }, opts)`.
  - `lib/rakipOyun.js`: `NOT_YONLERI = ["forward", "back", "left", "right"]`, `SINYALLER = ["dribbled_past", "dispossessed", "aerial_lost", "ground_lost"]`, `PANEL_ANAHTARLARI` (aşağıdaki metin anahtarları).
  - `AverageShapePitch({ players, className })` — boş daire `paper`, dolu daire `real` (null ise yok), ince çizgi; ad dolu (yoksa boş) dairenin altında; `aria-label` iki dilli.
  - `HeatMap` yeni isteğe bağlı prop `ariaLabel` (verilmezse eski etiket); filtre kimliği `useId()` ile.
  - `RakipOyunBolumu` dışa aktarımları: `OrtalamaDizilis`, `Bolgeler`, `KilitPasorler`, `ZayifHalkalar`, hepsi `{ q }` (aynı react-query sonucu) alır.
- Metin anahtarları `opponent.play.*`: `shapeTitle, zonesTitle, playmakersTitle, weakLinksTitle, basedOn_one/_other ("{{count}} maçtan {{done}}'ine göre" biçimi), touchNote, noStats, noTouches, noXi, noPlaymakers, noWeakLinks, lanes.left/center/right, thirds.own/middle/final, lanesLabel, thirdsLabel, colPlayer, colMinutes, colChances, colFinalThird, colXa, colPassPct, colPassShare, weakNote, seasonMinutes, shapeAria, zonesAria, note.forward/back/left/right ("{{name}} kâğıttakinden {{meters}} m önde/geride/solda/sağda"), signal.dribbled_past/dispossessed/aerial_lost/ground_lost ("… ligdeki aynı mevkideki oyuncuların %{{pct}}'inden iyi")`.

- [x] **Step 1: Failing test** `tests/rakipOyun.test.mjs`: `NOT_YONLERI`, `SINYALLER`, `PANEL_ANAHTARLARI` her biri `opponent.play.*` altında tr ve en'de string (oyunStili.test.mjs düzeni).
- [x] **Step 2: Run** `cd frontend && npm test` → FAIL.
- [x] **Step 3: Implement** lib + i18n + `api.opponentPlay` + `AverageShapePitch` + `HeatMap` değişikliği + `RakipOyunBolumu.jsx`; `OpponentPage.jsx`'te tek `useQuery({ queryKey: ["opponent-play", id, son], queryFn: ({ signal }) => api.opponentPlay(id, son, { signal }) })`, panel yerleşimi spec §6 (sol: Muhtemel 11'den sonra diziliş + bölgeler; sağ: Eksikler'den sonra kilit pasörler + zayıf halkalar). `coverage.stats` false → dört panel yerine tek `Empty` (`noStats`). xA sütunu tüm satırlarda null ise gizli. Oyuncu adı `/oyuncu/{player_id}` bağlantısı (mevcut KilitOyuncular'daki bağlantı biçimiyle aynı).
- [x] **Step 4: Run** frontend komutu (Global Constraints) → test + eslint + build yeşil.
- [x] **Step 5: Görsel kontrol** — başsız Chrome (`chrome.exe --headless=new --screenshot`, 1280 ve 390 px) sahte cevapla ya da gerçek veri varsa API'yle: dört panel, boş durumlar, yatay taşma yok.
- [x] **Step 6: Commit** `STAGE8 - 8.7b: opponent play panels`.

### Task 5: Gerçek veri ve kabul (tarama bittikten sonra, kullanıcıyla)

- [x] **Step 1:** Tarama bitmiş, `python -m ingest.match_loader` ve `python -m features.match_profile` çalışmış olmalı (8.7a kapanış adımları).
- [x] **Step 2:** API (reload'suz) + `npm run dev`; TUR1'den iki rakip (ör. Galatasaray, Beşiktaş) ve bir SRB1 rakibi: dört panel, `based_on`, kapsam notları; 1280 ve 390 px ekran görüntüsü.
- [x] **Step 3:** Kullanıcı bakar: ortalama diziliş, kanat tercihi, kilit pasörler, zayıf halkalar futbol bilgisine uyuyor mu. İstenen eşik değişikliği → ilgili sabit + test güncellenir.
- [x] **Step 4:** Spec durumunu "uygulandı" yap, plan dosyasına (`merhaba-en-son-ne-calm-flask.md`) 8.7b notu; commit `STAGE8 - 8.7b: acceptance notes`.

## Kabul notları (2026-11-01)

- Gerçek veri: Trabzonspor (TUR1), Bursaspor (TUR2, dokunuş yok → iki panel "ısı haritası verisi yok"), Arsenal (ENG1); son 10 maçın 10'u. 1280 px ekran görüntüsü + kullanıcının 390 px mobil bakışı: beğenildi.
- Kullanıcı kararları (commit 7d2d8a7): hava/yer ikilisi zayıflığı yalnız savunma ve orta sahada; top kaybı 100 dokunuş başına akran yüzdeliğiyle (topu çok taşıyan cezalanmasın); kilit pasör / zayıf halka adları bizim oyuncu kaydından.
- Bağımlılık: 8.7a son düzeltmesi 4d4b411 (kadro sayfası olmayan takımlar maç kadrolarından eşleşiyor) sayesinde TUR2 rakiplerinde kilit pasör / zayıf halka dolu.
