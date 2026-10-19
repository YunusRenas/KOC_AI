# Model kartı: Sakatlık yatkınlığı (6 / 12 ay risk)

`python -m ml.injury_risk`

## Ne yapar
Oyuncunun önümüzdeki 180 ve 365 gün içinde zaman kaybettiren bir sakatlık (hastalık hariç,
en az 4 gün) yaşama olasılığını tahmin eder; aynı pozisyondaki oyunculara göre yüzdelik dilim verir.

## Veri
Her 1 Temmuz anlık görüntüsü (2014–2025), sakatlık geçmişi taranmış 2,153 oyuncu.
Zamana göre bölme: eğitim ≤ 2021-07-01 (3,428 görüntü), test 2022–2025 (4,807 görüntü).
Test olay oranı (365 gün): 48.4%.

## Sonuçlar (test)
| Model | C-index | AUC (365 gün) | Brier (düşük = iyi) |
|---|---|---|---|
| Baz: yaş + son 3 yıl sakat gün (Cox) | 0.5924 | 0.6283 | 0.2392 |
| Cox (tüm özellikler) | 0.6317 | 0.682 | 0.2227 |
| LightGBM | 0.6202 | 0.6645 | 0.2361 |

Seçilen (C-index'e göre): **cox**.

## Kalibrasyon (seçilen model, test, ondalık dilimler)
| Dilim | Tahmin edilen | Gerçekleşen | n |
|---|---|---|---|
| 1 | 26.1% | 26.8% | 481 |
| 2 | 32.4% | 31.4% | 481 |
| 3 | 35.7% | 39.8% | 480 |
| 4 | 38.7% | 39.1% | 481 |
| 5 | 41.4% | 44.1% | 481 |
| 6 | 44.2% | 42.7% | 480 |
| 7 | 48.1% | 49.1% | 481 |
| 8 | 54.7% | 57.9% | 480 |
| 9 | 64.7% | 69.6% | 481 |
| 10 | 82.1% | 83.2% | 481 |

## Cox modeli: etkenlerin riske etkisi (1 standart sapma artış başına tehlike oranı)
| Özellik | Tehlike oranı | p |
|---|---|---|
| injuries_total | ×1.15 | 7.9e-08 |
| apps_365 | ×1.14 | 0.00067 |
| injuries_365 | ×1.14 | 1.9e-05 |
| days_out_3y | ×1.08 | 0.017 |
| minutes_prev_365 | ×1.07 | 0.02 |
| minutes_365 | ×1.05 | 0.22 |
| pos_midfield | ×1.04 | 0.25 |
| pos_defender | ×1.04 | 0.3 |
| games_missed_365 | ×1.03 | 0.4 |
| pos_attack | ×1.00 | 0.91 |
| days_out_365 | ×1.00 | 0.96 |
| days_since_injury | ×0.98 | 0.6 |
| injured_now | ×0.98 | 0.31 |
| age | ×0.96 | 0.15 |
| height_cm | ×0.93 | 0.007 |
| longest_injury_days | ×0.91 | 0.025 |
| pos_goalkeeper | ×0.90 | 0.001 |

## Bilinçli karar: piyasa değeri ve kulüp/lig gücü modelde yok
İlk sürümde en güçlü etken piyasa değeriydi (×1,24) ve model yıldız oyuncuları (Haaland, Saka)
en riskli %0,2'ye koyuyordu. Bu büyük ölçüde **kayıt yanlılığı**: tanınmış oyuncuların küçük
sakatlıkları Transfermarkt'a daha eksiksiz giriliyor; model sakatlanma riskini değil, sakatlığın
kayda geçme ihtimalini öğreniyordu. Bu üç özellik çıkarıldı; doğrulamada (2020–2021) bedeli
C-index 0,619 → 0,613. Maruziyet dakika ve maç sayısıyla doğrudan modelde.

## Yorumlarken dikkat
- Kalecilerin daha düşük riski (×0,88) ve yakın tarihli sakatlığın riski artırması spor bilimi
  literatürüyle uyumludur.

## Sınırlar
- **Hayatta kalan yanlılığı:** sakatlık geçmişi sadece bugün kadrolarda olan oyuncular için var;
  sakatlık yüzünden kariyeri biten oyuncular eğitimde yok → risk bir miktar düşük tahmin edilebilir.
- Antrenman yükü, GPS verisi, tıbbi kayıtlar yok; model sadece maç süresi ve sakatlık geçmişini görür.
- Alt liglerde sakatlıklar eksik kaydedilebiliyor; o oyuncularda risk düşük görünebilir.
- Eğitim verisi Kaggle'daki liglerden; diğer liglerde model öğrendiğini aktarır (belirsizlik daha yüksek).
