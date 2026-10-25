# Model kartı: Takım Elo'su ve lig gücü

Üretim: 2026-10-25 — `python -m features.league_strength`

## Ne yapar
Her kulübün maç sonuçlarından bir güç puanı (Elo) hesaplar. Lig gücü = o sezon ligde en az
10 lig maçı oynayan kulüplerin sezon sonu Elo ortalaması. Ligler birbirine Avrupa
kupası ve Kulüpler Dünya Kupası maçlarıyla bağlanır.

## Veri
Kaggle Transfermarkt veri seti, 97,190+ kulüp maçı (2012–2026).
Kaggle'da olmayan ligler (Avrupa 2. ligleri, küçük Balkan ligleri, G. Amerika'nın çoğu) FotMob
fikstür toplayıcısıyla eklenecek (Aşama 4.3).

## Başlangıç puanı kalibrasyonu
Veri setinde ilk görünen kulübün başlangıç puanı, o tarihteki kadro piyasa değerinden tahmin edilir:
`elo ≈ 313 + 161 × log10(kadro değeri €)` (2,043 kulüp-sezon
çiftinden, ≤2021 sezonları, en az 60 maçlık oturmuş puanlar). Değeri bilinmeyen kulüp
(veri setinin kapsamadığı lig/alt lig) "dışarıdan" başlar.

Ayarlar doğrulama sezonlarında (eğitim ≤2018, doğrulama 2019–2021) seçildi;
test sezonlarına dokunulmadı. Seçilen: dışarıdan başlangıç **1500**,
kupa K **10**.

| Dışarıdan başlangıç | Kupa K | Doğrulama log-loss |
|---|---|---|
| 1500 | 10 | 0.9953 |
| 1450 | 10 | 0.9956 |
| 1500 | 15 | 0.9957 |
| 1450 | 15 | 0.9959 |
| 1400 | 10 | 0.9959 |
| 1400 | 15 | 0.9961 |
| 1500 | 20 | 0.9961 |
| 1350 | 10 | 0.9963 |
| 1450 | 20 | 0.9963 |
| 1350 | 15 | 0.9964 |
| 1400 | 20 | 0.9965 |
| 1300 | 10 | 0.9968 |
| 1350 | 20 | 0.9968 |
| 1300 | 15 | 0.9969 |
| 1300 | 20 | 0.9971 |
| 1250 | 15 | 0.9975 |
| 1250 | 20 | 0.9976 |
| 1250 | 10 | 0.9976 |

## Doğrulama (maç sonucu tahmini, sadece lig maçları)
Eğitim: ≤2021 sezonları (56,881 maç), test: 2022+ (40,309 maç).

| Model | Log-loss (düşük = iyi) | İsabet |
|---|---|---|
| Baz (sınıf sıklıkları) | 1.0785 | 43.8% |
| Elo, kalibrasyonsuz (herkes 1500'den başlar) | 1.0154 | 49.9% |
| **Elo, kadro değeriyle kalibre** | **1.0147** | **50.0%** |

## Güncel lig gücü (takip edilen ligler, Kaggle'daki son sezon)
| Lig | Sezon | Ortalama Elo | İlk 3 ortalaması | Kulüp |
|---|---|---|---|---|
| ENG1 | 2025 | 1785 | 1963 | 20 |
| ESP1 | 2025 | 1732 | 1923 | 20 |
| GER1 | 2025 | 1713 | 1923 | 18 |
| ITA1 | 2025 | 1677 | 1836 | 20 |
| FRA1 | 2025 | 1623 | 1809 | 18 |
| BRA1 | 2025 | 1602 | 1760 | 20 |
| ESP2 | 2026 | 1568 | 1685 | 22 |
| GER2 | 2025 | 1565 | 1648 | 18 |
| ENG2 | 2026 | 1544 | 1675 | 24 |
| TUR1 | 2025 | 1537 | 1706 | 18 |
| GRE1 | 2025 | 1535 | 1751 | 16 |
| ARG1 | 2025 | 1523 | 1647 | 30 |
| BUL1 | 2026 | 1498 | 1656 | 14 |
| ITA2 | 2025 | 1496 | 1654 | 20 |
| CRO1 | 2026 | 1493 | 1569 | 8 |
| MNE1 | 2026 | 1492 | 1570 | 10 |
| MKD1 | 2026 | 1490 | 1627 | 10 |
| ALB1 | 2025 | 1488 | 1532 | 10 |
| ROU1 | 2026 | 1483 | 1608 | 16 |
| SVN1 | 2026 | 1483 | 1583 | 10 |
| ECU1 | 2025 | 1479 | 1638 | 16 |
| CHI1 | 2025 | 1465 | 1591 | 16 |
| PAR1 | 2025 | 1457 | 1572 | 12 |
| URU1 | 2025 | 1455 | 1566 | 16 |
| BIH1 | 2026 | 1450 | 1558 | 8 |
| FRA2 | 2025 | 1440 | 1540 | 18 |
| SRB1 | 2026 | 1435 | 1585 | 14 |
| COL1 | 2025 | 1422 | 1548 | 22 |
| TUR2 | 2026 | 1419 | 1499 | 20 |

## Sınırlar
- Kaggle'a 2024'te eklenen liglerin (Sırbistan, Hırvatistan, Romanya, Brezilya, Arjantin...)
  geçmişi kısa; Elo'ları oturana kadar belirsizlik yüksek.
- Güney Amerika'yı Avrupa'ya bağlayan maç sayısı az (Kulüpler Dünya Kupası). FotMob'dan
  Libertadores/Sudamericana eklenince Güney Amerika ligleri kendi içinde daha iyi bağlanacak.
- Tarafsız saha bilinmiyor; finallerde de ev sahibi avantajı uygulanıyor.
