# Taktik motoru (Aşama 8.4) — Tasarım

Tarih: 2026-10-22 · Durum: kullanıcı onayı bekliyor

## 1. Amaç ve kapsam

Asistanın taktik sorularına (bugün "taktik motoru henüz hazırlanıyor" diye cevaplanan soru 10, 11, 14, 15)
**gerekçeli, rakamlı ve veri ne kadar sağlamsa o kadar emin** öneriler vermesi. Dış hizmet yok; öneriler
kullanıcının futbol bilgisiyle büyüyen, okunabilir bir kural kitabından gelir.

Üç soru türü (kullanıcı kararı: önce A, sonra B, C yanına):

| Tür | Örnek | Girdi |
|---|---|---|
| **A — Rakibe göre hazırlık** | "Beşiktaş'a karşı nasıl baskı kurmalıyım?", "Rakibe karşı duran top planı" | Rakip (+ seçiliyse kendi takım) |
| **B — Kadroya göre diziliş** | "Elimdeki kadroyla hangi dizilişle çıkmalıyım?" | Kendi takım (+ biliniyorsa rakip) |
| **C — Genel bilgi kartı** | "4-2-3-1'de stoper ikilisi nasıl olmalı?" | Diziliş + konu, veri yok |

Kararlar:
- Kurallar şimdilik **dosyada** (YAML); uygulama içi kural formu sonra (en erken 10. aşamada hesaplarla).
- Kendi takım seçiliyse **iki tarafa bakan** kurallar da çalışır; seçili değilse yalnız rakibe bakanlar.
- Çıktı: asistanda **kısa liste** (en önemli 3–5), /rakip sayfasında **başlıklı tam rapor**; her öneride **güven notu**.
- İlk kural kitabı: Claude **taslak** (25–30 kural) çıkarır, kullanıcı kendi kurallarını yazar, birleştirilir.
- Yaklaşım: **kural dosyası + sinyaller katmanı** (her kural bir Python fonksiyonu ya da hazır kural motoru kütüphanesi reddedildi).

Kapsam dışı: canlı maç içi öneri, video, uygulama içi kural düzenleme formu, pas ağı / PPDA / takip verisi gerektiren ölçümler.

## 2. Sinyaller

Sinyal = adı konmuş, testli bir ölçüm. `Sinyal(deger, ornek, tur, etiket=None)`; veri yoksa `deger=None`.
`ornek` = dayandığı örnek sayısı, `tur` = örneğin cinsi (`mac` | `gol` | `sut` | `oyuncu`; güven notu buradan).
"Ad + dilim" gibi iki parçalı sinyallerde `deger` sayıdır (koşullarda kullanılır), `etiket` addır (şablonda `:ad`).
Varsayılan pencere son 10 maç.
Adlar `rakip.` ve `biz.` ön ekiyle; aynı ölçümler iki taraf için hesaplanır.

**Genel:** `ad`, `mac_sayisi`, `puan_ort`, `gol_ort`, `yenen_ort`, `xg_ort`, `xg_yenen_ort`, `topa_sahip_olma`,
`ic_saha_puan`, `deplasman_puan`, `gol_yemeden_payi`

**Zamanlama** (15'lik dilimler 0–5): `atilan_dilim_payi_0..5`, `yenen_dilim_payi_0..5`, kısaltmalar
`ilk15_yenen_payi`, `son15_atilan_payi`, `son15_yenen_payi`, `ilk_yari_atilan_payi`, `ilk_yari_yenen_payi`

**Gol türleri** (sınıflandırılmış gollere oranla): `korner_gol_payi`, `duran_top_gol_payi`, `kontra_gol_payi`,
`penalti_gol_payi` ve yenen karşılıkları `korner_yenen_payi`, …; `siniflanan_gol`, `siniflanan_yenen`

**Şutlar:** `kafa_sut_payi`, `uzak_sut_payi` (ceza sahası dışı), `sut_basi_xg`, `yenen_kafa_sut_payi`, `yenen_sut_basi_xg`

**Diziliş:** `en_cok_dizilis`, `dizilis_payi`, `dizilis_cesidi`, `dizilise_gore_puan` (sözlük)

**Bek hücum katkısı** (muhtemel 11'de bek yuvasındaki oyuncuların — FotMob pozisyon kodundan — 90 dk başına orta ve
rakip ceza sahasında topla buluşma yüzdelik ortalaması): `bek_hucum_dilimi`, `sag_bek_hucum_dilimi`, `sol_bek_hucum_dilimi`

> Düzeltme (2026-10-22): kadrolardaki x/y değerleri FotMob'un diziliş şemasındaki sabit yerlerdir (verinin tamamında
> 71 farklı konum), gerçek ortalama konum değildir. Bu yüzden "bek / savunma hattı yüksekliği, takım genişliği"
> sinyalleri 8.7'ye (FotMob maç sayfalarından gerçek ortalama konumlar) ertelendi.

**Baskı göstergesi** (muhtemel 11, 90 dk başına toplam; PPDA yerine dolaylı ölçüm): `hucum_bolgesi_top_kazanma`,
`top_kazanma`, `savunma_hareketi`; lig ortalamasına göre yüzdelik `baski_dilimi`

**Oyun kurma ve orta:** `hat_kiran_pas_lideri` (ad + pay), `orta_yuku_sag`, `orta_yuku_sol`, `uzun_top_payi`

**Oyuncular:** `gol_bagimliligi` (en golcünün gol payı), `en_golcu`, `kilit_eksik` (kilit oyunculardan eksik var mı),
`eksik_sayisi`, `eksik_pozisyonlar` (liste: "stoper", "sağ bek", …)

**Disiplin / değişiklik:** `sari_ort`, `kirmizi_toplam`, `ilk_degisiklik_dk`

**Fiziksel** (yalnız Premier Lig'de dolu): `kosu_mesafesi_ort`, `sprint_ort`

**Yalnız `biz.`:** oyuncu yüzdelikleri `en_iyi_hava_topu` (ad + dilim), `en_iyi_calimci_kanat`, `uzun_top_isabeti_dilimi`,
`kilit_pas_lideri`; maç modelinden `kazanma_olasiligi`, `guc_farki`

**Kapsama:** şut, gol türü, yerleşim ve baskı sinyalleri FotMob ayrıntılı ligleri (A seviyesi) dışında `None` olur.

## 3. Kural dosyası

Yer: `backend/taktik/kurallar/` — `savunma.yaml`, `hucum.yaml`, `duran_top.yaml`, `baski.yaml`, `son_dakikalar.yaml`,
`eksikler.yaml`, `eslesmeler.yaml`, `dizilis.yaml`; bilgi kartları `backend/taktik/kartlar.yaml`;
diziliş kalıpları `backend/taktik/dizilis_kaliplari.yaml`. `pyyaml` requirements'a eklenir.

```yaml
- id: korner-tehdidi                 # benzersiz
  baslik: {tr: "Kornerlerde dikkat", en: "Corner threat"}
  taraf: rakip                       # rakip | iki_taraf
  durum: taslak                      # taslak | onayli
  yazar: claude                      # claude | yunus
  oncelik: 2                         # 1 çok önemli, 2 önemli, 3 bilgi
  kosul: rakip.korner_gol_payi >= 0.25 ve rakip.siniflanan_gol >= 6
  oneri: {tr: "...", en: "..."}
  neden: {tr: "{rakip.ad} son {rakip.mac_sayisi} maçta gollerinin {rakip.korner_gol_payi:yuzde} kornerden attı.", en: "..."}
  dizilis_etkisi: {"3-5-2": +0.1}    # isteğe bağlı, yalnız dizilis.yaml'da (B'ye etki)
```

**Koşul dili:** sinyal adları, sayılar, metin ve liste sabitleri; `>= <= > < == !=`; `ve`, `veya`, `değil`, parantez;
`içinde`. Python `ast` ile ayrıştırılır ve yalnız bu düğümlere izin verilir (çağrı, alt simge, lambda vb. reddedilir).
Üç değerli mantık: koşuldaki bir sinyal `None` ise sonuç **veri yok** (kural çalışmaz, raporda listelenir).

**Kategori** = dosya adı (`duran_top.yaml` → "Duran top"); tam rapordaki başlıklar ve `topic` filtresi bundan.

**Şablon:** `{sinyal}` ya da `{sinyal:bicim}`; biçimler `yuzde` (%35), `sayi`, `ondalik`, `dakika`, `ad` (etiket).
Türkçe ek gerekiyorsa biçimden sonra `|ek` yazılır ve `assistant.cevap.ek` ile üretilir:
`{rakip.korner_gol_payi:yuzde|si}` → %35'i, `{rakip.ad|de}` → Beşiktaş'ta.

**Güven notu:** koşuldaki her sinyal için `ornek` kendi `tur` eşiğiyle derecelendirilir, en zayıfı kuralın notu olur:

| tur | az veri | orta | sağlam |
|---|---|---|---|
| mac | < 5 | 5–9 | ≥ 10 |
| gol, sut | < 6 | 6–14 | ≥ 15 |
| oyuncu | < 6 | 6–9 | ≥ 10 |

Metin iki dilli ve örnek sayısını içerir ("6 gole dayanıyor, az veri").

**Bilgi kartı:**
```yaml
- id: 4231-stoper-ikilisi
  dizilis: ["4-2-3-1"]
  konu: stoper
  anahtar: {tr: [stoper, stoper ikilisi], en: [centre-back, centre-backs]}
  metin: {tr: "...", en: "..."}
  durum: taslak
  yazar: claude
```

## 4. Bileşenler ve akış

`backend/taktik/`:
- `sinyaller.py` — `hesapla(analiz, oyuncu_istatistikleri, lig_ortalamalari) → {ad: Sinyal}`; saf, veritabanısız.
- `kosul.py` — `derle(metin) → Kosul` (hatada `KosulHatasi`), `Kosul.degerlendir(sinyaller) → True | False | None`, `Kosul.sinyaller`.
- `kitap.py` — YAML'ları okur, doğrular (id benzersiz, bilinen sinyal adları, iki dil, şablon alanları, geçerli `taraf/durum/oncelik`);
  hatalı kural atlanır ve `hatalar`a yazılır; dosya değişiklik zamanına bakarak kendini yeniden yükler.
- `motor.py` — `oneriler(rakip_id, kendi_id=None, son=10, dil="tr", baslik=None)`:
  veriyi yükler (`opponent_routes.mac_verisi` + sezon istatistikleri) → sinyaller → kurallar → tetiklenenleri
  öncelik, sonra güvene göre sıralar.
- `dizilis.py` — B (bölüm 5).

Çıktı:
```
{"oneriler": [{id, baslik, kategori, oneri, neden, guven: {seviye, metin}, durum, yazar, oncelik}],
 "kisa_liste": [... ilk 5 ...],
 "calismayanlar": [{id, baslik, eksik_sinyaller}],
 "hatalar": [{dosya, id, mesaj}],
 "sinyaller": {ad: {deger, ornek}},
 "dizilis": {...} | null}
```

API (`taktik_routes.py`):
- `GET /api/v2/tactics/{rakip_id}?vs={kendi_id}&last=10&lang=tr&topic=duran_top`
- `GET /api/v2/tactics/lineup/{kendi_id}?vs={rakip_id}&lang=tr` (B)
- `GET /api/v2/tactics/rules` — kural/kart listesi, durumları, hatalar

## 5. B — Kadroya göre diziliş

- `dizilis_kaliplari.yaml`: 4-4-2, 4-2-3-1, 4-3-3, 4-1-4-1, 3-5-2, 3-4-3, 5-3-2; her biri 11 yuva:
  `{kod, pozisyon, x, y, ozellikler: [istatistik anahtarları]}`.
- Aday oyuncular: kulübün aktif oyuncuları; FotMob eksik listesi + Transfermarkt güncel sakatlık çıkarılır.
- Uyum = `pozisyon_uyumu` (kendi 1,0 · yakın 0,6 · uzak 0,2; yakınlık tablosu kodda) × (`0,6·kalite + 0,4·ozellik_uyumu`).
  Kalite: son 365 gün reyting yüzdeliği, yoksa kadro içi piyasa değeri sırası. Özellik uyumu: yuvanın istediği
  istatistiklerde oyuncunun yüzdelik ortalaması (veri yoksa 0,5).
- Yerleşim: Macar algoritması (`scipy.optimize.linear_sum_assignment`), her yuvaya en iyi 2 yedek.
- Diziliş puanı = yuva uyumlarının ortalaması + tetiklenen `dizilis.yaml` kurallarının `dizilis_etkisi` toplamı.
- Çıktı: en iyi 3 diziliş; her birinde ilk 11, yedekler, **zayıf yuvalar** (uyum < 0,45), puanın dökümü; ayrıca
  takımın en çok kullandığı dizilişin puanı (karşılaştırma). Not: form, uyum, moral veride yok.

## 6. Asistan ve arayüz

**Asistan:** `tactical_advice` → yeni `tactics` aracı (`araclar.py`). Yönlendirme (`asistan.karar`):
1. Soruda diziliş (`\d-\d(-\d)+`) + kart konusu var, kulüp yok → **C** (kart; yoksa "bu konuda kartım yok" + öneri).
2. "elimdeki kadro / kadromla / hangi dizilişle / which formation" → **B** (`my_club_id` yoksa takım seçmesi istenir).
3. Aksi halde **A**; konu kelimesi varsa `topic` (duran top → `duran_top`, baskı/pres → `baski`, savunma, hücum,
   son dakika → `son_dakikalar`).

Rakip çözümü: sorudaki kulüp → bağlamdaki son kulüp → `my_club_id` varsa sıradaki rakip → yoksa "Hangi rakibe karşı?".
`cevap.py`: kısa liste (3–5 madde, gerekçe + güven) + "Tam raporu aç" bağlantısı (`/rakip?rakip=ID#taktik`).

**/rakip sayfası — "Taktik" bölümü** (TR/EN, `i18n/{tr,en}.js`): başlıklara göre öneriler, güven notu, taslak etiketi;
kendi takım seçiliyse "Bizim dizilişimiz" (saha bileşeni `components/pitch.jsx`, zayıf yuvalar işaretli);
açılır: "Veri yokluğundan çalışmayan kurallar", "Ham ölçümler".

**/kurallar sayfası** (salt okuma): bütün kurallar ve kartlar Türkçe/İngilizce; koşul, öneri, durum, yazar, hatalar.

## 7. Hata durumları

- YAML okunamıyor → o dosyanın kuralları yok sayılır, `hatalar`da görünür; motor diğer dosyalarla çalışır.
- Rakibin maç verisi yok → `{"oneriler": [], "neden": "mac_verisi_yok"}`; asistan bunu açıkça söyler.
- Sinyal hesaplamasında beklenmeyen hata → o sinyal `None` (log'a yazılır), ilgili kurallar "veri yok".
- Kural tetiklenmedi → "Belirgin bir örüntü bulamadım" + çalışmayan kural sayısı.

## 8. Testler ve doğrulama

Otomatik (CI): sinyal değerleri ve örnek sayıları (elle hazırlanmış maç verisi; veri yok → `None`); koşul dili
(bağlaçlar, `içinde`, üç değerli mantık, yasak yapıların reddi); **bütün YAML'lar sıfır hatayla yüklenir** ve her
şablon örnek sinyallerle doldurulabilir; motor sıralama/kısa liste/güven/taslak, `iki_taraf` atlama; B yerleşim,
sakat dışlama, zayıf yuva, kural etkisi; asistan yönlendirmesi (soru 10, 11, 14, 15).

Gerçek veri:
1. 5–6 takım (Süper Lig ×2, Premier Lig, Balkan) raporundaki her rakam /rakip sayfasıyla aynı.
2. Bütün takımlarda kural tetiklenme sıklığı: > %80 (fazla genel) ve %0 (ölü) kuralların eşikleri ayarlanır.
3. Kullanıcıyla 2–3 tanıdık takımın raporu okunur; taslak kurallar kalsın/değiştir/sil, kullanıcı kuralları eklenir.
4. 30 soru yeniden: 10, 11, 14, 15 gerçek taktik cevap verir.

**Bitti tanımı:** testler yerelde ve CI'da geçer; taslak birlikte gözden geçirildi; kullanıcı kuralları kitapta;
`docs/taktik_motoru.md` (kural ekleme kılavuzu) yazıldı; arayüzde gerçek veriyle denendi.
