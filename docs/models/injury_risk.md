# Model kartı: Sakatlık yatkınlığı (6 / 12 ay risk)

`python -m ml.injury_risk`

## Ne yapar
Oyuncunun önümüzdeki 180 ve 365 gün içinde zaman kaybettiren bir sakatlık (hastalık hariç,
en az 4 gün) yaşama olasılığını tahmin eder; aynı pozisyondaki oyunculara göre yüzdelik dilim verir.

## Veri
Her 1 Temmuz anlık görüntüsü (2014–2025), sakatlık geçmişi taranmış 14,080 oyuncu.
Zamana göre bölme: eğitim ≤ 2021-07-01 (9,524 görüntü), test 2022–2025 (11,258 görüntü).
Test olay oranı (365 gün): 54.9%.

## Sonuçlar (test)
| Model | C-index | AUC (365 gün) | Brier (düşük = iyi) |
|---|---|---|---|
| Baz: yaş + son 3 yıl sakat gün (Cox) | 0.578 | 0.613 | 0.2404 |
| Cox (tüm özellikler) | 0.639 | 0.7006 | 0.2187 |
| LightGBM | 0.6319 | 0.6919 | 0.2222 |

Seçilen (C-index'e göre): **cox**.

## Kalibrasyon (seçilen model, test, ondalık dilimler)
| Dilim | Tahmin edilen | Gerçekleşen | n |
|---|---|---|---|
| 1 | 28.6% | 27.1% | 1126 |
| 2 | 34.6% | 35.4% | 1126 |
| 3 | 39.7% | 42.5% | 1126 |
| 4 | 44.4% | 46.0% | 1125 |
| 5 | 48.8% | 51.4% | 1126 |
| 6 | 53.5% | 57.0% | 1126 |
| 7 | 58.6% | 60.6% | 1125 |
| 8 | 64.7% | 69.4% | 1126 |
| 9 | 72.5% | 76.7% | 1126 |
| 10 | 86.3% | 83.3% | 1126 |

## Cox modeli: etkenlerin riske etkisi (1 standart sapma artış başına tehlike oranı)
| Özellik | Tehlike oranı | p |
|---|---|---|
| injuries_total | ×1.17 | 9.7e-25 |
| apps_365 | ×1.15 | 5.1e-10 |
| injuries_365 | ×1.14 | 1.2e-15 |
| days_out_3y | ×1.09 | 4.7e-06 |
| minutes_prev_365 | ×1.07 | 1.5e-05 |
| minutes_365 | ×1.06 | 0.0085 |
| pos_defender | ×1.04 | 0.079 |
| games_missed_365 | ×1.03 | 0.16 |
| pos_attack | ×1.03 | 0.18 |
| pos_midfield | ×0.99 | 0.74 |
| days_out_365 | ×0.99 | 0.68 |
| injured_now | ×0.99 | 0.31 |
| height_cm | ×0.98 | 0.11 |
| age | ×0.96 | 0.0092 |
| longest_injury_days | ×0.95 | 0.0065 |
| days_since_injury | ×0.93 | 0.00059 |
| pos_goalkeeper | ×0.92 | 2.6e-06 |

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
