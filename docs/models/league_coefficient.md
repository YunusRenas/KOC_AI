# Model kartı: Transfer tabanlı lig katsayısı

Üretim: 2026-10-25 — `python -m features.league_coefficient`

## Ne yapar
Lig değiştiren hücum/orta saha oyuncularının (iki sezonda da ≥900 dk) 90 dakika başına
gol+asist üretimindeki değişimden her ligin zorluğunu tahmin eder. **Maç sonuçlarını hiç
kullanmaz**; bu yüzden Elo lig gücünü bağımsız olarak doğrulamak için kullanılır.

Gözlem: 1,736 lig değişikliği (Kaggle, 2012–2026). Referans: Premier Lig (zorluk 0).

## Elo ile tutarlılık
- Spearman sıra korelasyonu (zorluk ↔ Elo lig ortalaması): **ρ = 0.73** (p = 0.003), 14 lig
- **100 Elo daha güçlü lig → aynı oyuncunun üretimi yaklaşık %22 düşer.**
  Bu dönüşüm arayüzde "lig gücüyle düzeltilmiş" istatistikler için kullanılacak.

## İki yöntemin ayrıştığı ligler (sıralamada 3+ basamak)
- **TUR1**: transfer yöntemine göre 7., Elo'ya göre 12. (Elo düşük değerlendiriyor olabilir)
- **tm:NL1**: transfer yöntemine göre 10., Elo'ya göre 7. (Elo yüksek değerlendiriyor olabilir)
- **tm:DK1**: transfer yöntemine göre 13., Elo'ya göre 5. (Elo yüksek değerlendiriyor olabilir)

Ayrışma, ya Elo'nun o ligin Avrupa'daki sınırlı maçlarından yanlış sonuç çıkardığını ya da o
ligdeki oyuncu profilinin (ör. hücuma dönük oyun) üretimi şişirdiğini gösterebilir. Lig gücü
kullanılırken iki ölçüt birlikte değerlendirilmeli.

## Lig zorlukları (en az 15 transfer gözlemi olan ligler)
Üretim çarpanı: o ligdeki üretim, aynı oyuncunun Premier Lig'deki üretiminin kaç katı.

| Lig | Zorluk | Üretim çarpanı | Elo ortalaması (son 4 sezon) | Transfer gözlemi |
|---|---|---|---|---|
| ENG1 | +0.00 | ×1.00 | 1734 | 482 |
| ESP1 | -0.14 | ×1.15 | 1718 | 381 |
| ITA1 | -0.25 | ×1.28 | 1672 | 403 |
| FRA1 | -0.32 | ×1.38 | 1599 | 442 |
| GER1 | -0.33 | ×1.39 | 1702 | 283 |
| tm:RU1 (takip dışı) | -0.49 | ×1.63 | 1564 | 109 |
| TUR1 | -0.49 | ×1.64 | 1529 | 336 |
| tm:PO1 (takip dışı) | -0.50 | ×1.65 | 1559 | 215 |
| GRE1 | -0.60 | ×1.83 | 1531 | 150 |
| tm:NL1 (takip dışı) | -0.65 | ×1.92 | 1578 | 218 |
| tm:BE1 (takip dışı) | -0.67 | ×1.96 | 1532 | 240 |
| tm:UKR1 (takip dışı) | -0.69 | ×2.00 | 1494 | 57 |
| tm:DK1 (takip dışı) | -0.73 | ×2.08 | 1607 | 98 |
| tm:SC1 (takip dışı) | -0.76 | ×2.14 | 1506 | 58 |

## Sınırlar
- Sadece Kaggle'daki ligler; 2024'te eklenen ligler (Sırbistan, Hırvatistan, Brezilya…) için
  gözlem az, tahminleri belirsiz.
- Takım içi rol değişimi (yedekten ilk 11'e geçmek gibi) gürültü katar; çok sayıda gözlemle ortalanır.
- Lig değiştirmek kendi başına bir uyum etkisi taşır (yeni ülke, yeni takım). Bu etki her
  transfer yönünde benzer olduğu için büyük ölçüde birbirini götürür.
