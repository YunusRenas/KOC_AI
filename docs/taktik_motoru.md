# Taktik motoru — kural yazma kılavuzu

Taktik motoru, rakibin (ve seçiliyse senin takımının) son maçlarından **sinyaller** hesaplar ve
**kural kitabındaki** koşulları bu sinyallerle dener. Koşulu tutan kural, rakamlı gerekçesi ve
güven notuyla öneri olur. Hiçbir dış hizmet kullanılmaz; kurallar düz metin dosyalarıdır.

Tasarım: `docs/superpowers/specs/2026-10-22-taktik-motoru-design.md`

## Dosyalar

| Dosya | İçerik |
|---|---|
| `backend/taktik/kurallar/<başlık>.yaml` | Kurallar. Dosya adı başlıktır: `savunma`, `hucum`, `duran_top`, `baski`, `son_dakikalar`, `eksikler`, `eslesmeler`, `dizilis` |
| `backend/taktik/kartlar.yaml` | Genel bilgi kartları ("4-2-3-1'de stoper ikilisi") |
| `backend/taktik/dizilis_kaliplari.yaml` | Kadroya göre diziliş önerisinin 7 diziliş kalıbı (yuvalar ve istenen özellikler) |

Dosyayı kaydetmen yeterli: motor değişikliği kendisi fark eder, API'yi yeniden başlatmak gerekmez.
Hatalı bir kural atlanır; neden atlandığı **/kurallar** sayfasında ve `GET /api/v2/tactics/rules` cevabında görünür.

## Bir kural

```yaml
- id: korner-tehdidi                 # benzersiz, küçük harf ve tire
  baslik: {tr: "Kornerlerde dikkat", en: "Corner threat"}
  taraf: rakip                       # rakip | iki_taraf ("biz." sinyali kullanıyorsa iki_taraf)
  durum: taslak                      # taslak | onayli
  yazar: yunus                       # yazan
  oncelik: 2                         # 1 çok önemli · 2 önemli · 3 bilgi
  kosul: rakip.korner_gol_payi >= 0.2 ve rakip.siniflanan_gol >= 8
  oneri:
    tr: "Kornerlerde alan + adam karışık savunma kur..."
    en: "Use a mixed zonal/man-marking setup on corners..."
  neden:
    tr: "{rakip.ad} gollerinin {rakip.korner_gol_payi:yuzde|si} kornerden geldi."
    en: "{rakip.ad} scored {rakip.korner_gol_payi:yuzde} of their goals from corners."
  dizilis_etkisi: {"3-5-2": 0.05}    # yalnız dizilis.yaml'da: o dizilişlerin puanına eklenir
```

Her metin **iki dilde** yazılmalı (tr ve en); biri eksikse kural atlanır.

## Koşul dili

- Sinyal adları: `rakip.<ad>` ya da `biz.<ad>` (aşağıdaki liste)
- Karşılaştırma: `>=  <=  >  <  ==  !=` (ya da `≥ ≤ ≠`)
- Bağlaçlar: `ve`, `veya`, `değil`, parantez — büyük/küçük harf fark etmez
- Liste: `rakip.en_cok_dizilis içinde ["4-4-2", "4-2-3-1"]`, `"Centre-Back" içinde rakip.eksik_ilk11_pozisyonlar`
- Paylar 0–1 arasıdır (0.25 = %25), dilimler 0–100 arasıdır (75 = ligin %75'lik dilimi).
- Koşuldaki bir sinyalin verisi yoksa (o ligde ayrıntılı veri yok) kural **çalışmaz**: yanlış öneri vermez,
  "veri yokluğundan çalışmayan kurallar" listesinde görünür.
- Az veriyle yanıltmamak için koşula örnek koruması ekle: `ve rakip.mac_sayisi >= 6`, `ve rakip.siniflanan_gol >= 8`.

## Metin şablonları

`{sinyal}` yazılan yere değer gelir. Biçimler: `:yuzde` (%35), `:sayi` (7), `:sira` (92. / 92nd),
`:ondalik` (1,4), `:dakika` (58. / 58'), `:ad` (iki parçalı sinyallerde oyuncu adı).
Türkçe ek gerekiyorsa `|ek` ekle: `de` (Beşiktaş'ta), `in` (Asensio'nun), `e` (Icardi'ye), `si` (%35'i, %50'si).
Örnek: `{rakip.korner_gol_payi:yuzde|si}`, `{rakip.ad|de}`.

## Güven notu

Koşuldaki her sinyalin dayandığı örnek sayısına bakılır, en zayıfı kuralın notu olur:

| örnek türü | az veri | orta | sağlam |
|---|---|---|---|
| maç | < 5 | 5–9 | ≥ 10 |
| gol, şut | < 6 | 6–14 | ≥ 15 |
| oyuncu | < 6 | 6–9 | ≥ 10 |

Eksikler ve maç modeli gibi anlık bilgiler her zaman "sağlam" sayılır.

## Sinyaller

Hepsi son 10 maçtan (API'de `last` ile değişir). `rakip.` ve `biz.` için aynıdır.

- **Genel:** `ad`, `mac_sayisi`, `puan_ort`, `gol_ort`, `yenen_ort`, `xg_ort`, `xg_yenen_ort`, `topa_sahip_olma` (%),
  `ic_saha_puan`, `deplasman_puan`, `gol_yemeden_payi`
- **Zamanlama** (15'lik dilimler 0 = 1-15 … 5 = 76-90+): `atilan_dilim_payi_0..5`, `yenen_dilim_payi_0..5`,
  `ilk15_yenen_payi`, `son15_atilan_payi`, `son15_yenen_payi`, `ilk_yari_atilan_payi`, `ilk_yari_yenen_payi`
- **Gol türleri** (yalnız FotMob ayrıntılı maçları): `korner_gol_payi`, `duran_top_gol_payi` (korner dışı),
  `kontra_gol_payi`, `penalti_gol_payi` ve `_yenen_payi` karşılıkları; `siniflanan_gol`, `siniflanan_yenen`
- **Şutlar:** `kafa_sut_payi`, `uzak_sut_payi` (ceza sahası dışı), `sut_basi_xg`, `yenen_kafa_sut_payi`, `yenen_sut_basi_xg`
- **Diziliş:** `en_cok_dizilis`, `dizilis_payi`, `dizilis_cesidi`, `dizilise_gore_puan`
- **Oyuncular:** `gol_bagimliligi` (en golcünün payı; `:ad` ile adı), `en_golcu`, `kilit_eksik` (doğru/yanlış),
  `eksik_sayisi`, `eksik_pozisyonlar`, `eksik_ilk11_pozisyonlar` (son maçların yarısından çoğunda ilk 11'de başlayanlar)
- **Disiplin / değişiklik:** `sari_ort`, `kirmizi_toplam`, `ilk_degisiklik_dk`
- **Baskı (dolaylı ölçüm):** `hucum_bolgesi_top_kazanma`, `top_kazanma`, `savunma_hareketi`, `baski_dilimi` (ligde yüzdelik)
- **Bekler:** `bek_hucum_dilimi`, `sag_bek_hucum_dilimi`, `sol_bek_hucum_dilimi` (orta + ceza sahasında topla buluşma yüzdeliği)
- **Oyun kurma:** `hat_kiran_pas_lideri` (payı; `:ad` ile adı), `orta_yuku_sag`, `orta_yuku_sol`, `uzun_top_payi`
- **Fiziksel** (yalnız Premier Lig): `kosu_mesafesi_ort`, `sprint_ort`
- **Yalnız biz:** `en_iyi_hava_topu`, `en_iyi_calimci_kanat`, `kilit_pas_lideri` (dilim; `:ad` ile adı),
  `uzun_top_isabeti_dilimi`, `kazanma_olasiligi`, `guc_farki` (Elo farkı)

Elimizde olmayanlar: pres yoğunluğu (PPDA), pas ağı, gerçek ortalama konumlar (8.7'de gelecek), Premier Lig dışında koşu verisi.

## Bilgi kartı

```yaml
- id: 4231-stoper-ikilisi
  dizilis: ["4-2-3-1"]
  konu: stoper
  anahtar: {tr: [stoper, stoper ikilisi], en: [centre-back]}   # soruda geçebilecek kelimeler
  durum: taslak
  yazar: claude
  metin: {tr: "...", en: "..."}
```

Asistan, soruda bir diziliş ("4-2-3-1") ve anahtar kelimelerden biri geçince kartı gösterir.

## Kontrol araçları (backend klasöründen)

- `python -m taktik.dagilim [--lig TUR1]`: her kural kaç takımda tetikleniyor. %80'den fazla takımda tetiklenen
  kural fazla genel, hiç tetiklenmeyen kural ölüdür; eşiklerini değiştir.
- `python -m taktik.dogrula 140 142`: motorun kullandığı sayılar rakip sayfasıyla aynı mı.
- `pytest tests/test_taktik_kitap.py`: bütün kural dosyaları hatasız yükleniyor mu, her metin doldurulabiliyor mu.
