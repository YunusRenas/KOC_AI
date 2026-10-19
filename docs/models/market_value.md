# Model kartı: Adil piyasa değeri

`python -m ml.market_value`

## Ne yapar
Oyuncunun profiline (yaş, pozisyon, oynama süresi, üretim, lig ve kulüp gücü) göre "olması
gereken" piyasa değerini tahmin eder. Adil değer / piyasa değeri > 1 → değerinin altında.

## Bilinçli dışarıda bırakılanlar
- **Geçmiş değerler ve transfer bedeli:** model "geçen yılki değer" demeye başlar, ucuz/pahalı
  oyuncuyu yakalayamaz.
- **Sakatlık geçmişi:** sadece bugünkü kadrolar için toplandı → geçmiş verilerde yanlı.
- **Sözleşme süresi:** geçmişi yok → gelecekten sızma.

## Veri ve bölme
Her 1 Temmuz anlık görüntüsü (Kaggle ligleri), değeri ≥ 25,000 € ve son yılda maç oynamış oyuncular.
Eğitim 2014–2021 (53,235), test 2022–2025 (27,404).

## Sonuçlar (test)
| | LightGBM | Baz: pozisyon × yaş × lig ortancası |
|---|---|---|
| Ortalama log10 hata | **0.2759** | 0.4351 |
| Ortalama kat hata | **×1.887** | ×2.724 |
| Ortanca mutlak % hata | **%47.4** | %66.7 |
| ±%50 içinde | **40.8%** | 25.8% |

## Özellik önemi (kazanç)
| Özellik | Pay |
|---|---|
| league_elo | 26.0% |
| club_elo | 24.7% |
| apps_365 | 15.6% |
| minutes_365 | 8.4% |
| age | 7.8% |
| minutes_prev_365 | 5.7% |
| days_since_transfer | 3.6% |
| ga_p90 | 1.9% |
| ga_p90_prev | 1.8% |
| days_since_match | 1.8% |
| sub_position | 0.8% |
| height_cm | 0.5% |
| goals_p90 | 0.5% |
| cards_p90 | 0.3% |
| transfers_3y | 0.2% |
| assists_p90 | 0.2% |
| foot | 0.1% |
| position | 0.1% |

## Güven seviyesi (bugünkü tahminler)
- **high:** lig ve kulüp Elo'su var, son yılda 900+ dk, aynı ligde oynuyor
- **medium:** kulüp Elo'su var, 450+ dk (lig Elo'su eksik ya da yeni transfer)
- **low:** kulüp Elo'su yok → model eksik kulüp gücünü "zayıf kulüp" sanar, tahmin güvenilmez
450 dakikadan az oynamış ya da ligi maç verisiyle kapsanmayan oyuncuya tahmin üretilmez.

## Bilinen etki: Süper Lig
Süper Lig oyuncuları yüksek güvenli tahminlerde sistematik olarak "piyasa değerinin altında adil
değer" alıyor. Elo, Süper Lig'i transfer tabanlı yöntemden daha düşük değerlendiriyor
(bkz. league_coefficient.md); lig gücü iki yöntemle birleştirildiğinde bu etki yeniden ölçülecek.

## Sınırlar
- Eğitim verisi Kaggle'daki liglerden; diğer ligler (2. ligler, küçük Balkan ligleri) için model
  öğrendiğini aktarır, hata daha büyük olabilir.
- Piyasa değeri Transfermarkt topluluk tahminidir, gerçek transfer bedeli değil.
- Pozisyona özel ileri istatistikler (xG, pas, ikili) sadece güncel sezon için var; geçmişte
  olmadığı için bu modelde kullanılamıyor.

Bugün puanlanan oyuncu: 4,167.
