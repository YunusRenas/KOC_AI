# Taktik motoru ve asistan yeni maç verisini kullansın (8.7c) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Taktik motoru 8.7b oyun yapısından yeni sinyal + kural üretsin; asistan rakip oyunu ve oyuncu maç profili sorularını cevaplasın.

**Architecture:** 8.7b'nin `oyun_verisi` DB katmanı ortak modüle taşınır; motor (`taktik/veri.yukle`) ve iki yeni asistan aracı onu çağırır. Yeni sinyaller saf fonksiyonla `TakimVerisi.oyun`'dan çıkar, kurallar `kurallar/oyun_yapisi.yaml`'da. Asistanda yeni niyet yok: `team_analysis` / `player_stats` kararından sonra saf `assistant/konu.py` konu seçer ve yeni araca yönlendirir.

**Tech Stack:** Python 3 (FastAPI, pandas, psycopg2, pytest), YAML kural kitabı, React (yalnız i18n + sekme listesi).

**Spec:** `docs/superpowers/specs/2026-11-01-taktik-asistan-yeni-veri-design.md`

Çalışma: dal `taktik-asistan-8-7c`; komutlar `backend` klasöründen, `PYTHONPATH=backend`, venv `C:\Users\<kullanici>\PycharmProjects\KOC_AI\.venv\Scripts\python.exe` (aşağıda `python`). Commit mesajı biçimi `STAGE8 - 8.7c: <özet>` + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Global Constraints

- Arayüz ve cevap metinleri iki dilli (TR + EN); sabit Türkçe metin koyma. Türkçe ekler `assistant.cevap.ek()` ile.
- Yeni kurallar `durum: taslak`, `yazar: claude`; her kuralda `rakip.mac_sayisi >= 5`.
- Yeni sinyaller tür `mac`; örnek sayısı = dayandığı maç sayısı (`based_on.touches` ya da `based_on.stats`).
- Pay sinyalleri 0–1 (8.7b cevabındaki yüzde ÷ 100); bek ileri çıkışı metre.
- Isı haritası / istatistik yoksa sinyal `None` (kural "veri yok"), asla istisna.
- Eşikler `taktik.dagilim` ile, takımların yaklaşık %10–30'unda tetiklenecek şekilde; kullanıcı onayından sonra YAML'a.
- Asistan kabulü: geliştirme seti 30/30, test macro-F1 ≥ 0,80, yeni konu soruları hepsi doğru niyet + konu.
- "{O} nerede oynuyor" `player_profile` (kulüp) kalır.
- API'yi `--reload` olmadan çalıştır. Push yok (kullanıcı "github'a gönder" demeden).

## Review Focus

1. Üçlü savunma (muhtemel 11'de bek yuvası yok) ya da bekin ortalama konumu yok (30 dokunuş altı) → bek sinyali `None`, motor çalışır — Task 2 testi `test_bek_yoksa_bos`.
2. Rakip sayfasında adsız soru ("hangi kanattan oynuyor?") bağlamdaki kulübü kullanmalı — Task 6 testi `test_adsiz_kanat_sorusu_baglamdaki_kulup`.
3. "{O} nerede oynuyor" saha konusuna düşmemeli; "{O} sahanın neresinde oynuyor" düşmeli — Task 6 testi `test_nerede_oynuyor_saha_konusu_degil`.
4. Isı haritası olmayan ligdeki oyuncu için "sahanın neresinde" → açık not, istisna yok — Task 6 testi `test_saha_isi_haritasi_yok_notu`.
5. `oyun_verisi` istisna atarsa taktik motoru eski sinyallerle sürer, yeni kurallar "veri yok" — Task 2 testi `test_yukle_oyun_hatasi_motoru_durdurmaz`.

---

### Task 1: `oyun_verisi`'ni ortak modüle taşı

**Files:**
- Create: `backend/opponent_play_veri.py`
- Modify: `backend/opponent_routes.py` (`oyun_verisi`, `_profiller`, `ISTATISTIK_SORGU_SUTUNLARI` taşınır; rota yeni modülü çağırır)
- Test: `backend/tests/test_opponent_play_route.py` (mevcut), `backend/tests/test_opponent_play_veri.py` (yeni)

**Interfaces:**
- Produces: `opponent_play_veri.oyun_verisi(conn, club_id: int, last: int, analiz: dict | None = None) -> dict` — 8.7b gövdesi (`coverage, based_on, average_shape, zones, playmakers, weak_links`), adlar `adlari_uygula` ile düzeltilmiş. `analiz` verilirse (`takim_analizi(conn, club_id, last)` sonucu) yeniden hesaplanmaz.

- [ ] **Step 1: Failing test** — `tests/test_opponent_play_veri.py`:
  - `test_analiz_verilince_yeniden_hesaplanmaz(monkeypatch)`: `opponent_play_veri.takim_analizi`'ni sayaçlı sahteyle değiştir, `analiz={"frames": (pd.DataFrame(), None, None, None), "analysis": None, "club": {}, "excluded_refs": [], "unavailable": []}` ile çağır → sayaç 0, dönen `coverage == {"stats": False, "touches": False}`.
  - `test_rota_ortak_modulu_kullanir()`: `import opponent_routes, opponent_play_veri; assert opponent_routes.oyun_verisi is opponent_play_veri.oyun_verisi`.
- [ ] **Step 2:** `python -m pytest tests/test_opponent_play_veri.py -q` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3:** Fonksiyonları yeni modüle taşı (gövde aynı; ad düzeltmesi dahil), `analiz` parametresini ekle; `opponent_routes.py` `from opponent_play_veri import oyun_verisi` ile kullanır (döngüsel import olmaması için `takim_analizi` ve `_df` yeni modülde `opponent`/yerel yardımcıdan alınır).
- [ ] **Step 4:** `python -m pytest tests/test_opponent_play_veri.py tests/test_opponent_play_route.py tests/test_opponent_play.py -q` → PASS.
- [ ] **Step 5:** Commit `STAGE8 - 8.7c: shared opponent play data module`.

### Task 2: Oyun sinyalleri ve `TakimVerisi.oyun`

**Files:**
- Modify: `backend/taktik/sinyaller.py` (`TakimVerisi.oyun`, `OYUN_SINYAL_ADLARI`, `oyun_sinyalleri`, `hesapla`, `BILINEN_SINYALLER`)
- Modify: `backend/taktik/veri.py` (`yukle`)
- Test: `backend/tests/test_taktik_sinyaller.py`, `backend/tests/test_taktik_veri.py`

**Interfaces:**
- Consumes: `oyun_verisi(conn, club_id, last, analiz)` (Task 1).
- Produces: `TakimVerisi.oyun: dict | None = None` (son alan, varsayılanlı); `OYUN_SINYAL_ADLARI = ["sol_kanat_payi", "orta_payi", "sag_kanat_payi", "hucum_ucte_bir_payi", "kendi_ucte_bir_payi", "sol_bek_ileri_m", "sag_bek_ileri_m", "oyun_kurucu_pas_payi", "oyun_kurucu_pozisyon"]`; `oyun_sinyalleri(t: TakimVerisi) -> dict[str, Sinyal]` (ön eksiz ad). `hesapla` bunları `rakip.` ve `biz.` önekiyle ekler; `BILINEN_SINYALLER` iki önek için içerir.

Hesap kuralları (spec §4.1):
- `zones.lanes` → `sol_kanat_payi = left/100`, `orta_payi = center/100`, `sag_kanat_payi = right/100`; `zones.thirds` → `hucum_ucte_bir_payi = final/100`, `kendi_ucte_bir_payi = own/100`; örnek `based_on.touches`.
- Bek: muhtemel 11'de (`_xi(t)`) `bek_yuvasi_mi(o)` olan oyuncu; taraf `o["y"] < 0.5` sol. `average_shape.players`'ta aynı `player_id`'nin `real.x - paper.x` (bir tarafta birden çok varsa `abs(y-0.5)` en büyük olan); `real` yoksa ya da yuva yoksa `None`.
- `oyun_kurucu_pas_payi = playmakers[0].pass_share/100`, etiket `playmakers[0].name`; `oyun_kurucu_pozisyon = playmakers[0].chances_created` (etiket aynı); örnek `based_on.stats`.
- `t.oyun is None` ya da ilgili bölüm `None` → o sinyaller `_bos("mac")`.

- [ ] **Step 1: Failing tests** (`test_taktik_sinyaller.py`; sahte `TakimVerisi` mevcut yardımcıyla, `oyun` sözlüğü elle):
  - `test_oyun_kanat_ve_ucte_bir_paylari`: lanes `{left: 46, center: 30, right: 24}`, thirds `{own: 20, middle: 45, final: 35}`, `based_on.touches=10` → `sol_kanat_payi.deger == 0.46`, `hucum_ucte_bir_payi.deger == 0.35`, `.ornek == 10`, `.tur == "mac"`.
  - `test_bek_ileri_metre`: xi'de sol bek (x 0.3, y 0.1, id 7) ve sağ bek (x 0.3, y 0.9, id 8); average_shape 7 için paper.x 30.7 real.x 50.0, 8 için real `None` → `sol_bek_ileri_m.deger == pytest.approx(19.3)`, `sag_bek_ileri_m.deger is None`.
  - `test_bek_yoksa_bos` (Review Focus 1): üçlü savunma xi (hiçbiri `bek_yuvasi_mi` değil) → iki bek sinyali `None`.
  - `test_oyun_kurucu`: playmakers `[{name: "Elitim", pass_share: 14, chances_created: 1.51}]`, `based_on.stats=10` → `oyun_kurucu_pas_payi.deger == 0.14`, `.etiket == "Elitim"`, `oyun_kurucu_pozisyon.deger == 1.51`.
  - `test_oyun_yoksa_hepsi_bos`: `oyun=None` → 9 sinyalin hepsi `None`; `zones=None, average_shape=None` (dokunuş yok) + playmakers dolu → yalnız oyun kurucu sinyalleri dolu.
  - `test_hesapla_oyun_sinyallerini_iki_tarafa_ekler`: `hesapla(rakip, biz)` anahtarlarında `rakip.sol_kanat_payi` ve `biz.sol_kanat_payi`; ikisi de `BILINEN_SINYALLER`'de.
- [ ] **Step 2: Failing tests** (`test_taktik_veri.py`, `oyun_verisi` ve `takim_analizi` sahte):
  - `test_yukle_oyun_alanini_doldurur`: sahte `oyun_verisi` `{"coverage": ...}` döner → `yukle(1).oyun` o sözlük; sahte `oyun_verisi`'ne `analiz` olarak `takim_analizi` sonucu geçmiş.
  - `test_yukle_oyun_hatasi_motoru_durdurmaz` (Review Focus 5): sahte `oyun_verisi` `RuntimeError` atar → `yukle(1).oyun is None`, istisna yok.
- [ ] **Step 3:** Run `python -m pytest tests/test_taktik_sinyaller.py tests/test_taktik_veri.py -q` → yeni testler FAIL.
- [ ] **Step 4:** Uygula. `yukle` içinde `oyun_verisi(conn, club_id, son, analiz=t)` `try/except Exception` ile; hata `log.exception` + `None`.
- [ ] **Step 5:** `python -m pytest tests/test_taktik_*.py -q` → PASS.
- [ ] **Step 6:** Commit `STAGE8 - 8.7c: play-structure signals for the tactics engine`.

### Task 3: `bastirir`, `oyun_yapisi` başlığı ve kurallar

**Files:**
- Modify: `backend/taktik/kitap.py` (`KATEGORILER`, `Kural.bastirir`, `_kural`, yüklemede `bastirir` doğrulaması)
- Modify: `backend/taktik/motor.py` (`calistir`)
- Create: `backend/taktik/kurallar/oyun_yapisi.yaml`
- Modify: `frontend/src/lib/tactics.js`, `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js`
- Test: `backend/tests/test_taktik_kitap.py`, `backend/tests/test_taktik_motor.py`

**Interfaces:**
- Consumes: Task 2 sinyal adları.
- Produces: `Kural.bastirir: tuple[str, ...] = ()`; `KATEGORILER` sonuna değil `"hucum"`'dan sonra `"oyun_yapisi"`; frontend `KATEGORILER` aynı sıra; i18n kategori adı `oyun_yapisi: "Oyun yapısı"` / `"Playing style"`.

Kurallar (spec §4.2; **geçici eşikler**, Task 4'te kalibre edilir): E1 = 0.40 (`sol/sag_kanat_payi`), E2 = 15 (`sol/sag_bek_ileri_m`), E3 = 0.35 (`hucum_ucte_bir_payi`), E4 = 0.40 (`kendi_ucte_bir_payi`), E5 = 0.15 (`oyun_kurucu_pas_payi`). id'ler: `rakip-sol-kanat-agirlikli`, `rakip-sag-kanat-agirlikli`, `rakip-sol-bek-ileride` (`bastirir: [sol-bek-arkasi]`), `rakip-sag-bek-ileride` (`bastirir: [sag-bek-arkasi]`), `rakip-onde-oynuyor`, `rakip-derin-blok`, `oyun-kurucuyu-kapat`; hepsi `taraf: rakip`, `oncelik: 2`. Öneri metinleri spec §4.2 tablosundaki özetin tam cümlesi (TR + EN); `neden` örnekleri:
- kanat: `"Son {rakip.mac_sayisi:sayi} maçta dokunuşlarının {rakip.sol_kanat_payi:yuzde|si} sol kanatta."`
- bek: `"Sol bekleri ortalama {rakip.sol_bek_ileri_m:sayi} m, kâğıttaki yerinden önde oynuyor."`
- oyun kurucu: `"{rakip.oyun_kurucu_pas_payi:ad}: takım paslarındaki payı {rakip.oyun_kurucu_pas_payi:yuzde}, maç başı {rakip.oyun_kurucu_pozisyon:ondalik} pozisyon."`

- [ ] **Step 1: Failing tests**
  - `test_taktik_kitap.py`: testteki `KATEGORILER` kümesine `"oyun_yapisi"` ekle; `test_bastirir_bilinmeyen_id_hata` (geçici klasörde kural `bastirir: [yok-boyle]` → kural atlanır, `hatalar`'da mesajda `bastirir`); `test_bastirir_kendini_hata`; `test_oyun_yapisi_kurallari_yuklenir` (gerçek kitapta 7 id, hepsi `durum == "taslak"`, `bastirir` doğru).
  - `test_taktik_motor.py`: `test_bastirilan_kural_gizlenir` (iki kural tetiklenir, A `bastirir: [B]` → yalnız A); `test_bastiran_tetiklenmezse_bastirilan_gorunur` (A'nın sinyali `None` → B görünür, A `calismayanlar`'da); `test_bastirilan_calismayanlara_girmez`.
- [ ] **Step 2:** `python -m pytest tests/test_taktik_kitap.py tests/test_taktik_motor.py -q` → FAIL.
- [ ] **Step 3:** Uygula: `_kural` `bastirir`'ı str listesi olarak okur; kitap tüm dosyalar okunduktan sonra bilinmeyen/kendini bastıran kuralı çıkarıp `hatalar`'a yazar; `calistir` döngüden sonra tetiklenen kuralların `bastirir` birleşimini `oneriler`'den süzer (`kisa_liste` süzülmüş listeden). YAML + frontend sekme + i18n.
- [ ] **Step 4:** `python -m pytest tests/test_taktik_*.py -q` → PASS; `cd frontend && npm test && npx eslint src/lib src/i18n && npm run build` → geçer.
- [ ] **Step 5:** Commit `STAGE8 - 8.7c: suppression, playing-style rules and tab`.

### Task 4: Eşik kalibrasyonu (gerçek veri, kullanıcı onayı)

**Files:**
- Modify: `backend/taktik/kurallar/oyun_yapisi.yaml` (yalnız eşikler)
- Modify: `backend/taktik/dagilim.py` yalnız gerekiyorsa (yeni sinyallerin değer dağılımını da CSV'ye yazmak için)

- [ ] **Step 1:** API kapalıyken boş RAM'e bak (≥ 2 GB); `python -m taktik.dagilim` (tüm ligler) → CSV `data_lake/...taktik_dagilim_*.csv`. Yeni 7 kuralın tetik / veri yok / oran satırları.
- [ ] **Step 2:** Yeni sinyallerin takım dağılımından (dokunuşu olan takımlar) her kural için %10–30 tetikleyen yuvarlak eşik seç (pay sinyalleri 0,05 adımla, metre 1 m adımla).
- [ ] **Step 3:** Tabloyu kullanıcıya göster: kural, eski geçici eşik, önerilen eşik, tetiklenme oranı, örnek takımlar. **Onay bekle.**
- [ ] **Step 4:** Onaylanan eşikleri YAML'a yaz; `python -m taktik.dagilim` tekrar → oranlar %10–30. `python -m pytest tests/test_taktik_*.py -q` → PASS.
- [ ] **Step 5:** Commit `STAGE8 - 8.7c: calibrated playing-style thresholds`.

### Task 5: Asistan araçları ve ısı haritası özeti

**Files:**
- Modify: `backend/opponent_play.py` (`izgara_ozeti`)
- Modify: `backend/players_v2_routes.py` (`son_maclar`)
- Modify: `backend/assistant/araclar.py` (`OyunGirdi`, `ProfilGirdi`, `opponent_play`, `player_match_profile`)
- Test: `backend/tests/test_opponent_play.py`, `backend/tests/test_assistant_araclar.py`

**Interfaces:**
- Consumes: `oyun_verisi` (Task 1); `get_player_match_profile(player_id)` (mevcut, `players_v2_routes.py:322`).
- Produces:
  - `izgara_ozeti(grid: list[int | float]) -> dict | None` → `{"lanes": {"left","center","right"}, "thirds": {"own","middle","final"}}` tam sayı yüzdeler (toplam 100, 8.7b `_yuzdeler` ile). Izgara 21 sütun (x, 5 m) × 14 satır (y, 68/14 m), indeks `satir*21 + sutun`; şerit satır merkezinin y'sine göre (`< 68/3` sol, `< 2*68/3` orta), üçte bir sütuna göre (`sutun < 7` own, `< 14` middle). Boş/sıfır ızgara → `None`.
  - `son_maclar(cur, player_id: int, n: int = 5) -> list[dict]` → `[{"date", "competition", "minutes", "rating", "goals", "assists", "xg"}]`, `core.match_player_stats` (`source='fotmob'`), tarihe göre yeniden eskiye.
  - `OyunGirdi(TakimGirdi)`: `topic: str | None = None`. `ProfilGirdi(OyuncuGirdi)`: `topic: str | None = None`.
  - Araç `opponent_play` → `{"ok": True, "club": {"id", "name"}, **oyun_verisi(...)}`; `oyun_verisi` istisna atarsa (HTTPException dışı) `log.exception` + `{"ok": False, "reason": "no_data", "detail": "play_failed"}` (cevap: `VERI_YOK["play_failed"]` = "Oyun yapısı şu an hesaplanamadı." / "Playing style could not be computed right now." — Task 6'da `VERI_YOK`'a eklenir).
  - Araç `player_match_profile` → `{"ok": True, "player": _kimlik(profil), "profile": <match-profile cevabı>, "recent": son_maclar(...), "heat_summary": izgara_ozeti(...) , "heat_window": "season" | "last5" | None}` (sezon ızgarası yoksa son 5). Maç profili 404 → `{"ok": False, "reason": "no_data", "detail": "no_match_profile"}`.

- [ ] **Step 1: Failing tests**
  - `test_opponent_play.py`: `test_izgara_ozeti_serit_ve_ucte_bir` (yalnız satır 0, sütun 18'e 10 nokta → lanes left 100, thirds final 100); `test_izgara_ozeti_bos` (`[0]*294` → `None`).
  - `test_assistant_araclar.py`: `test_opponent_play_hata_no_data` (sahte `oyun_verisi` `RuntimeError` → `ok is False`, `detail == "play_failed"`; kulüp çözümü sahte). `@pytest.mark.db` (mevcut düzen): `test_opponent_play_araci` (gerçek bir FotMob kulübüyle `calistir("opponent_play", {"club": id})` → `ok`, `club.name`, `coverage` anahtarları); `test_player_match_profile_araci` (profili olan bir oyuncu → `recent` ≤ 5 satır, tarih azalan; `heat_window` `season`/`last5`/`None`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** `python -m pytest tests/test_opponent_play.py tests/test_assistant_araclar.py -q` → PASS.
- [ ] **Step 5:** Commit `STAGE8 - 8.7c: assistant tools for opponent play and match profile`.

### Task 6: Konu seçimi ve cevap metinleri

**Files:**
- Create: `backend/assistant/konu.py`
- Modify: `backend/assistant/asistan.py` (`karar`, `sor`)
- Modify: `backend/assistant/cevap.py` (`_rakip_oyunu`, `_mac_profili`, `_oyun_ozeti`, `_takim`, `cevapla`)
- Test: `backend/tests/test_assistant_konu.py` (yeni), `backend/tests/test_assistant_asistan.py`, `backend/tests/test_assistant_cevap.py`

**Interfaces:**
- Consumes: araçlar (Task 5); `assistant.cozumle.normalize`.
- Produces: `takim_konusu(norm: str) -> str | None` (`kanat|blok|oyun_kurucu|zayif_halka`), `oyuncu_konusu(norm: str) -> str | None` (`form|yuzdelik|saha`); listedeki sırayla ilk eşleşen. `karar`: `team_analysis` + konu → `("opponent_play", {"club", "last", "topic"})`; `player_stats` + konu → `("player_match_profile", {"player", "topic"})`. `sor`: konusuz `team_analysis` başarılıysa `result["play"] = calistir("opponent_play", {"club", "last"})`.

Desenler (normalize edilmiş ASCII metinde, `re.search`):
```python
TAKIM_KONULARI = [
    (r"\bkanat\w*|\btaraf\w*\b|\bwing\w*|\bflank\w*|\bside\b", "kanat"),
    (r"\bonde\b|\byuksek\w*|\bderin\w*|\bblok\w*|\bgeride\b|baski yap\w*|high line|\bdeep\b|\bblock\b|press(es|ing)? high", "blok"),
    (r"oyun\w* kim kur\w*|oyun kurucu\w*|\bpasor\w*|pas\w* kim|playmaker\w*|who creates|build ?up", "oyun_kurucu"),
    (r"zayif (halka|nokta)\w*|\byuklen\w*|acik veren|weak (link|spot)\w*", "zayif_halka"),
]
OYUNCU_KONULARI = [
    (r"son \d+ mac\w*|son maclar\w*|\bform\w*|last \d+ (games|matches)|recent form|lately", "form"),
    (r"90 (dakika|dk)\w*|per 90|\bkacinci\b|yuzdelik\w*|ligine gore|percentile|compared to (the )?league", "yuzdelik"),
    (r"sahanin neresi\w*|hangi bolge\w*|hangi kanat\w*|isi harita\w*|where on the pitch|heat ?map|which (side|wing)", "saha"),
]
```

Cevap biçimleri (TR; EN karşılığı aynı yapıda):
- kanat: `"{Takım} son {n} maçta en çok sol kanattan oynuyor: dokunuşların %46'sı solda, %30'u ortada, %24'ü sağda."` (en büyük pay "en çok"; farklar < 5 puansa "dengeli dağılıyor").
- blok: `"{Takım} önde oynuyor: dokunuşların %35'i hücum üçte birinde, %20'si kendi üçte birinde."` / derin blokta / orta blokta (hangisi büyükse).
- oyun_kurucu: `"{Takım} oyununu {ad} kuruyor: pasların %14'ü, maç başı 1,5 pozisyon. Sonra: {ad2}, {ad3}."`
- zayif_halka: `"{Takım}'ın zayıf halkaları: {ad} (hava topu, yüzdelik 2), …"` — sinyal adları rakip sayfasıyla aynı TR/EN sözlükten; liste boşsa `"belirgin bir zayıf halka yok"`.
- form: son 5 maç satırları `"12.10 · 90 dk · reyting 7,4 · 1 gol"`; satır yoksa `"Bu oyuncu için maç başı istatistik yok."`.
- yuzdelik: istenen istatistik (mevcut `ISTENEN_STAT` desenleriyle) ya da en yüksek 4 yüzdelik: `"Pas: 90 dk'da 15,0 — liginde aynı mevkide yüzdelik 35"`; 450 dk altında `"Yüzdelik için en az 450 dakika gerekiyor (şu an X dk)."`.
- saha: `"{Oyuncu} sağ kanat ağırlıklı (%55); dokunuşlarının %40'ı hücum üçte birinde."` + `link` profil; `heat_window` `None` → `"Bu ligde FotMob ısı haritası yayınlamıyor."`.
- dokunuş yok (kanat/blok): `"Bu ligde ısı haritası verisi yok; kanat ve blok bilgisi çıkarılamıyor."`.
- `_takim` sonuna `_oyun_ozeti(r["play"], dil)`: tek satır `"Oyun yapısı: 4-2-3-1, sol kanat ağırlıklı, önde oynuyor, oyunu Elitim kuruyor."` (veri olmayan parça atlanır).

- [ ] **Step 1: Failing tests** — `test_assistant_konu.py`:
  - parametrik `test_takim_konusu` / `test_oyuncu_konusu`: her konu için ≥ 2 TR + 1 EN örnek (normalize edilmiş), konusuz örnek `None` ("trabzonsporun son 10 maci" → `None`).
  - `YENI_SORULAR` (12 soru, sabit liste; Task 7 bunları modelle de ölçer): `("Bursaspor hangi kanattan oynuyor", "team_analysis", "kanat")`, `("Arsenal önde mi oynuyor", "team_analysis", "blok")`, `("Trabzonspor'un oyununu kim kuruyor", "team_analysis", "oyun_kurucu")`, `("Trabzonspor'un zayıf halkası kim", "team_analysis", "zayif_halka")`, `("which wing does Arsenal attack from", "team_analysis", "kanat")`, `("who is Bursaspor's playmaker", "team_analysis", "oyun_kurucu")`, `("Icardi son 5 maçta nasıl", "player_stats", "form")`, `("Elitim 90 dakikada kaç pas atıyor liginde kaçıncı", "player_stats", "yuzdelik")`, `("Saka sahanın neresinde oynuyor", "player_stats", "saha")`, `("Saka'nın ısı haritası", "player_stats", "saha")`, `("Salah's recent form", "player_stats", "form")`, `("where on the pitch does Saka play", "player_stats", "saha")`; `test_yeni_sorularin_konusu` konu fonksiyonuyla doğrular.
  - `test_nerede_oynuyor_saha_konusu_degil` (Review Focus 3): `oyuncu_konusu(normalize("Saka nerede oynuyor")) is None`.
- [ ] **Step 2: Failing tests** — `test_assistant_asistan.py` (sahte model + sahte `calistir`, mevcut düzen): `test_kanat_sorusu_opponent_play_cagirir`; `test_adsiz_kanat_sorusu_baglamdaki_kulup` (Review Focus 2: bağlam `club_id=142`, metin "hangi kanattan oynuyor", niyet `team_analysis` → `params["club"] == 142`, `params["topic"] == "kanat"`); `test_konusuz_takim_analizine_oyun_eklenir` (`result["play"]` var); `test_form_sorusu_mac_profili_cagirir`.
- [ ] **Step 3: Failing tests** — `test_assistant_cevap.py`: her konu için TR + EN metin (sahte sonuçlarla, yukarıdaki biçimler; Türkçe ek: "Trabzonspor'un", "Bursaspor'un"); `test_saha_isi_haritasi_yok_notu` (Review Focus 4: `heat_window=None` → not, istisna yok); `test_kanat_dokunus_yok_notu`; `test_takim_cevabina_oyun_ozeti_eklenir`.
- [ ] **Step 4:** Run → FAIL.
- [ ] **Step 5:** Uygula.
- [ ] **Step 6:** `python -m pytest tests/test_assistant_*.py -q` → PASS.
- [ ] **Step 7:** Commit `STAGE8 - 8.7c: assistant topics for opponent play and match form`.

### Task 7: Şablonlar ve niyet modelini yeniden eğitme

**Files:**
- Modify: `backend/assistant/veri_uret.py` (`team_analysis`, `player_stats` şablonları; `ADSIZ`)
- Modify: model dosyaları (`models/` altında `assistant.niyet` ne yazıyorsa) + `docs/models/intent.md`
- Test: `backend/tests/test_assistant_konu.py` (`test_yeni_sorular_modelle`)

- [ ] **Step 1:** Eski modeli yedekle: model dosyalarını oturum scratchpad'inde `niyet_yedek_8_7c/`'ye kopyala.
- [ ] **Step 2:** Her konu için ≥ 6 yeni şablon (TR ağırlıklı + EN), `{K}`/`{O}` yer tutucularıyla, `YENI_SORULAR`'ın birebir aynısı OLMADAN (ör. "{K} daha çok hangi taraftan atak yapıyor", "{K} geride mi bekliyor", "{K}'de pasları kim dağıtıyor", "{K}'nin en zayıf oyuncusu kim", "{O} son maçlarda nasıl", "{O} 90 dakika başına kaç top kazanıyor, liginde kaçıncı", "{O} hangi bölgede oynuyor", "{O}'nun ısı haritasını göster"). ADSIZ'a: "hangi kanattan oynuyor", "oyunu kim kuruyor", "zayıf halkası kim", "son maçlarda nasıl", "sahanın neresinde oynuyor".
- [ ] **Step 3: Failing test** — `test_yeni_sorular_modelle` (`@pytest.mark.db` değil; model dosyası yoksa `skip`): `assistant.asistan.sor(metin)` her `YENI_SORULAR` için `intent == beklenen niyet` ve `params["topic"] == beklenen konu` (kulüp/oyuncu çözümü gerçek dizinle; DB gerekiyorsa `@pytest.mark.db`). Eski modelle çalıştır → en az bir FAIL bekleniyor (yeni kalıplar öğretilmemiş); geçerse not et, devam et.
- [ ] **Step 4:** `python -m assistant.niyet` → çıktıda kazanan modelin `macro-F1` ≥ 0.80 ve `final_dev` `dev_accuracy == 1.0` (30/30).
- [ ] **Step 5:** `python -m pytest tests/test_assistant_*.py -q` → PASS (yeni sorular dahil). Ölçüt tutmazsa Step 1 yedeğini geri koy, şablonları gözden geçir, Step 4'ten tekrar.
- [ ] **Step 6:** Commit `STAGE8 - 8.7c: intent model retrained with play and form phrasings` (şablonlar + model + `docs/models/intent.md`).

### Task 8: Gerçek veriyle kabul (kullanıcıyla)

- [ ] **Step 1:** Tüm backend testleri `python -m pytest -q` + frontend `npm test`, `npm run build` → yeşil (eski ekranlardaki 25 lint problemi kapsam dışı; yeni dosyalarda 0).
- [ ] **Step 2:** API reload'suz + `npm run dev`. /rakip Taktik bölümü: Trabzonspor (142), Bursaspor (177; dokunuş yok → yalnız `oyun-kurucuyu-kapat` çalışır, diğer yeni kurallar "veri yok" listesinde), Arsenal (44) ve Task 4'te derin blok çıkan bir takım; "Oyun yapısı" sekmesi; TR/EN; 1280 px ekran görüntüsü (başsız Chrome), mobil kullanıcı bakar.
- [ ] **Step 3:** Asistan panelinde `YENI_SORULAR`'ın 12'si + 30 soruluk geliştirme setinden 5'i; cevaplar kullanıcıya gösterilir.
- [ ] **Step 4:** Kullanıcı kararlarına göre eşik/metin düzeltmesi (ilgili test + commit).
- [ ] **Step 5:** Spec durumunu "uygulandı" yap, plan dosyasına (`~/.claude/plans/merhaba-en-son-ne-calm-flask.md`) 8.7c notu; commit `STAGE8 - 8.7c: acceptance notes`; main'e hızlı ileri al.
