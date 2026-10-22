# Taktik Motoru (8.4) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Asistanın ve /rakip sayfasının taktik sorularına, okunabilir bir kural kitabından gelen gerekçeli, rakamlı ve güven notlu öneriler vermesi (A: rakibe göre hazırlık, B: kadroya göre diziliş, C: bilgi kartı).

**Architecture:** `backend/taktik/` paketi: veritabanından takım verisini yükleyen `veri.py`, bu veriden adı konmuş ölçümler üreten saf `sinyaller.py`, YAML kural dosyalarını okuyup doğrulayan `kitap.py` (koşullar `kosul.py`, metinler `sablon.py`), kuralları çalıştıran `motor.py`, kadroya göre diziliş öneren `dizilis.py`. API `taktik_routes.py`; asistan `tactics` aracıyla, arayüz /rakip "Taktik" bölümü ve /kurallar sayfasıyla bağlanır.

**Tech Stack:** Python 3.12, FastAPI, pandas, scipy (`linear_sum_assignment`), PyYAML, pytest; React + TanStack Query + Tailwind, i18n `frontend/src/i18n/{tr,en}.js`.

**Spec:** `docs/superpowers/specs/2026-10-22-taktik-motoru-design.md`

## Global Constraints

- Dış hizmet yok; bütün sayılar veritabanındaki veriden, metinler kural/kart dosyalarından.
- Bütün kullanıcıya görünen metinler iki dilli (`tr`, `en`); arayüzde sabit Türkçe metin yok, `i18n/{tr,en}.js`'e iki dilde yazılır.
- Kod tanımlayıcıları ve yorumlar mevcut kod gibi Türkçe (`hesapla`, `degerlendir`, …); API alan adları İngilizce değil, spec'teki Türkçe adlar (`oneriler`, `kisa_liste`, `calismayanlar`, `hatalar`, `sinyaller`, `dizilis`).
- Kural dosyası kod olarak çalıştırılmaz: koşullar `ast` beyaz listesiyle değerlendirilir.
- Veri yoksa öneri verilmez: koşulda `None` sinyal → "veri yok" (kural çalışmaz, `calismayanlar`'da listelenir).
- Güven eşikleri (spec 3): `mac` <5 az · 5–9 orta · ≥10 sağlam; `gol`,`sut` <6 · 6–14 · ≥15; `oyuncu` <6 · 6–9 · ≥10.
- Kısa liste = ilk 5 öneri; sıralama `oncelik` (1 önce), sonra güven (sağlam > orta > az), sonra `id`.
- Zayıf yuva eşiği 0,45; pozisyon uyumu kendi 1,0 · yakın 0,6 · uzak 0,2; yuva uyumu = pozisyon × (0,6·kalite + 0,4·özellik).
- `pyyaml` `backend/requirements.txt`'e eklenir (yerelde 6.0.3 kurulu).
- Windows'ta API'yi `--reload`'suz çalıştır (yetim süreç portu tutuyor).
- Her görev sonunda `pytest -q` (backend) yeşil; arayüz görevlerinde ayrıca `npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/router.jsx src/lazyPages.jsx src/main.jsx` ve `npm run build`.

## Review Focus

1. Az maçlı ya da hiç golü olmayan takım (yeni yükselen, 3 maç, 0 gol) → paylar `None` döner (sıfıra bölme yok), kurallar "az veri"/"veri yok"; motor çökmez. → Görev 2 `test_golsuz_takimda_paylar_bos`, Görev 6 `test_mac_verisi_olmayan_rakip`.
2. Kullanıcının elle yazdığı kural: büyük harf `VE`/`VEYA`, Unicode `≥ ≤ ≠`, Türkçe `içinde` yerine `icinde` → kabul edilir; sekme/girinti hatalı YAML → o dosya atlanır, diğerleri çalışır. → Görev 1 `test_bicim_toleransi`, Görev 4 `test_bozuk_yaml_dosyasi_atlanir`.
3. Kendi takım = rakip (`vs` = rakip_id) → API 400, asistan "aynı takım" cevabı. → Görev 6 `test_ayni_takim_400`, Görev 9 `test_taktik_ayni_takim`.
4. Çok sakatı olan kadro (bir pozisyonda uygun oyuncu yok ya da 11'den az uygun oyuncu) → yuva `oyuncu: None` + zayıf yuva, çökme yok. → Görev 8 `test_eksik_kadroda_bos_yuva`.
5. Ligde başka takımın baskı verisi yok (tek takım, B/C seviye lig) → `baski_dilimi` `None`, baskı kuralları "veri yok". → Görev 3 `test_lig_dagilimi_yoksa_baski_dilimi_bos`.

---

### Görev 1: Koşul dili

**Files:**
- Create: `backend/taktik/__init__.py` (boş, tek satır docstring), `backend/taktik/kosul.py`
- Test: `backend/tests/test_taktik_kosul.py`

**Interfaces:**
- Produces: `class KosulHatasi(ValueError)`; `derle(metin: str) -> Kosul`; `Kosul.sinyaller: frozenset[str]` (koşulda geçen sinyal adları, ör. `"rakip.korner_gol_payi"`); `Kosul.degerlendir(sinyaller: dict[str, object]) -> bool | None` (sözlük değerleri ham değer — `Sinyal.deger`; eksik ad ya da `None` değer → `None`).

- [ ] **Step 1: Testleri yaz**

```python
from taktik.kosul import KosulHatasi, derle

S = {"rakip.korner_gol_payi": 0.3, "rakip.siniflanan_gol": 8, "rakip.en_cok_dizilis": "4-1-4-1", "rakip.xg_ort": None}

def test_karsilastirma_ve_baglaclar():
    assert derle("rakip.korner_gol_payi >= 0.25 ve rakip.siniflanan_gol >= 6").degerlendir(S) is True
    assert derle("rakip.korner_gol_payi > 0.5 veya değil (rakip.siniflanan_gol < 6)").degerlendir(S) is True
    assert derle('rakip.en_cok_dizilis içinde ["4-4-2", "4-1-4-1"]').degerlendir(S) is True
    assert derle("rakip.korner_gol_payi > 0.5").degerlendir(S) is False

def test_uc_degerli_mantik():
    assert derle("rakip.xg_ort > 1").degerlendir(S) is None
    assert derle("rakip.xg_ort > 1 ve rakip.siniflanan_gol > 100").degerlendir(S) is False   # yanlış ve ? = yanlış
    assert derle("rakip.xg_ort > 1 veya rakip.siniflanan_gol > 1").degerlendir(S) is True    # doğru veya ? = doğru
    assert derle("rakip.olmayan_sinyal > 1").degerlendir(S) is None

def test_sinyal_adlari():
    assert derle("rakip.a > 1 ve biz.b < 2").sinyaller == {"rakip.a", "biz.b"}

def test_bicim_toleransi():
    assert derle("rakip.korner_gol_payi ≥ 0.25 VE rakip.siniflanan_gol ≠ 0").degerlendir(S) is True
    assert derle('rakip.en_cok_dizilis icinde ["4-1-4-1"]').degerlendir(S) is True

@pytest.mark.parametrize("kotu", ["__import__('os')", "rakip.a()", "rakip.a[0] > 1", "lambda: 1", "rakip.a > 1 +", "x > 1", ""])
def test_yasak_ve_bozuk_kosullar_reddedilir(kotu):
    with pytest.raises(KosulHatasi):
        derle(kotu)
```

- [ ] **Step 2: Çalıştır, kırmızı olduğunu gör** — `cd backend; ../../.venv/Scripts/python.exe -m pytest tests/test_taktik_kosul.py -q` → ImportError.

- [ ] **Step 3: `kosul.py`'yi yaz.** Önişleme (büyük/küçük harf duyarsız, tırnak içi metne dokunmadan): `ve→and`, `veya→or`, `değil|degil→not`, `içinde|icinde→in`, `≥→>=`, `≤→<=`, `≠→!=`. `ast.parse(metin, mode="eval")`; izinli düğümler: `Expression, BoolOp, And, Or, UnaryOp, Not, Compare, Gt, GtE, Lt, LtE, Eq, NotEq, In, NotIn, Attribute, Name, Constant, List, Tuple, Load, USub`. Sinyal adı = `rakip.x` / `biz.x` biçiminde tam iki parçalı `Attribute` (`Name` tek başına ya da üç parça → hata; `Name` kökü yalnız `rakip`/`biz`). Değerlendirme kendi özyinelemeli fonksiyonuyla (Python `eval` yok); Kleene mantığı: `and` → herhangi biri False ise False, yoksa herhangi biri None ise None; `or` simetrik; `not None` → None; karşılaştırmada bir taraf None → None.

- [ ] **Step 4: Yeşil** — aynı komut → `passed`.

- [ ] **Step 5: Commit** — `git add backend/taktik backend/tests/test_taktik_kosul.py; git commit -m "STAGE8 - Tactics: safe rule condition language (three-valued logic)"`

---

### Görev 2: Sinyaller — maç verisinden (genel, zamanlama, gol türü, şut, diziliş, oyuncular, disiplin)

**Files:**
- Create: `backend/taktik/sinyaller.py`
- Test: `backend/tests/test_taktik_sinyaller.py`

**Interfaces:**
- Consumes: `opponent.analiz(...)` çıktı sözlüğü (`summary`, `formations`, `probable_xi`, `key_players`, `goal_timing`, `goal_types`, `shots`); ham `maclar`, `oyuncular`, `olaylar`, `sutlar` DataFrame'leri (`opponent_routes.mac_verisi` biçimi); `unavailable` listesi (`opponent_routes.eksikler` biçimi).
- Produces:
  - `@dataclass(frozen=True) class Sinyal: deger: object; ornek: int; tur: str; etiket: str | None = None` (`tur` ∈ `mac|gol|sut|oyuncu`)
  - `@dataclass class TakimVerisi: kulup: dict; analiz: dict | None; maclar, oyuncular, olaylar, sutlar: pd.DataFrame; eksikler: list[dict]; istatistik: dict[int, dict]; lig_baski: list[float]` (`istatistik` = player_id → `player_season_stats.stats` sözlüğü; `lig_baski` = aynı ligdeki diğer takımların baskı toplamları)
  - `mac_sinyalleri(t: TakimVerisi) -> dict[str, Sinyal]` (anahtarlar ön eksiz: `"korner_gol_payi"`)
  - `hesapla(rakip: TakimVerisi, biz: TakimVerisi | None) -> dict[str, Sinyal]` (anahtarlar `rakip.`/`biz.` önekli; Görev 3 `oyuncu_sinyalleri`ni de birleştirir)
  - `BILINEN_SINYALLER: frozenset[str]` (önekli tüm adlar; `kitap.py` doğrulaması için)

- [ ] **Step 1: Testleri yaz.** `tests/test_opponent.py`'deki `maclar()` / `kadro()` yardımcılarını içe aktararak küçük bir 4 maçlık veri kur; olaylara gol (dakika, `situation`), kart (`yellow`, `red`), şutlara `shot_type` (`Header` / ayak), `x`, `y` (FotMob şut koordinatları metre: x 0–105 kaleye doğru, y 0–68; ceza sahası içi = `x >= 88.5` ve `13.84 <= y <= 54.16` — `sinyaller.py`'de `CEZA_SAHASI = (88.5, 13.84, 54.16)` sabiti, testte de bu kullanılır) ekle; oyunculara `minute_in` (değişiklik dakikası).
  - `test_genel_sinyaller`: `mac_sayisi.deger == 4` (`tur="mac"`), `puan_ort`, `gol_ort`, `yenen_ort`, `gol_yemeden_payi` elle hesaplanan değerlerle.
  - `test_zamanlama_paylari`: `son15_yenen_payi.deger == 2/5`, `ornek == 5`, `tur == "gol"`; `atilan_dilim_payi_0..5` toplamı 1.
  - `test_gol_turu_paylari`: `korner_gol_payi` sınıflandırılmış gollere oranla; `siniflanan_gol.deger` doğru.
  - `test_sut_sinyalleri`: `kafa_sut_payi`, `uzak_sut_payi`, `sut_basi_xg` (`tur="sut"`).
  - `test_dizilis_ve_oyuncu_sinyalleri`: `en_cok_dizilis.deger == "4-4-2"`, `dizilis_cesidi`, `gol_bagimliligi.deger` + `etiket` (en golcünün adı), `eksik_pozisyonlar.deger` liste.
  - `test_disiplin_ve_degisiklik`: `sari_ort`, `kirmizi_toplam`, `ilk_degisiklik_dk` (maç başına ilk `minute_in > 0` dakikasının ortalaması).
  - `test_golsuz_takimda_paylar_bos` (Review Focus 1): hiç gol yok → `korner_gol_payi.deger is None`, `son15_atilan_payi.deger is None`; `gol_ort.deger == 0`.
  - `test_ayrintisiz_ligde_bos`: `sutlar` boş ve `source="kaggle_tm"` → şut ve gol türü sinyallerinin değeri `None`, genel sinyaller dolu.
  - `test_onekler_ve_bilinen_adlar`: `hesapla(r, None)` anahtarlarının hepsi `rakip.` ile başlar ve `BILINEN_SINYALLER` içinde; `hesapla(r, b)` `biz.` anahtarlarını da içerir.

- [ ] **Step 2: Kırmızı** — `pytest tests/test_taktik_sinyaller.py -q`.

- [ ] **Step 3: `sinyaller.py`'yi yaz.** Spec 2'deki adlar birebir (Genel, Zamanlama, Gol türleri, Şutlar, Diziliş, Oyuncular, Disiplin/değişiklik; yerleşim sinyalleri YOK — spec düzeltmesi). Pay = pay/payda, payda 0 → `None`. `dilim` sinyalleri `analiz["goal_timing"]`'den, gol türleri `analiz["goal_types"]`'dan (`siniflanan_gol = scored_classified`), şutlar ham `sutlar` + `opponent._kendi/_rakip` ile. `eksik_pozisyonlar`: `eksikler` listesindeki `sub_position` değerleri (`cevap.POZISYON` anahtarlarıyla aynı İngilizce adlar). `ad` sinyali: `Sinyal(kulup["name"], 1, "mac")`.

- [ ] **Step 4: Yeşil.**

- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: match-based signals"`

---

### Görev 3: Sinyaller — oyuncu istatistiklerinden (baskı, bek hücum katkısı, oyun kurma, fiziksel, `biz.` yüzdelikleri)

**Files:**
- Modify: `backend/taktik/sinyaller.py`
- Test: `backend/tests/test_taktik_sinyaller.py`

**Interfaces:**
- Consumes: `TakimVerisi.istatistik` (her istatistik `{value, per90, pct, pct90}`), `analiz["probable_xi"]["players"]` (`player_id`, `position` kodu, `x`, `y` — şema konumu).
- Produces: `oyuncu_sinyalleri(t: TakimVerisi, kendi_mi: bool) -> dict[str, Sinyal]`; `baski_toplami(xi: list[dict], istatistik: dict) -> float | None` (Görev 5 lig dağılımı için de kullanılır); `bek_yuvasi_mi(oyuncu: dict) -> bool`.

- [ ] **Step 1: Testleri ekle.**
  - `test_baski_gostergesi`: 11 oyuncu, `poss_won_att_3rd_team_title.per90` bilinen değerler → `hucum_bolgesi_top_kazanma.deger` toplam, `tur="oyuncu"`, `ornek` = istatistiği olan oyuncu sayısı; `lig_baski=[1.0, 2.0, 3.0]` ve takım 2.5 → `baski_dilimi.deger == pytest.approx(66.7, abs=0.1)`.
  - `test_lig_dagilimi_yoksa_baski_dilimi_bos` (Review Focus 5): `lig_baski=[]` → `baski_dilimi.deger is None`.
  - `test_bek_hucum_dilimi`: `bek_yuvasi_mi` şema konumu `|y-0.5| >= 0.3` ve `0.15 < x < 0.55` olan oyuncu için True (kaleci `x=0.1` ve kanat forveti `x=0.678` False); sağ/sol `y > 0.5` → sağ; `sag_bek_hucum_dilimi` = `crosses_succeeeded.pct90` ve `touches_opp_box.pct90` ortalaması.
  - `test_oyun_kurma`: `hat_kiran_pas_lideri.etiket` en yüksek `line_breaking_passes.per90` oyuncusu, `deger` = takım toplamındaki payı.
  - `test_fiziksel_sadece_veri_varsa`: `physical_metrics_distance_covered` yoksa `kosu_mesafesi_ort.deger is None`.
  - `test_biz_yuzdelikleri`: `kendi_mi=True` → `en_iyi_hava_topu` (`aerials_won_percent.pct90` en yüksek oyuncu; `deger`=dilim, `etiket`=ad), `en_iyi_calimci_kanat`, `uzun_top_isabeti_dilimi`, `kilit_pas_lideri`; `kendi_mi=False` → bu anahtarlar yok.

- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula** (yüzdelik: `sum(d < deger for d in dagilim) / len(dagilim) * 100`; `hesapla` artık `mac_sinyalleri | oyuncu_sinyalleri` birleştirir; `biz.kazanma_olasiligi`/`biz.guc_farki` Görev 6'da motor ekler, `BILINEN_SINYALLER`'e burada eklenir). — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: player-stat signals (pressing proxy, full-back threat, build-up)"`

---

### Görev 4: Şablon, güven notu ve kural kitabı

**Files:**
- Create: `backend/taktik/sablon.py`, `backend/taktik/kitap.py`
- Modify: `backend/requirements.txt` (`pyyaml==6.0.3`)
- Test: `backend/tests/test_taktik_kitap.py`

**Interfaces:**
- Consumes: `kosul.derle`, `sinyaller.BILINEN_SINYALLER`, `Sinyal`, `assistant.cevap.ek`, `assistant.cevap.yuzde/ondalik`.
- Produces:
  - `sablon.doldur(metin: str, sinyaller: dict[str, Sinyal], dil: str) -> str` (`{ad}`, `{ad:bicim}`, `{ad:bicim|ek}`, `{ad|ek}`; biçimler `yuzde|sayi|ondalik|dakika|ad`); `sablon.alanlar(metin) -> set[str]`; `class SablonHatasi(ValueError)`
  - `sablon.guven(sinyal_adlari, sinyaller, dil) -> {"seviye": "az"|"orta"|"saglam", "metin": str}` (Global Constraints eşikleri; metin örn. "6 gole dayanıyor, az veri" / "based on 6 goals, little data")
  - `@dataclass class Kural: id, kategori, baslik: dict, taraf, durum, yazar, oncelik: int, kosul: Kosul, oneri: dict, neden: dict, dizilis_etkisi: dict[str, float], dosya: str`
  - `@dataclass class Kart: id, dizilis: list[str], konu: str, anahtar: dict[str, list[str]], metin: dict, durum, yazar`
  - `class Kitap: kurallar: list[Kural]; kartlar: list[Kart]; hatalar: list[dict]` ; `kitap(klasor: Path = VARSAYILAN) -> Kitap` (dosyaların değişiklik zamanına bakar, değiştiyse yeniden okur; modül düzeyinde önbellek); `VARSAYILAN = Path(__file__).parent`

- [ ] **Step 1: Testleri yaz** (`tmp_path`'e örnek YAML'lar yazarak).
  - `test_sablon_bicimleri`: `{rakip.korner_gol_payi:yuzde|si}` → `"%35'i"` (0.35), `{rakip.ad|de}` → `"Beşiktaş'ta"`, `{rakip.ilk_degisiklik_dk:dakika}` → `"58."` (tr) / `"58'"` (en), `{biz.en_iyi_hava_topu:ad}` → etiket; en: `"35%"`.
  - `test_guven_en_zayif_sinyal`: `mac` 12 + `gol` 7 → `"orta"`; `gol` 4 → `"az"`, metin örnek sayısını içerir.
  - `test_gecerli_kural_yuklenir`: kategori = dosya adı (`duran_top`), `kosul.sinyaller` dolu, `hatalar == []`.
  - `test_hatali_kurallar_atlanir`: aynı `id` iki kez, bilinmeyen sinyal, `en` metni eksik, şablonda koşulda olmayan ama bilinen olmayan alan, `oncelik: 5`, `taraf: herkes` → her biri `hatalar`'da (`{dosya, id, mesaj}`), geçerli kurallar yüklenir.
  - `test_bozuk_yaml_dosyasi_atlanir` (Review Focus 2): sekmeli/bozuk YAML → o dosya `hatalar`'da, diğer dosyanın kuralları yüklü.
  - `test_kartlar_yuklenir` ve `test_dosya_degisince_yeniden_yuklenir` (`os.utime` ile zaman ileri alınır).

- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula.** `kurallar/*.yaml` = kurallar (kategori dosya adı), `kartlar.yaml` = kartlar; `dizilis_kaliplari.yaml` burada okunmaz (Görev 8). `dizilis_etkisi` yalnız `dizilis.yaml` kurallarında geçerli, başka dosyada → hata. — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: templates, confidence notes and rule book loader"`

---

### Görev 5: Veri yükleme

**Files:**
- Create: `backend/taktik/veri.py`
- Modify: `backend/opponent_routes.py` (yalnız `get_opponent` gövdesindeki kulüp/eksik/maç/ayrılan hesaplamasını `takim_analizi(cur_dict, cur, club_id, last) -> dict` yardımcısına taşı; `get_opponent` onu çağırır, cevap biçimi değişmez)
- Test: `backend/tests/test_taktik_veri.py` (`@pytest.mark.db`)

**Interfaces:**
- Consumes: `opponent_routes.kulup_bilgisi`, `eksikler`, `mac_verisi`, yeni `takim_analizi`; `sinyaller.TakimVerisi`, `sinyaller.baski_toplami`.
- Produces: `yukle(club_id: int, son: int = 10) -> TakimVerisi` (kendi bağlantısını açar/kapatır; kulüp yoksa `HTTPException(404)`); `istatistikler(cur, player_ids: list[int]) -> dict[int, dict]` (oyuncu başına en güncel sezonun en çok dakikalı `stats` satırı); `lig_baski_degerleri(cur, league_ref: str, haric_club_id: int) -> list[float]` (ligdeki her kulübün en çok dakika alan 11 oyuncusunun `baski_toplami`; değeri `None` olanlar dışarıda).

- [ ] **Step 1: Test yaz** — `test_yukle_gercek_takim`: "trabzon" araması → `yukle(kid, 5)`; `kulup["id"] == kid`, `len(maclar) <= 5`, `analiz` varsa `summary.matches <= 5`, `istatistik` anahtarları `oyuncular.player_id` alt kümesi; `test_get_opponent_cevabi_degismedi`: `/api/v2/opponent/{kid}` anahtarları önceki testteki gibi (`club`, `analysis`, `unavailable`). Bilinmeyen kulüp → 404.
- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula.** — [ ] **Step 4: Yeşil** (`pytest tests/test_taktik_veri.py tests/test_opponent.py -q`).
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: team data loader (shared with opponent analysis)"`

---

### Görev 6: Motor ve API

**Files:**
- Create: `backend/taktik/motor.py`, `backend/taktik_routes.py`
- Modify: `backend/api.py` (`app.include_router(taktik_router)` — `opponent_router` satırından sonra)
- Test: `backend/tests/test_taktik_motor.py`

**Interfaces:**
- Consumes: `veri.yukle`, `sinyaller.hesapla`, `kitap.kitap`, `sablon.doldur`, `sablon.guven`, `opponent_routes.predict_match`.
- Produces:
  - `motor.calistir(sinyaller: dict[str, Sinyal], kitap: Kitap, dil: str, biz_var: bool, kategori: str | None = None) -> dict` (saf; spec 4 çıktı biçimi: `oneriler`, `kisa_liste`, `calismayanlar`, `hatalar`, `sinyaller`; her öneri `{id, kategori, baslik, oneri, neden, guven, durum, yazar, oncelik}` — metinler `dil`de doldurulmuş)
  - `motor.oneriler(rakip_id: int, kendi_id: int | None = None, son: int = 10, dil: str = "tr", kategori: str | None = None, saha: str = "ev") -> dict` (veri yükler; `biz.kazanma_olasiligi`, `biz.guc_farki` sinyallerini `predict_match`'ten ekler; `rakip.analiz is None` → `{"oneriler": [], "kisa_liste": [], "neden": "mac_verisi_yok", ...}`; `kendi_id == rakip_id` → `ValueError("ayni_takim")`)
  - API: `GET /api/v2/tactics/{rakip_id}?vs=&last=10&lang=tr&topic=&venue=ev|dep` (`venue` spec'e ek: kazanma olasılığı için kendi takımın ev/deplasman), `GET /api/v2/tactics/rules` (`{kurallar: [{id, kategori, baslik, kosul (metin), oneri, durum, yazar, oncelik, taraf}], kartlar: [...], hatalar: [...], sayilar: {toplam, taslak, onayli}}`)

- [ ] **Step 1: Testleri yaz** (saf `calistir` için elle `Sinyal` sözlüğü + `tmp_path` kitabı).
  - `test_siralama_ve_kisa_liste`: 7 tetiklenen kural (öncelik 1/2/3, farklı güven) → `kisa_liste` 5 eleman, sıra Global Constraints kuralına göre.
  - `test_veri_yok_calismayanlarda`: koşulu `None` sinyalli kural → `calismayanlar[0]["eksik_sinyaller"]`.
  - `test_iki_taraf_kurali_biz_yokken_atlanir`: `taraf: iki_taraf` + `biz_var=False` → ne öneride ne çalışmayanlarda.
  - `test_kategori_filtresi`: `kategori="duran_top"` → yalnız o dosyanın kuralları.
  - `test_taslak_etiketi_ve_iki_dil`: `durum == "taslak"`; `dil="en"` metinleri İngilizce.
  - `test_mac_verisi_olmayan_rakip` (Review Focus 1): `analiz=None` olan `TakimVerisi` ile `oneriler` (yukle monkeypatch) → `neden == "mac_verisi_yok"`.
  - `test_ayni_takim_400` (Review Focus 3, `@pytest.mark.db`): `/api/v2/tactics/{kid}?vs={kid}` → 400; `/api/v2/tactics/rules` → 200 ve `hatalar == []`.
- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula.** — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: rule engine and API"`

---

### Görev 7: Taslak kural kitabı ve bilgi kartları

**Files:**
- Create: `backend/taktik/kurallar/{savunma,hucum,duran_top,baski,son_dakikalar,eksikler,eslesmeler,dizilis}.yaml`, `backend/taktik/kartlar.yaml`, `backend/taktik/dagilim.py`
- Test: `backend/tests/test_taktik_kitap.py` (gerçek kitap testleri eklenir)

**Interfaces:**
- Consumes: Görev 4 biçimi; Görev 2–3 sinyal adları.
- Produces: 25–30 kural (`durum: taslak`, `yazar: claude`), her kategoride en az 2; `eslesmeler.yaml` ve `dizilis.yaml` kurallarının çoğu `taraf: iki_taraf`; en az 10 bilgi kartı (4-2-3-1, 4-3-3, 4-4-2, 3-5-2, 4-1-4-1 dizilişlerinde stoper, bek, 6 numara, 10 numara, kanat, santrfor, pres konuları). `python -m taktik.dagilim [--lig TUR1]` → her kural için kaç takımda tetiklendi / çalışmadı / tetiklenmedi tablosu (`data_lake/logs/taktik_dagilim_<tarih>.csv` + konsol).

- [ ] **Step 1: Testleri ekle** — `test_gercek_kitap_sifir_hata`: `kitap().hatalar == []`; `test_gercek_kitap_kapsami`: 25 ≤ kural sayısı ≤ 30, 8 kategorinin her birinde ≥ 2 kural, ≥ 10 kart, her kart iki dilli; `test_her_sablon_doldurulabilir`: `BILINEN_SINYALLER`'in her birine tür uygun örnek `Sinyal` verilerek her kuralın `oneri`/`neden` metni iki dilde `doldur` ile hatasız üretilir.
- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Kuralları ve kartları yaz.** Her kural koşulunda örnek sayısı koruması (`rakip.mac_sayisi >= 5` ya da ilgili `siniflanan_*`) bulunur; eşikler başlangıç değeridir, Görev 11'de dağılıma göre ayarlanır. — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: Gerçek veriyle dağılım** — `cd backend; ../../.venv/Scripts/python.exe -m taktik.dagilim` (tarama bitmişse tüm ligler) → tablo; %80 üstü ve %0 kurallar not edilir (ayar Görev 11'de).
- [ ] **Step 6: Commit** — `"STAGE8 - Tactics: draft rule book (TR/EN) and trigger distribution report"`

---

### Görev 8: Kadroya göre diziliş (B)

**Files:**
- Create: `backend/taktik/dizilis.py`, `backend/taktik/dizilis_kaliplari.yaml`
- Modify: `backend/taktik_routes.py` (`GET /api/v2/tactics/lineup/{kendi_id}?vs=&lang=tr`)
- Test: `backend/tests/test_taktik_dizilis.py`

**Interfaces:**
- Consumes: `TakimVerisi` (kendi takım: aktif kadro, `eksikler`, `istatistik`), `motor.calistir` sonucu (tetiklenen `dizilis.yaml` kurallarının `dizilis_etkisi`), `kitap.Kural.dizilis_etkisi`.
- Produces:
  - `kaliplar() -> dict[str, list[dict]]` (7 diziliş; her yuva `{kod, pozisyon, x, y, ozellikler: list[str]}`)
  - `YAKIN_POZISYON: dict[str, set[str]]` (alt pozisyon → yakın alt pozisyonlar; ör. `"Right-Back": {"Right Midfield", "Centre-Back"}`)
  - `kadro_adaylari(cur, club_id) -> list[dict]` (`{player_id, name, sub_position, position, market_value_eur, stats}`; aktif, sakat/cezalı değil)
  - `yerlestir(kalip: list[dict], adaylar: list[dict]) -> dict` (`{yuvalar: [{kod, pozisyon, x, y, oyuncu: {...} | None, uyum, yedekler: [..2], zayif: bool}], puan}`)
  - `oner(adaylar, kaliplar, etkiler: dict[str, float], mevcut_dizilis: str | None, ilk: int = 3) -> dict` (`{oneriler: [{dizilis, puan, kadro_puani, kural_etkisi, yuvalar}], mevcut: {dizilis, puan} | None, not: {tr, en}}`)

- [ ] **Step 1: Testleri yaz.**
  - `test_pozisyon_uyumu`: kendi 1.0, yakın 0.6, uzak 0.2.
  - `test_yerlestirme_en_iyi_eslesme`: 4-4-2 kalıbı + 14 aday (bilinen pozisyon/kalite) → doğal pozisyondaki en kaliteli oyuncu yuvasında; her yuvada en fazla 2 yedek.
  - `test_zayif_yuva`: sağ bek yok → sağ bek yuvası `zayif is True` (uyum < 0.45).
  - `test_eksik_kadroda_bos_yuva` (Review Focus 4): 9 aday → 2 yuva `oyuncu is None`, `zayif is True`, hata yok.
  - `test_kural_etkisi_sirayi_degistirir`: eşit kadro puanında `{"3-5-2": 0.1}` → 3-5-2 ilk; `mevcut` karşılaştırması döner.
  - `test_kaliplar_gecerli`: 7 diziliş, her biri 11 yuva, 1 kaleci, `ozellikler` anahtarları sezon istatistik anahtarlarından.
- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula** (kalite: `rating.pct90`, yoksa kadro içi `market_value_eur` sırası 0–1; özellik uyumu: yuvanın `ozellikler`'indeki `pct90` ortalaması/100, veri yoksa 0.5; yerleşim `scipy.optimize.linear_sum_assignment(-uyum)`; boş yuva için aday sayısı < 11 iken sahte "boş" sütunlar uyum 0). — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: squad-based formation recommendation"`

---

### Görev 9: Asistan bağlantısı

**Files:**
- Modify: `backend/assistant/varliklar.py` (diziliş metni `formation_text` ve taktik konusu `tactic_topic` çıkarımı), `backend/assistant/asistan.py` (`karar` içinde `tactical_advice` yönlendirmesi), `backend/assistant/araclar.py` (`tactics` aracı), `backend/assistant/cevap.py` (`_taktik`)
- Test: `backend/tests/test_assistant_asistan.py`, `backend/tests/test_assistant_cevap.py`, `backend/tests/test_assistant_varliklar.py`

**Interfaces:**
- Consumes: `motor.oneriler`, `dizilis.oner` (lineup uç noktasının iç fonksiyonu `taktik_routes.dizilis_onerisi(kendi_id, rakip_id, dil)`), `kitap().kartlar`.
- Produces:
  - `Varliklar.formation_text: str | None` (regex `\b\d-\d(-\d){1,3}\b`), `Varliklar.tactic_topic: str | None` (`duran top|korner|frikik|set piece → duran_top`; `baski|pres|press → baski`; `savunma|defans|defend → savunma`; `hucum|atak|attack → hucum`; `son dakika|son bolum|late → son_dakikalar`), `Varliklar.lineup_request: bool` (`elimdeki kadro|kadromla|hangi dizilis|which formation|my squad`).
  - Araç `tactics`, girdi `TaktikGirdi(mode: Literal["opponent", "lineup", "card"], club: int | str | None, own: int | None, topic: str | None, formation: str | None, query: str | None)` → `{"ok": True, "mode", ...motor/dizilis/kart sonucu}`; `mode="card"` → `{kart: {...} | None, oneriler_kart: [ilgili 3 kart başlığı]}`.
  - `karar("tactical_advice", ...)` dönüşleri: kart → `("tactics", {"mode": "card", "formation", "topic", "query"})`; kadro → `("tactics", {"mode": "lineup", "own": my_club_id, "club": rakip|None})` ya da `(None, "own_team")`; rakip → `("tactics", {"mode": "opponent", "club": X, "own": my_club_id, "topic"})`; rakip yok → bağlamda `my_club_id` varsa `{"mode": "opponent", "club": "next", ...}` (araç sıradaki rakibi `sonraki_mac` ile bulur), yoksa `(None, "club")`.
  - `cevap.EKSIK[dil]["own_team"]` metni ("Diziliş önerisi için önce kendi takımını seç." / "Pick your own team first for a lineup suggestion.").

- [ ] **Step 1: Testleri ekle.**
  - `test_taktik_yonlendirme` (asistan): soru 14 metni (`"4-2-3-1 dizlişinde stoper ikilisi nasıl olmalı"`, kulüp yok, bağlamda `club_id=8`) → `mode == "card"` (bağlamdaki kulüp KULLANILMAZ); soru 10 (`"elimdeki kadro ile nasıl bir diziliş ile çıkmalıyım"`, `my_club_id=1`) → `mode == "lineup"`, `my_club_id` yoksa `(None, "own_team")`; soru 11 (`"Beşiktaş takımını dizlişi ... baskı şeması"`, kulüp 5) → `mode == "opponent", topic == "baski"`; soru 15 (`"rakip takıma nasıl bir duran top taktiği"`, bağlam `club_id=5`) → `topic == "duran_top"`, `club == 5`.
  - `test_taktik_ayni_takim` (Review Focus 3): araç `own == club` → `{"ok": False, "reason": "same_team"}`; `cevapla` bunu "Kendi takımına karşı öneri veremem." / en karşılığı ile söyler.
  - `test_taktik_cevabi` (cevap): elle hazırlanmış `kisa_liste` (3 öneri) → metin her önerinin başlığını, gerekçesini ve güven notunu içerir; `link == "/rakip?rakip=5#taktik"`; taslak öneride "(taslak)" / "(draft)".
  - `test_kart_cevabi`: kart varsa kart metni, yoksa "Bu konuda bilgi kartım yok" + `suggestions` 3 kart başlığı.
  - `test_varlik_taktik_alanlari` (varliklar): `formation_text`, `tactic_topic`, `lineup_request` yukarıdaki örneklerde.
- [ ] **Step 2: Kırmızı.** — [ ] **Step 3: Uygula.** — [ ] **Step 4: Yeşil.**
- [ ] **Step 5: 30 soru** — `cd backend; ../../.venv/Scripts/python.exe <scratchpad>/uctan_uca.py` → 10, 11, 14, 15 artık "henüz hazırlanıyor" demiyor; niyet doğruluğu 30/30 korunuyor.
- [ ] **Step 6: Commit** — `"STAGE8 - Assistant: tactics tool (opponent prep, lineup, knowledge cards)"`

---

### Görev 10: Arayüz — /rakip "Taktik" bölümü ve /kurallar sayfası

**Files:**
- Modify: `frontend/src/api/client.js` (`api.tactics(id, {vs, last, lang, topic, venue})`, `api.tacticsLineup(own, {vs, lang})`, `api.tacticsRules()`), `frontend/src/pages-v2/OpponentPage.jsx` (`Analiz` içine `<Taktik>` bölümü, `id="taktik"`), `frontend/src/router.jsx` + `frontend/src/lazyPages.jsx` (`kurallar` yolu), `frontend/src/layout/*` (gezinme bağlantısı — mevcut menü bileşeni), `frontend/src/i18n/tr.js`, `frontend/src/i18n/en.js` (`tactics.*`, `rules.*`, `nav.rules`)
- Create: `frontend/src/pages-v2/TaktikBolumu.jsx` (Taktik bölümü + "Bizim dizilişimiz"), `frontend/src/pages-v2/RulesPage.jsx`

**Interfaces:**
- Consumes: Görev 6 ve 8 API'leri; `useMyTeam()` (`[benim, setBenim]`), `components/pitch.jsx` `LineupPitch({players})` (oyuncu `{name, x, y}`), mevcut `ui.jsx` `Empty` ve kart bileşenleri.
- Produces: `/rakip?rakip=ID#taktik` bölümü (başlıklara göre gruplu öneriler, güven rozeti az/orta/sağlam, "taslak" etiketi, açılır "Veri yokluğundan çalışmayan kurallar" ve "Ham ölçümler"); kendi takım seçiliyse "Bizim dizilişimiz" (ilk 3 diziliş sekmesi, `LineupPitch`, zayıf yuva vurgusu, puan dökümü, veri dışı not); `/kurallar` sayfası (kategori filtreli tablo: başlık, koşul, öneri, durum, yazar; hatalar kutusu; sayılar).

- [ ] **Step 1: Uygula** (sabit metin yok; her yeni anahtar `tr.js` ve `en.js`'te).
- [ ] **Step 2: Lint ve derleme** — `cd frontend; npx eslint src/pages-v2 src/components src/layout src/lib src/api src/i18n src/router.jsx src/lazyPages.jsx src/main.jsx; npm run build` → hata yok.
- [ ] **Step 3: i18n eşitliği** — `tr.js` ve `en.js`'teki `tactics`/`rules` anahtar kümeleri aynı (küçük node betiği ya da gözle; fark yok).
- [ ] **Step 4: Gerçek veriyle tarayıcıda dene** — API (`uvicorn api:app --port 8000`, reload'suz) + `npm run dev`; Beşiktaş ve bir Balkan takımı için /rakip Taktik bölümü, kendi takım seçili/seçili değil, TR/EN, telefon genişliği; /kurallar. Ekran görüntüsü kullanıcıya.
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics UI: opponent tactics section, lineup suggestion, rule book page (TR/EN)"`

---

### Görev 11: Doğrulama, eşik ayarı ve kılavuz

**Files:**
- Create: `docs/taktik_motoru.md` (yeni kural/kart nasıl eklenir: biçim, sinyal listesi, koşul dili, şablon biçimleri, güven, `python -m taktik.dagilim`, /kurallar sayfası), `backend/taktik/dogrula.py` (`python -m taktik.dogrula KULUP_ID...` → her tetiklenen kuralın gerekçesindeki sayıları `/api/v2/opponent` değerleriyle yan yana yazdırır)
- Modify: `backend/taktik/kurallar/*.yaml` (eşik ayarları), `C:\Users\<kullanici>\.claude\plans\merhaba-en-son-ne-calm-flask.md` (8.4 durumu)

- [ ] **Step 1: Rakam doğrulaması** — `python -m taktik.dogrula` Süper Lig ×2 (Beşiktaş, Trabzonspor), bir Premier Lig takımı, bir Balkan takımı, bir B/C seviye takım → bütün sayılar eşleşiyor; uyuşmazlık varsa ilgili sinyal testine örnek eklenip düzeltilir.
- [ ] **Step 2: Dağılım ayarı** — `python -m taktik.dagilim` → takımların > %80'inde tetiklenen ve hiç tetiklenmeyen kuralların eşikleri ayarlanır; `test_gercek_kitap_sifir_hata` yeşil.
- [ ] **Step 3: Kullanıcıyla gözden geçirme** — 2–3 tanıdık takımın raporu + /kurallar birlikte okunur; her taslak kural kalsın/değiştir/sil; kullanıcının kuralları `yazar: yunus`, `durum: onayli` olarak eklenir; onaylananlar `durum: onayli`.
- [ ] **Step 4: Kılavuzu yaz**, `pytest -q` + frontend lint/build yeşil.
- [ ] **Step 5: Commit** — `"STAGE8 - Tactics: validation, tuned thresholds, rule writing guide"`; push yalnız kullanıcı "github'a gönder" deyince.
