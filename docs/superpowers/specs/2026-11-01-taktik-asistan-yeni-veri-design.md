# Taktik motoru ve asistan yeni maç verisini kullansın (Aşama 8.7c) — Tasarım

Tarih: 2026-11-01 · Durum: uygulandı (2026-11-02, kullanıcı kabulü; 8.7c kapandı)

## 1. Amaç ve kapsam

Aşama 8.7'nin üçüncü parçası. 8.7a (maç başı istatistik, yüzdelik, ısı haritası) ve 8.7b (rakibin gerçek ortalama
dizilişi, oynadığı bölgeler, kilit pasörler, zayıf halkalar) verisi şu an yalnız sayfalarda görünüyor. Koçun asıl
kullandığı iki yer — **taktik önerileri** ve **asistan** — bu veriden habersiz. 8.7c ikisini yeni veriye bağlar.

Kullanıcı kararları (2026-11-01):
- Kapsam **C**: taktik motoru + asistan birlikte (asistanın taktik aracı motoru çağırdığı için yeni kartlar asistanda
  kendiliğinden görünür).
- Yeni kural aileleri: **kanat ve bek ileri çıkışı**, **oyun yüksekliği (blok)**, **oyun kurucuyu kapat**.
  "Zayıf halkaya yüklen" kural ailesi **alınmadı** (zayıf halkalar rakip sayfasında ve asistanda bilgi olarak kalır).
- Asistan soru türleri (dördü de): **rakip nasıl oynuyor**, **rakibin zayıf halkası**, **oyuncunun maç formu**,
  **oyuncu sahada nerede**.
- Yaklaşım **1**: istek anında tek ortak hesap (8.7b ile aynı). Gece hesaplanan takım profili tablosu (göç + günlük
  iş, "son N maç" seçimine uymaz) ve işi iki spec'e bölmek reddedildi.
- Asistanda **yeni niyet yok**; mevcut `team_analysis` ve `player_stats` niyetlerine **konu** seçimi eklenir
  (bu soruların bir kısmı zaten bu niyetlere öğretilmiş; yeni niyet modeli karıştırır).
- Yeni kurallar önceki karar gibi **taslak** etiketiyle gelir; kullanıcı uygulamayı kullandıkça gözden geçirir.

Kapsam dışı: zayıf halka kuralları; asistanın bölge ızgarası çizmesi; iki oyuncunun maç profili karşılaştırması
(8.7d); lig ortalamasına göre bölge kıyası; kendi takımımız için yeni oyun yapısı kuralları (sinyaller iki taraf için
hesaplanır ama bu parçada kurallar yalnız rakibe bakar).

## 2. Veri kapsamı

Hesap 8.7b'nin `/api/v2/opponent/{id}/play` cevabıyla aynıdır (bkz. 2026-10-31-rakip-oyun-yapisi-design.md):
- Dokunuş (ısı haritası): büyük 5, 5 ikinci lig, TUR1, GRE1, BRA1, ARG1, COL1. **Yok:** TUR2, SRB1, CRO1, ROU1,
  CHI1, ECU1, PAR1 ve maç istatistiği olmayan ligler → kanat, blok ve bek sinyalleri boş.
- Maç istatistiği: URU1, BUL1 ve küçük Balkan ligleri dışında her yerde → oyun kurucu sinyali TUR2'de de çalışır.

## 3. Mimari

```
opponent_play.py            (saf hesaplar — değişmez, yalnız yardımcı eklenir)
opponent_play_veri.py  NEW  oyun_verisi(conn, club_id, son) — DB okuma + opponent_play çağrısı + adlar
   ├─ opponent_routes.py    /opponent/{id}/play bunu çağırır (davranış aynı)
   ├─ taktik/veri.py        yukle(club_id, son) → TakimVerisi.oyun
   └─ assistant/araclar.py  opponent_play aracı
```

- `oyun_verisi` bugün `opponent_routes.py` içinde; aynı imzayla yeni modüle taşınır, 8.7b'nin ad düzeltmesi
  (`adlari_uygula`) dahil. Rota yalnız onu çağırır.
- Taktik motoru oyun yapısını sayfadaki **"son N maç"** seçimiyle aynı maçlardan hesaplar (`yukle(club_id, son)`).
  Ölçülen maliyet: istek başına 0,2–0,35 sn.
- Oyun yapısı hesabı hata verirse (beklenmeyen veri) motor uyarı loglar, `TakimVerisi.oyun = None` olur; eski sinyaller
  ve kurallar çalışmaya devam eder, yeni kurallar "veri yok" sayılır.

## 4. Taktik motoru

### 4.1 Yeni sinyaller (`taktik/sinyaller.py`, `oyun_sinyalleri(t)`)

Rakip ve kendi takım için hesaplanır (`rakip.<ad>`, `biz.<ad>`). Kaynak `TakimVerisi.oyun` (8.7b cevabı).

| Sinyal | Değer | Kaynak | Örnek (güven) |
|---|---|---|---|
| `sol_kanat_payi`, `orta_payi`, `sag_kanat_payi` | 0–1 | `zones.lanes` (saha 3 eşit şerit, y=0 sol) | `based_on.touches`, tür `mac` |
| `hucum_ucte_bir_payi`, `kendi_ucte_bir_payi` | 0–1 | `zones.thirds` (final / own) | `based_on.touches`, tür `mac` |
| `sol_bek_ileri_m`, `sag_bek_ileri_m` | metre | `average_shape`: bek yuvasındaki oyuncunun `real.x − paper.x` | `based_on.touches`, tür `mac` |
| `oyun_kurucu_pas_payi` (+ etiket = ad) | 0–1 | `playmakers[0].pass_share` / 100 | `based_on.stats`, tür `mac` |
| `oyun_kurucu_pozisyon` | 90 dk başına | `playmakers[0].chances_created` | `based_on.stats`, tür `mac` |

- Bek yuvası: muhtemel 11'deki mevki kodu bek olan oyuncu (mevcut `bek_yuvasi_mi`); sol/sağ ayrımı kâğıttaki y'ye göre
  (y < 34 sol). Bir tarafta bek yoksa (3'lü savunma) o sinyal boş.
- Dokunuş yoksa (`coverage.touches = false`) dokunuşa dayalı sinyaller `None`; istatistik yoksa oyun kurucu sinyalleri
  `None`.

### 4.2 Yeni kurallar (`taktik/kurallar/oyun_yapisi.yaml`, hepsi `durum: taslak`, `yazar: claude`, TR + EN)

| id | Koşul (eşikler §4.4'te kalibre edilir) | Öneri (özet) |
|---|---|---|
| `rakip-sol-kanat-agirlikli` | `rakip.sol_kanat_payi >= E1 ve rakip.mac_sayisi >= 5` | Rakip sol kanattan yükleniyor: sağ bekine yardım, sağ kanat oyuncun savunmaya dönsün, sağ stoper dışarı kaysın. |
| `rakip-sag-kanat-agirlikli` | ayna (`sag_kanat_payi`) | ayna (sol tarafımız) |
| `rakip-sol-bek-ileride` | `rakip.sol_bek_ileri_m >= E2 ve rakip.mac_sayisi >= 5` | Rakibin sol beki {m} m önde: topu kazanınca sağ kanattan bek arkasına koşu, dikine pas. **bastirir:** `sol-bek-arkasi` |
| `rakip-sag-bek-ileride` | ayna | ayna. **bastirir:** `sag-bek-arkasi` |
| `rakip-onde-oynuyor` | `rakip.hucum_ucte_bir_payi >= E3 ve rakip.mac_sayisi >= 5` | Rakip önde oynuyor: savunma arkasına uzun top, hızlı forvetle derinlik koşusu; ilk presi kırınca boşluk var. |
| `rakip-derin-blok` | `rakip.kendi_ucte_bir_payi >= E4 ve rakip.mac_sayisi >= 5` | Rakip derin blokta: sabırlı top dolaştır, kanatları genişlet, ceza sahası dışından şut, duran topları değerlendir. |
| `oyun-kurucuyu-kapat` | `rakip.oyun_kurucu_pas_payi >= E5 ve rakip.mac_sayisi >= 5` | Oyunu {ad} kuruyor (pasların {pay}'i): 10 numaran ya da öndeki 6 numaran onu kapatsın, pas açısını kes. |

`neden` metinleri sayıyı gösterir (ör. "Son 10 maçta dokunuşlarının %46'sı sol kanatta.").

### 4.3 `bastirir` (motor)

Kural dosyasında isteğe bağlı alan: `bastirir: [kural-id, ...]`. Motor tetiklenen kuralları topladıktan sonra, tetiklenmiş
bir kuralın `bastirir` listesindeki kuralları sonuçtan çıkarır (çıkarılan kural "tetiklenmedi" sayılmaz; sayfadaki
"veri yokluğundan çalışmayan kurallar" listesine de girmez). Kitap yüklenirken (`taktik.kitap`):
bilinmeyen id ve kendini bastırma hata.

Gerekçe: mevcut `sol-bek-arkasi` / `sag-bek-arkasi` bekin orta + ceza sahası yüzdeliğine, yeni kurallar bekin gerçek
konumuna bakıyor; ikisi birden tetiklenirse aynı öneri iki kart olur. Konuma dayanan daha güçlü kanıt kalır.

### 4.4 Eşik kalibrasyonu

Eşikler elle seçilmez: `python -m taktik.dagilim` 29 ligdeki tüm takımlar için yeni sinyallerin dağılımını çıkarır;
her kural takımların yaklaşık **%10–30'unda** tetiklenecek şekilde E1–E5 seçilir (önceki kurallarla aynı yöntem).
Çıkan eşikler ve tetiklenme oranları kullanıcıya gösterilir, onaydan sonra YAML'a yazılır.

**Kalibrasyon sonucu ve kullanıcı kararı (2026-11-01, 440 takım):** kanat ve üçte bir payları takımlar arasında çok dar
aralıkta (kanat medyanı %35, %80'i %37'nin altında) — mutlak pay eşiği futbol açısından anlamsız. Bu yüzden iki sinyal
eklendi ve kurallar farka bakar: `kanat_farki` = sol − sağ kanat payı, `blok_farki` = hücum − kendi üçte bir payı.
Oyun kurucu tanımı da değişti: kilit pasörler arasında **takım paslarından en büyük payı alan** oyuncu (pozisyon
üretiminde ilk sıradaki değil; aksi hâlde kanat/forvet çıkıyordu). Eşikler: kanat farkı ±0,04; bek ileri ≥ 20 m;
önde oynuyor blok farkı ≥ 0,01; derin blok blok farkı ≤ −0,10; oyun kurucu pas payı ≥ 0,12 (yeni tanımla ölçüldü;
0,09 takımların %70'inde tetikleniyordu). Kullanıcının onayladığı sezonluk `oyun-kurucuyu-baskila` kuralı aynı öneriyi
verdiği için `bastirir: [oyun-kurucuyu-kapat]` ile öncelikli: yeni kural yalnız o tetiklenmeyince görünür.

## 5. Asistan

### 5.1 Yeni araçlar (`assistant/araclar.py`)

| Araç | Girdi | Ne döner |
|---|---|---|
| `opponent_play` | `club`, `last` (vars. 10) | `oyun_verisi` cevabı (diziliş, bölgeler, kilit pasörler, zayıf halkalar, kapsam) |
| `player_match_profile` | `player` | `/api/v2/players/{id}/match-profile` cevabı + ısı haritası özeti (§5.3) + son 5 maç satırı (`core.match_player_stats`: tarih, lig, dakika, reyting, gol, asist, xG) |

### 5.2 Konu seçimi (yeni niyet yok)

`assistant/asistan.py` niyet modelinin kararından sonra sorunun normalize edilmiş metnine bakar (taktik kartlarındaki
`_kart_konusu` ile aynı yöntem; TR + EN anahtar kelime listeleri, ASCII'ye indirilmiş):

**`team_analysis`**
| Konu | Anahtarlar (örnek) | Araç / cevap |
|---|---|---|
| `kanat` | kanat, kanattan, taraf, sol/sağ taraf · wing, flank, side | `opponent_play` → kanat payları + ağırlıklı kanat |
| `blok` | önde, yüksek, derin, blok, geride, baskı yap · high line, deep, block, press high | `opponent_play` → üçte bir payları |
| `oyun_kurucu` | oyunu kim kuruyor, oyun kurucu, pasör, pasları kim · playmaker, who creates, build-up | `opponent_play` → kilit pasörler |
| `zayif_halka` | zayıf halka, zayıf nokta, yüklen, açık veren · weak link, weak spot, target | `opponent_play` → zayıf halkalar |
| (yok) | — | mevcut `team_analysis` cevabı + **kısa oyun yapısı özeti** (diziliş, ağırlıklı kanat, blok, oyun kurucu) |

**`player_stats`**
| Konu | Anahtarlar (örnek) | Araç / cevap |
|---|---|---|
| `form` | son N maç, son maçlarda, formu · last N games, recent form | `player_match_profile` → son 5 maç: dakika, reyting, 90 dk temel değerler |
| `yuzdelik` | 90 dakikada, 90 dk, liginde kaçıncı, yüzdelik, ligine göre · per 90, percentile, compared to league | `player_match_profile` → istenen istatistik (yoksa öne çıkanlar) 90 dk + yüzdelik |
| `saha` | sahanın neresinde, hangi bölgede, hangi kanatta, ısı haritası · where on the pitch, heatmap, which side | `player_match_profile` → ısı haritası özeti + profil bağlantısı |
| (yok) | — | mevcut `player_stats` cevabı (sezon istatistikleri) |

- "{O} nerede oynuyor" eskisi gibi `player_profile` (kulüp) kalır; `saha` konusu yalnız "sahanın/bölge/kanat/ısı
  haritası" ifadeleriyle seçilir.
- Bir soruda birden çok konu kelimesi varsa tablo sırasındaki ilk konu seçilir.
- Panel bağlamı (açık sayfadaki kulüp/oyuncu) adsız sorularda mevcut kuralla kullanılır ("hangi kanattan oynuyor?"
  /rakip sayfasında → o rakip).

### 5.3 Isı haritası özeti (saf fonksiyon)

Oyuncunun bu sezon ısı haritası ızgarasından (21 × 14, `player_match_profile.heat_season`) kanat payları (3 eşit şerit)
ve üçte bir payları hesaplanır; cevap: "Sağ kanat ağırlıklı (%55); dokunuşlarının %40'ı hücum üçte birinde."
Sezon ızgarası yoksa son 5 maç ızgarası; ikisi de yoksa "Bu ligde FotMob ısı haritası yayınlamıyor." notu.

### 5.4 Cevap metinleri (`assistant/cevap.py`)

TR + EN; Türkçe ekler mevcut `ek()` ile ("Elitim'in", "Lincoln'ün"). Veri yoksa açık not: dokunuş yok → "Bu ligde
ısı haritası verisi yok"; maç istatistiği yok → "Bu ligde maç başı istatistik yok"; profil eşiğin altında (450 dk) →
"Yüzdelik için en az 450 dakika gerekiyor (şu an X dk)".

### 5.5 Niyet modeli

`assistant/veri_uret.py`'de `team_analysis` ve `player_stats` niyetlerine yeni TR + EN şablonlar (her konu için ≥ 6),
model yeniden eğitilir (`python -m assistant.niyet`). Kabul:
- Geliştirme seti (`docs/asistan_sinav_sorulari.txt`, 30 soru): **30/30** kalır.
- Test macro-F1 **≥ 0,80** (şu an 0,811).
- Yeni konu örnekleri (bu tasarıma ait ~12 soru, testte sabit): hepsinde doğru niyet + doğru konu.
Eski model yedeği eğitimden önce alınır; ölçüt tutmazsa eski model geri konur ve şablonlar gözden geçirilir.

## 6. Hata durumları

- Isı haritası / istatistik olmayan lig: ilgili sinyal `None` → kural "veri yok"; asistan açık not yazar.
- Az maç: kurallarda `mac_sayisi >= 5`; güven notu dayanılan maç sayısından.
- `oyun_verisi` hata: motor eski sinyallerle sürer (§3); asistan aracı `{"ok": false, "reason": "error"}` döner, cevap
  "Oyun yapısı şu an hesaplanamadı".
- Kulüp/oyuncu bulunamadı: mevcut asistan davranışı ("X adında oyuncu bulamadım").

## 7. Test

- Saf (TDD): `oyun_sinyalleri` (kanat/üçte bir/bek/oyun kurucu, eksik veri, 3'lü savunma), `bastirir` (bastırma,
  bilinmeyen id hatası, kendini bastırma hatası), ısı haritası özeti, konu seçimi (TR/EN, öncelik sırası,
  `player_profile` ile karışmama), yeni cevap metinleri (TR ekleri, veri yok notları).
- Kural kitabı: `taktik.kitap` yükleyicisi yeni dosyayı da doğrular (tanımsız sinyal, eksik çeviri, şablon alanları,
  `bastirir`); yeni başlık `oyun_yapisi` arayüzde sekme olur ("Oyun yapısı" / "Playing style").
- DB: `/opponent/{id}/play` taşımadan sonra aynı cevap (mevcut rota testleri); `yukle()` `oyun` alanını doldurur.
- Asistan: yeni ~12 soru (`tests/` sabit liste) + 30 soruluk geliştirme seti.

## 8. Kabul (gerçek veri, kullanıcıyla)

1. Eşik kalibrasyonu tablosu kullanıcıya gösterilir, onaylanır.
2. /rakip Taktik bölümü: Trabzonspor, Bursaspor (dokunuş yok → yalnız oyun kurucu kuralı), Arsenal ve kalibrasyonda
   derin blok çıkan bir takım; TR/EN, masaüstü + mobil.
3. Asistan panelinde yeni ~12 soru; cevaplar futbol bilgisine uyuyor mu.

## 9. İş sırası (plan görevlere böler)

1. `oyun_verisi`'ni `opponent_play_veri.py`'ye taşı (davranış aynı).
2. `TakimVerisi.oyun` + `oyun_sinyalleri` + motorda `bastirir`.
3. `oyun_yapisi.yaml` + `taktik.dagilim` ile kalibrasyon (eşikler kullanıcıya).
4. Asistan araçları (`opponent_play`, `player_match_profile`) + ısı haritası özeti.
5. Konu seçimi + TR/EN cevap metinleri.
6. Yeni şablonlar + niyet modelini yeniden eğitme + ölçütler.
7. Gerçek veriyle kabul.

Dal: `taktik-asistan-8-7c` (main 13d5e71'den). Push kullanıcı "github'a gönder" deyince.
