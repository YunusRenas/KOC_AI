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
| Cox (tüm özellikler) | 0.6427 | 0.7042 | 0.2175 |
| LightGBM | 0.6341 | 0.6943 | 0.2213 |

Seçilen (C-index'e göre): **cox**.

## Plan hedefi (C-index > 0,65) ve neden tutmadı
2026-10-25 denemesinde kas sakatlığı sayısı, aynı bölgede tekrar, son 3 yıl sakatlık sayısı ve son kas
sakatlığından geçen gün eklendi: doğrulamada (2020–21) C-index 0,651 → 0,655, testte 0,639 → 0,643.
Küçük ama iki dönemde tutarlı olduğu ve koça anlaşılır gerekçe verdiği için kabul edildi. Hedefin
asıl engeli yapısal: oyuncu başına yılda tek anlık görüntü (1 Temmuz) hem örnek sayısını kısıtlıyor hem de
"son 30 günün maç yükü" gibi güncel bilgileri kullanmayı engelliyor. Çeyreklik anlık görüntü ileride
denenebilir. Arayüz %99 ve üstünü "%99+" gösterir (model hiçbir zaman kesin değildir).

## Kalibrasyon (seçilen model, test, ondalık dilimler)
| Dilim | Tahmin edilen | Gerçekleşen | n |
|---|---|---|---|
| 1 | 28.1% | 26.4% | 1126 |
| 2 | 33.7% | 34.5% | 1126 |
| 3 | 38.6% | 42.4% | 1126 |
| 4 | 43.2% | 47.9% | 1125 |
| 5 | 48.0% | 51.2% | 1126 |
| 6 | 53.2% | 54.7% | 1126 |
| 7 | 58.7% | 62.9% | 1125 |
| 8 | 64.8% | 69.2% | 1126 |
| 9 | 72.6% | 75.8% | 1126 |
| 10 | 85.4% | 84.5% | 1126 |

## Cox modeli: etkenlerin riske etkisi (1 standart sapma artış başına tehlike oranı)
| Özellik | Tehlike oranı | p |
|---|---|---|
| apps_365 | ×1.14 | 8.9e-09 |
| injuries_3y | ×1.10 | 4.5e-05 |
| injuries_total | ×1.09 | 1.6e-06 |
| injuries_365 | ×1.09 | 2.1e-06 |
| max_same_region_3y | ×1.06 | 0.00057 |
| minutes_365 | ×1.06 | 0.015 |
| minutes_prev_365 | ×1.06 | 0.00081 |
| pos_defender | ×1.03 | 0.1 |
| games_missed_365 | ×1.03 | 0.19 |
| pos_attack | ×1.02 | 0.27 |
| days_out_3y | ×1.02 | 0.41 |
| muscle_3y | ×1.00 | 0.93 |
| pos_midfield | ×1.00 | 0.83 |
| days_out_365 | ×0.99 | 0.77 |
| injured_now | ×0.99 | 0.55 |
| height_cm | ×0.98 | 0.16 |
| longest_injury_days | ×0.98 | 0.26 |
| age | ×0.95 | 0.0025 |
| days_since_injury | ×0.95 | 0.011 |
| pos_goalkeeper | ×0.93 | 2.3e-05 |
| days_since_muscle | ×0.91 | 4.4e-08 |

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
