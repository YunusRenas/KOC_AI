# Aşama 9 — DL deneyi (autoencoder vs PCA) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `mac12` benzer oyuncu modelinde PCA adımına rakip bir autoencoder kurmak, ikisini kendini bulma testi + alt mevki uyumu + kullanıcının kör oyuyla karşılaştırmak ve kazananı `core.player_similar`'a bağlamak.

**Architecture:** `ml/similarity.py`'deki gömme adımı "kur / dönüştür" diye ikiye ayrılır; PCA ve AE aynı arayüzü sunar. Yarım profiller (`ml/kendini_bulma.py`) bellekte hesaplanır, DB'ye yazılmaz. Tek seferlik deney komutu `ml/dl_deneyi.py` ayar + ölçüm + kör listeler + oylama yapar ve kendi dosyalarına yazar; seçilen yöntem `models/similarity.json`'da `mac12_yontem` olarak durur ve `ml.similarity` onu kullanır.

**Tech Stack:** Python, numpy/pandas, scikit-learn (PCA), PyTorch 2.14.1 (yalnız ev PC; `requirements-dl.txt`), PostgreSQL, pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-dl-deneyi-autoencoder-design.md`

## Global Constraints

- Dal: `dl-deneyi-9` (sunucu-10b'den). Push yalnız kullanıcı "github'a gönder" derse.
- Komutlar `backend/` içinden, venv: `..\..\.venv\Scripts\python.exe`; testler `..\..\.venv\Scripts\python.exe -m pytest`.
- CI torch kurmaz: torch'u modül düzeyinde import eden dosya yok; torch yalnız fonksiyon içinde import edilir. torch testleri `pytest.importorskip("torch")`.
- AE eğitimi CPU'da, `torch.use_deterministic_algorithms(True)`, sabit tohumlar → aynı veri + aynı makinede birebir aynı liste.
- Üretimde AE: 5 tohum (0–4), benzerlik = 5 kosinüsün ortalaması. Ağırlık dosyası saklanmaz.
- Kendini bulma kapsamı: `mac12_matrisi`'ne giren VE her iki yarısı ≥ 450 dk olan oyuncular. Yarım yüzdeliği: oyuncunun tam profil ana ligi + mevki grubundaki akranların (≥ 450 dk) tam 12 ay p90 değerlerine göre; grup < `EN_AZ_GRUP` (5) → yüzdelik yok (→ 50).
- Ayar/rapor bölmesi grup içinde sabit tohumla %50/%50; ayar yalnız ayar yarısı sorgularıyla, rapor sayıları yalnız rapor yarısı sorgularıyla. Aday havuzu: gruptaki kapsamdaki tüm oyuncular. AE ve PCA her zaman grubun tüm tam profilleriyle eğitilir.
- Kör değerlendirme: 20 oyuncu (10 kullanıcı + 10 rastgele; kaleci en çok 2), her biri için iki yöntemin ilk 5'i, A/B oyuncu başına rastgele, benzerlik puanı gösterilmez, iki liste aynı biçimde.
- Karar: AE, "=" hariç oyların çoğunluğunu alırsa kazanır; eşitlik/kayıp → PCA. AE oy kazanıp kendini bulma ilk-5 ya da alt mevki uyumu (rapor yarısı, oyuncu sayısıyla ağırlıklı ortalama) PCA'dan 5 puandan fazla kötüyse kaydetmez, uyarır; `--onayla` ile kaydeder.
- `sezon` modeli PCA kalır; arayüz değişmez.
- Bellek: makinede boş RAM 1–2 GB olabilir → maç satırları lig lig okunur.

## Review Focus

1. Kullanıcının yazdığı oyuncu adı bulunamıyor / birden çok eşleşiyor / mac12 kapsamında değil (Türkçe harf: "İcardi", "Szymański") → çökmez; bulunamayanları ve hangi oyuncunun seçildiğini (en yüksek piyasa değerli) yazar, eksik kalanı rastgele oyuncuyla tamamlamaz, kullanıcıya sorulur. → Task 4 testi `test_kullanici_oyunculari_coz`.
2. Oy metni hatalı (eksik/fazla madde, "1C", aynı numara iki kez) → hiçbir şey kaydedilmez, ne beklendiği yazılır. → Task 5 testi `test_oylari_coz_hatalar`.
3. `oyla`, `calistir`'dan önce ya da anahtar dosyası yokken çalıştırılır → anlaşılır hata, `similarity.json` değişmez. → Task 5 testi `test_oyla_deney_yokken`.
4. Bir grupta kendini bulma kapsamı boş ya da < 10 oyuncu (yarısı ≥ 450 dk olan yok) → o grup raporda "yetersiz", deney diğer gruplarla sürer. → Task 4 testi `test_grup_yetersiz`.
5. `mac12_yontem = "ae"` kayıtlıyken torch yok (CI/sunucu) → PCA'ya düşer, günlükte uyarı, kart notu; liste yine yazılır. → Task 6 testi `test_torch_yoksa_pca`.

---

### Task 1: Gömmeyi "kur / dönüştür" diye ayırmak

**Files:**
- Modify: `backend/ml/similarity.py` (`gomme`, `kur`)
- Test: `backend/tests/test_similarity.py`

**Interfaces:**
- Produces:
  - `pca_kur(M: pd.DataFrame, agirliklar: dict | None) -> Gomucu` — `Gomucu` basit bir nesne (dataclass): `donustur(M: pd.DataFrame) -> np.ndarray` (birim uzunluk satırlar), `bilesen: int`, `ad: str = "pca"`.
  - `standart_agirlikli(M, agirliklar) -> tuple[np.ndarray, Callable[[pd.DataFrame], np.ndarray]]` — tam matrisin ağırlıklı standart hali + aynı ölçek/ağırlığı başka bir matrise (aynı sütunlar) uygulayan fonksiyon. AE de bunu kullanır.
  - `gomme(M, agirliklar=None) -> (E, n)` ve `kur(M, agirliklar, gomucu=None) -> dict` davranışı aynı kalır; `kur`, `gomucu` verilirse onunla gömer (`{"ids","sira","skor","bilesen"}`).

- [ ] **Step 1: Failing test** — `test_pca_kur_tam_matris_gomme_ile_ayni`: rastgele 80×10 M (tohum 0, `konum_x`, `konum_y` sütunlarıyla); `np.allclose(pca_kur(M, None).donustur(M), gomme(M)[0])` ve `bilesen == gomme(M)[1]`. `test_donustur_yeni_satir`: M'nin ilk 5 satırının kopyası `donustur` edilince tam matrisin ilk 5 satırıyla aynı vektörler.
- [ ] **Step 2:** `pytest tests/test_similarity.py -v` → yeni testler FAIL (`pca_kur` yok).
- [ ] **Step 3:** `standart_agirlikli`, `Gomucu`, `pca_kur` yaz; `gomme` bunları çağırsın; `kur`'a `gomucu=None` parametresi.
- [ ] **Step 4:** `pytest tests/test_similarity.py tests/test_similarity_mac12.py tests/test_similar_level.py -v` → hepsi PASS.
- [ ] **Step 5:** Commit `refactor(benzerlik): gömme kur/dönüştür ayrımı (PCA)`.

### Task 2: Autoencoder gömücüsü

**Files:**
- Create: `backend/ml/similarity_ae.py`
- Test: `backend/tests/test_similarity_ae.py`

**Interfaces:**
- Consumes: `standart_agirlikli`, `Gomucu` (Task 1).
- Produces:
  - `torch_var() -> bool`
  - `AE_URETIM_TOHUMLARI = (0, 1, 2, 3, 4)`
  - `ae_kur(M: pd.DataFrame, agirliklar: dict | None, k: int, gizli: int, tohumlar=AE_URETIM_TOHUMLARI) -> Gomucu` — `ad="ae"`, `bilesen=k`. `donustur(M2)`: her tohumun kodu birim uzunluğa getirilir, kodlar yan yana eklenip `sqrt(len(tohumlar))`'a bölünür → `E @ E.T` = tohum kosinüslerinin ortalaması; `komsular()` değişmeden çalışır.

Ağ ve eğitim değerleri (spec "builder'a" bıraktı, burada sabitlendi): kodlayıcı `giriş → gizli → k` (ReLU, darboğaz doğrusal), çözücü `k → gizli → giriş`; Adam lr 1e-3, weight_decay 1e-5, batch 256, en çok 400 epoch, erken durdurma sabrı 25 (satırların tohuma bağlı rastgele %15'i üzerinde MSE); CPU, `torch.manual_seed(tohum)`, `torch.use_deterministic_algorithms(True)`, `torch.set_num_threads(min(4, os.cpu_count()))`. torch import'u fonksiyon içinde.

- [ ] **Step 1: Failing tests** (dosya başında `torch = pytest.importorskip("torch")`):
  - `test_ae_tekrarlanabilir`: 300×12 sentetik M (3 küme), `ae_kur(M, None, k=4, gizli=32, tohumlar=(0, 1))` iki kez → `donustur(M)` birebir eşit (`np.array_equal`).
  - `test_ae_birim_ve_ortalama_kosinus`: `E = g.donustur(M)`; `np.allclose(np.diag(E @ E.T), 1)`.
  - `test_ae_kumeleri_ayirir`: aynı kümeden komşu oranı (ilk 5) > 0.9.
  - Ayrı dosya `tests/test_similarity_ae_cpu.py` (importorskip YOK, CI'da da koşar): `test_torch_yokken_false` — `monkeypatch.setitem(sys.modules, "torch", None)` → `torch_var() is False`; modülün torch'suz import edilebildiği de bu testle görülür.
- [ ] **Step 2:** `pytest tests/test_similarity_ae.py tests/test_similarity_ae_cpu.py -v` → FAIL.
- [ ] **Step 3:** `ml/similarity_ae.py` yaz.
- [ ] **Step 4:** Aynı komut → PASS (evde torch var).
- [ ] **Step 5:** Commit `feat(benzerlik): autoencoder gömücüsü (5 tohum ortalaması, CPU deterministik)`.

### Task 3: Yarım profiller ve kendini bulma ölçüsü

**Files:**
- Create: `backend/ml/kendini_bulma.py`
- Test: `backend/tests/test_kendini_bulma.py`

**Interfaces:**
- Consumes: `features.match_profile` (`istatistik_toplamlari`, `oyuncu_istatistikleri`, `yuzdelik`, `TERS`, `ESIK_DAKIKA`, `EN_AZ_GRUP`, `izgara`, `tum_sutunlar`), `opponent_play.izgara_ozeti`, `ml.similarity_mac12` (`BOLGE_SUTUNLARI`, `_isi_bolgesi`), Task 1 `Gomucu`.
- Produces:
  - `yarimlara_bol(maclar: pd.DataFrame) -> pd.Series` — girdi `player_id, match_id, date`; çıktı aynı index'le `"A"`/`"B"`: oyuncu başına (date, match_id) sırasında tek sıra A, çift sıra B.
  - `yarim_istatistikleri(stats: pd.DataFrame) -> dict[int, dict[str, dict]]` — girdi maç satırları + `yarim` sütunu; `{oyuncu: {"A": {"minutes": float, "stats": oyuncu_istatistikleri(...)}, "B": ...}}`.
  - `referans_yuzdelikleri(yarimlar: dict, tam: pd.DataFrame, istatistikler: list[str]) -> dict` — `tam` = `mac12_veri` satırları (`player_id, competition_ref, position_group, minutes, stats`); her yarımın `stats[ad]["percentile"]` alanını oyuncunun tam profil `(competition_ref, position_group)` akranlarının (≥ `ESIK_DAKIKA`) tam p90'larına göre `yuzdelik(..., ters=ad in TERS)` ile doldurur; akran < `EN_AZ_GRUP` → None.
  - `yarim_bolgeleri(touches: pd.DataFrame) -> dict[tuple[int, str], list[float] | None]` — girdi `player_id, yarim, xs, ys`; yarım başına `izgara` toplanıp `izgara_ozeti` → `_isi_bolgesi`.
  - `yarim_matrisi(yarimlar: dict, bolgeler: dict, tam_M: pd.DataFrame, yarim: str) -> pd.DataFrame` — `tam_M` ile aynı sütunlar ve aynı sıra; satırlar = her iki yarısı ≥ `ESIK_DAKIKA` olan `tam_M` oyuncuları; istatistik yüzdeliği yoksa 50; bölge yoksa `tam_M`'deki satır.
  - `kendini_bulma(EA: np.ndarray, EB: np.ndarray, sorgu: np.ndarray) -> dict` — `EA[i]`, `EB[i]` aynı oyuncu; `sorgu` bool maske; `{"n": int, "havuz": int, "ilk1": float, "ilk5": float, "ortanca_sira": float, "rastgele_ilk1": 1/havuz, "rastgele_ilk5": 5/havuz}` (sıra 1'den başlar).
  - `yarim_verisi_oku(conn, oyuncular: list[int], pencere: tuple[date, date]) -> tuple[pd.DataFrame, pd.DataFrame]` — `(stats_with_yarim, touches_with_yarim)`; önce tüm liglerden yalnız `player_id, match_id, date` (minutes > 0) okunup yarımlara bölünür, sonra istatistik ve dokunuşlar LİG LİG okunup `yarim` eklenir. Pencere `core.player_profile_12m` `window_start/window_end`.

- [ ] **Step 1: Failing tests:**
  - `test_yarimlara_bol_sirali_donusumlu`: oyuncu 1'in 5 maçı karışık sırada verilir → tarih sırasına göre A,B,A,B,A; iki oyuncu birbirini etkilemez.
  - `test_referans_yuzdelik_tam_akranlara_gore`: 6 akranın tam p90'ı [1..6], yarım p90 = 3.5 → percentile 50; `ters` istatistikte (`dispossessed`) ters yön; akran 4 → None.
  - `test_yarim_matrisi_sutunlar_ve_dolgu`: sütunlar `tam_M.columns` ile aynı; eksik yüzdelik 50; bölgesiz yarım `tam_M` satırını alır; bir yarısı 400 dk olan oyuncu dışarıda.
  - `test_kendini_bulma_mukemmel_ve_rastgele`: `EA == EB` (birim, 20 oyuncu) → ilk1 = 1.0, ortanca_sira = 1; `sorgu` maskesi yalnız işaretlileri sayar, havuz 20.
- [ ] **Step 2:** `pytest tests/test_kendini_bulma.py -v` → FAIL.
- [ ] **Step 3:** `ml/kendini_bulma.py` yaz.
- [ ] **Step 4:** Aynı komut → PASS.
- [ ] **Step 5:** Commit `feat(benzerlik): yarım profiller ve kendini bulma ölçüsü`.

### Task 4: Deney komutu — ayar, ölçüm, kör listeler

**Files:**
- Create: `backend/ml/dl_deneyi.py`
- Test: `backend/tests/test_dl_deneyi.py`

**Interfaces:**
- Consumes: Task 1–3; `ml.similarity` (`uyum_kumede`, `rastgele_kumede`, `komsular`, `GRUP_ESLESME`, `KOMSU`), `ml.similarity_mac12` (`mac12_veri`, `mac12_matrisi`, `MAC12_PROFIL`, `BOLGE_SUTUNLARI`, `BOLGE_AGIRLIGI`), `ml.common` (`meta_yaz`, `meta_oku`, `KART_DIR`).
- Produces (Task 5 kullanır):
  - `python -m ml.dl_deneyi calistir --oyuncular "Ad1;Ad2;…"` (tam 10 ad).
  - `models/dl_deneyi.json` (`meta_yaz("dl_deneyi", …)`): `{"gruplar": {grup: {"oyuncu", "kapsam", "pca": {"bilesen", "kendini_bulma", "alt_mevki"}, "ae": {"ayar": {"k", "gizli"}, "tohum_oynakligi": [...], "kendini_bulma", "alt_mevki"}, "rastgele_alt_mevki"}}, "ayar_denemeleri": [...], "kor": {"oyuncular": [{"no", "player_id", "ad", "kaynak": "kullanici"|"rastgele"}]}, "ae_ayar": {grup: {"k", "gizli"}}}` — `kendini_bulma` = Task 3 sözlüğü, ısılı/ısısız ayrı da (`"isili"`, `"isisiz"`).
  - `models/dl_deneyi_anahtar.json`: `{no: {"A": "pca"|"ae", "B": …}}` (kullanıcıya gösterilmez; oylamadan önce commit edilmez — Task 7'de karar sonrası commit edilir).
  - `backend/data_lake/dl_deneyi/kor_degerlendirme.html` (repo dışı) + aynı tablo konsola: `no. Oyuncu (kulüp, lig, yaş) | Liste A: 5 ad (kulüp, lig, yaş) | Liste B: …`.
  - Saf yardımcılar: `ayar_rapor_bol(ids: np.ndarray, tohum: int) -> np.ndarray[bool]` (True = rapor), `ayar_sec(denemeler: list[dict]) -> dict` (en yüksek ilk5 → ilk1 → küçük k → küçük gizli), `kullanici_oyunculari_coz(conn, adlar: list[str], kapsam: set[int]) -> tuple[list[int], list[str]]` (bulunan id'ler, sorunlu adlar + nedeni; arama oyuncu arama ucundaki gibi `p.search_name` + `core.search_norm(%s)` ile, `is_active`, birden çok eşleşmede en yüksek `market_value_eur` seçilir ve konsola hangisinin seçildiği yazılır), `rastgele_sec(adaylar: pd.DataFrame, haric: set[int], tohum: int) -> list[int]` (10 oyuncu: ATT 3, MID 3, DEF 2, GK 2; mümkünse farklı ligler), `ab_ata(nolar: list[int], tohum: int) -> dict`.
- Ayar ızgarası: `k ∈ {4, 6, 8, 10, 12, 16}` (k < giriş sütun sayısı), `gizli ∈ {32, 64}`; ayarda 2 tohum (0, 1), raporda üretim 5 tohum. Tohumlar arası oynaklık: seçilen ayarla tek tek 5 tohumun rapor ilk5'i.
- Kullanıcı adlarından biri sorunluysa: hiçbir dosya yazılmaz, sorunlular yazılır, çıkış kodu 2.

- [ ] **Step 1: Failing tests:**
  - `test_ayar_rapor_bol_sabit_ve_yari`: aynı tohum aynı maske; True oranı 0.5 ± 1 oyuncu.
  - `test_ayar_sec_sirasi`: eşit ilk5'te ilk1 büyük olan; o da eşitse küçük k.
  - `test_kullanici_oyunculari_coz` (DB testi, conftest'in DB yoksa atla kuralıyla): gerçek DB'de var olmayan "Zzzqx Yokoyuncu" → sorunlu "bulunamadı"; büyük/küçük harf ve Türkçe İ ile yazılmış bilinen bir oyuncu (kapsamdaki en değerli oyuncu adından türetilir) → bulunur; kapsam dışı id → sorunlu "son 12 ay verisi yetersiz".
  - `test_rastgele_sec_kaleci_ve_haric`: en çok 2 GK, `haric` dışında, 10 oyuncu, tekrarsız.
  - `test_ab_ata_dengeli_ve_sabit`: aynı tohum aynı atama; her no için {"A","B"} = {"pca","ae"}.
  - `test_grup_yetersiz`: `grup_deneyi(...)` (iç fonksiyon) kapsamı 9 oyuncu olan grup için `{"durum": "yetersiz"}` döner, istisna atmaz.
- [ ] **Step 2:** `pytest tests/test_dl_deneyi.py -v` → FAIL.
- [ ] **Step 3:** `ml/dl_deneyi.py` (`calistir` alt komutu ve yardımcılar) yaz. Model kartı `docs/models/dl_deneyi.md`: amaç, yöntem, üç kanıt tabloları (grup başına PCA vs AE vs rastgele; ısılı/ısısız), ayar denemeleri, tohum oynaklığı, "Karar: kör oy bekleniyor".
- [ ] **Step 4:** Aynı komut → PASS.
- [ ] **Step 5:** Commit `feat(benzerlik): DL deney komutu — ayar, kendini bulma, kör listeler`.

### Task 5: Oylama ve karar

**Files:**
- Modify: `backend/ml/dl_deneyi.py`
- Test: `backend/tests/test_dl_deneyi.py`

**Interfaces:**
- Consumes: Task 4 dosyaları.
- Produces:
  - `python -m ml.dl_deneyi oyla "1A 2B 3= …" [--onayla]`
  - `oylari_coz(metin: str, n: int = 20) -> dict[int, str]` (`"A"|"B"|"="`; ayırıcı boşluk/virgül; büyük-küçük harf serbest; hata → `ValueError` mesajında beklenen biçim).
  - `karar_ver(oylar: dict, anahtar: dict, gruplar: dict) -> dict` — `{"ae_oy", "pca_oy", "esit", "kazanan": "ae"|"pca", "uyari": str | None}`; uyarı kuralı Global Constraints'teki gibi (rapor yarısı, `kendini_bulma.ilk5` ve `alt_mevki` oyuncu sayısıyla ağırlıklı ortalama, fark > 0.05).
  - Kayıt: `dl_deneyi.json`'a `"oylar"`, `"karar"` eklenir (kartta karar bölümü + kör anahtar açılır: hangi oyda hangi yöntem). `similarity.json`'a `mac12_yontem` (`"pca"|"ae"`) ve `ae_ayar` (Task 4'teki) yazılır — mevcut içeriği koruyarak (`meta_oku` + güncelle + `meta_yaz`). Uyarı varsa ve `--onayla` yoksa: kart/JSON'a oylar yazılır ama `similarity.json` değişmez, çıkış kodu 3.

- [ ] **Step 1: Failing tests:**
  - `test_oylari_coz_gecerli`: `"1a, 2B 3="` + 17 madde daha → 20 kayıt.
  - `test_oylari_coz_hatalar`: 19 madde, "1C", "1A 1B", "21A" → her biri `ValueError`.
  - `test_karar_cogunluk_ve_esitlik`: AE 8, PCA 7, = 5 → ae; 7–7 → pca; hepsi "=" → pca.
  - `test_karar_uyari`: AE oy kazanır ama ilk5 farkı 0.06 → `uyari` dolu.
  - `test_oyla_deney_yokken`: `MODEL_DIR` geçici klasöre monkeypatch'li, dosya yok → anlaşılır hata, `similarity.json` oluşmaz.
  - `test_oyla_similarity_alanlarini_korur`: önceden `{"winner": "mac12", ...}` olan `similarity.json` → `winner` korunur, `mac12_yontem` eklenir.
- [ ] **Step 2:** `pytest tests/test_dl_deneyi.py -v` → yeni testler FAIL.
- [ ] **Step 3:** `oyla` alt komutu, `oylari_coz`, `karar_ver`, kayıt.
- [ ] **Step 4:** Aynı komut → PASS.
- [ ] **Step 5:** Commit `feat(benzerlik): kör oylama ve karar kaydı`.

### Task 6: `ml.similarity`'ye bağlama

**Files:**
- Modify: `backend/ml/similarity.py` (`_modelleri_kur`, `main`, `_kart_yaz`)
- Test: `backend/tests/test_similarity.py`

**Interfaces:**
- Consumes: `ae_kur`, `torch_var` (Task 2), `pca_kur` (Task 1); `similarity.json` alanları `mac12_yontem`, `ae_ayar` (Task 5).
- Produces: `_modelleri_kur(sezon_df, mac_df, mac12_yontem: str = "pca", ae_ayar: dict | None = None)`; `main` önceki `mac12_yontem`, `ae_ayar` alanlarını yeni rapora taşır; rapora `"mac12_yontem_kullanilan"` (gerçekte kullanılan; torch yoksa "pca"); kartta tek satır: "mac12 gömme yöntemi: PCA | autoencoder (bkz. [dl_deneyi.md](dl_deneyi.md))" + torch yoksa not. Metrik tablosundaki "PCA bileşeni" sütun başlığı "Bileşen (k)".

- [ ] **Step 1: Failing tests:**
  - `test_torch_yoksa_pca`: `monkeypatch.setattr("ml.similarity_ae.torch_var", lambda: False)`; küçük sentetik `mac_df` ile `_modelleri_kur(..., mac12_yontem="ae", ae_ayar={...})` hata vermez, kullanılan yöntem "pca", `caplog`'da uyarı.
  - `test_ae_ayari_kullanilir` (importorskip torch): `mac12_yontem="ae"` → mac12 grubu `bilesen == ae_ayar[grup]["k"]`.
  - `test_main_yontem_alanlarini_korur`: `_rapor_alanlari_tasi(onceki, rapor)` (yeni küçük yardımcı) `mac12_yontem`, `ae_ayar` taşır, `winner` mantığına dokunmaz.
- [ ] **Step 2:** `pytest tests/test_similarity.py -v` → FAIL.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** `pytest -q` (tüm backend) → PASS; sayıyı not et.
- [ ] **Step 5:** Commit `feat(benzerlik): mac12 gömme yöntemi seçilebilir (pca|ae), torch yoksa PCA`.

### Task 7: Gerçek veride deney, kör oylama, kapanış (kullanıcıyla)

**Files:**
- Modify: `README.md` (yeni "DL deneyi / DL experiment" kısa bölümü, TR + EN), `docs/models/dl_deneyi.md` (üretilir), `docs/models/similarity.md` (üretilir), spec'e "Uygulama notu".
- Commit: `models/dl_deneyi.json`, `models/similarity.json` (anahtar dosyası da; karar sonrası açık bilgi).

- [ ] **Step 1:** Boş RAM'e bak (`Get-CimInstance Win32_OperatingSystem | % FreePhysicalMemory`); < 1,5 GB ise kullanıcıya hangi uygulamaları kapatabileceğini sor.
- [ ] **Step 2:** Kullanıcıdan 10 oyuncu adı al (iyi tanıdığı oyuncular, Süper Lig dahil).
- [ ] **Step 3:** `python -m ml.dl_deneyi calistir --oyuncular "…"` (arka planda; süre ve grup başına ayar ilerlemesi günlükte). Sorunlu ad çıkarsa kullanıcıya sor, yeniden çalıştır.
- [ ] **Step 4:** Kendini bulma + alt mevki sayılarını kullanıcıya KÖR OY BİTENE KADAR GÖSTERME (yargısını etkilemesin); yalnız deney bitti de, kör tabloyu (HTML yolu + sohbet içi tablo) ver.
- [ ] **Step 5:** Kullanıcının oyları → `python -m ml.dl_deneyi oyla "…"`; uyarı çıkarsa kullanıcıya göster, kararı o versin (`--onayla` ya da PCA).
- [ ] **Step 6:** `python -m ml.similarity` → `core.player_similar` yeniden yazılır; 3 tanıdık oyuncuda arayüz/API listesi kararla uyumlu mu bak (`/players/{id}/similar`).
- [ ] **Step 7:** README bölümü (sonuç sayıları + karar, TR ve EN birkaç satır), spec'e uygulama notu; `pytest -q` + commit `docs: Aşama 9 DL deneyi sonucu`.
- [ ] **Step 8:** Kullanıcıyla Aşama 9 gözden geçirme ve kapanış.
