# Model kartı: Sakatlık yatkınlığı (6 / 12 ay risk)

`python -m ml.injury_risk`

## Ne yapar
Oyuncunun önümüzdeki 180 ve 365 gün içinde zaman kaybettiren bir sakatlık (hastalık hariç,
en az 4 gün) yaşama olasılığını tahmin eder; aynı pozisyondaki oyunculara göre yüzdelik dilim verir.

## Veri
Her 1 Temmuz anlık görüntüsü (2014–2025), sakatlık geçmişi taranmış 1,645 oyuncu.
Zamana göre bölme: eğitim ≤ 2021-07-01 (2,733 görüntü), test 2022–2025 (3,820 görüntü).
Test olay oranı (365 gün): 60.9%.

## Sonuçlar (test)
| Model | C-index | AUC (365 gün) | Brier (düşük = iyi) |
|---|---|---|---|
| Baz: yaş + son 3 yıl sakat gün (Cox) | 0.5322 | 0.5471 | 0.2385 |
| Cox (tüm özellikler) | 0.5908 | 0.6384 | 0.2252 |
| LightGBM | 0.5847 | 0.6251 | 0.2373 |

Seçilen (C-index'e göre): **cox**.

## Kalibrasyon (seçilen model, test, ondalık dilimler)
| Dilim | Tahmin edilen | Gerçekleşen | n |
|---|---|---|---|
| 1 | 35.5% | 36.6% | 382 |
| 2 | 44.3% | 47.9% | 382 |
| 3 | 49.9% | 55.2% | 382 |
| 4 | 53.6% | 58.1% | 382 |
| 5 | 56.7% | 62.3% | 382 |
| 6 | 59.9% | 63.1% | 382 |
| 7 | 63.7% | 65.4% | 382 |
| 8 | 67.8% | 64.7% | 382 |
| 9 | 73.5% | 75.7% | 382 |
| 10 | 83.5% | 79.6% | 382 |

## Cox modeli: etkenlerin riske etkisi (1 standart sapma artış başına tehlike oranı)
| Özellik | Tehlike oranı | p |
|---|---|---|
| apps_365 | ×1.16 | 0.00032 |
| minutes_prev_365 | ×1.10 | 0.0014 |
| injuries_total | ×1.09 | 0.0042 |
| injuries_365 | ×1.08 | 0.017 |
| pos_defender | ×1.07 | 0.092 |
| games_missed_365 | ×1.03 | 0.44 |
| pos_midfield | ×1.02 | 0.55 |
| age | ×1.02 | 0.49 |
| minutes_365 | ×1.02 | 0.64 |
| pos_attack | ×1.02 | 0.65 |
| longest_injury_days | ×1.00 | 0.98 |
| days_out_3y | ×0.99 | 0.83 |
| days_out_365 | ×0.98 | 0.63 |
| height_cm | ×0.97 | 0.27 |
| injured_now | ×0.97 | 0.24 |
| days_since_injury | ×0.90 | 0.0099 |
| pos_goalkeeper | ×0.87 | 3.2e-05 |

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
