# Model kartı: Takım Elo'su ve lig gücü

Üretim: 2026-10-19 — `python -m features.league_strength`

## Ne yapar
Her kulübün maç sonuçlarından bir güç puanı (Elo) hesaplar. Lig gücü = o sezon ligde en az
10 lig maçı oynayan kulüplerin sezon sonu Elo ortalaması. Ligler birbirine Avrupa
kupası ve Kulüpler Dünya Kupası maçlarıyla bağlanır.

## Veri
Kaggle Transfermarkt veri seti, 80,226+ kulüp maçı (2012–2026).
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
Eğitim: ≤2021 sezonları (56,881 maç), test: 2022+ (23,345 maç).

| Model | Log-loss (düşük = iyi) | İsabet |
|---|---|---|
| Baz (sınıf sıklıkları) | 1.0759 | 43.8% |
| Elo, kalibrasyonsuz (herkes 1500'den başlar) | 0.9977 | 51.7% |
| **Elo, kadro değeriyle kalibre** | **0.9964** | **51.9%** |

## Güncel lig gücü (takip edilen ligler, Kaggle'daki son sezon)
| Lig | Sezon | Ortalama Elo | İlk 3 ortalaması | Kulüp |
|---|---|---|---|---|
| ENG1 | 2025 | 1762 | 1937 | 20 |
| ESP1 | 2025 | 1715 | 1910 | 20 |
| GER1 | 2025 | 1700 | 1910 | 18 |
| ITA1 | 2025 | 1661 | 1820 | 20 |
| FRA1 | 2025 | 1600 | 1792 | 18 |
| BRA1 | 2025 | 1557 | 1684 | 20 |
| GRE1 | 2025 | 1549 | 1742 | 14 |
| CRO1 | 2025 | 1521 | 1657 | 10 |
| TUR1 | 2025 | 1515 | 1689 | 18 |
| ARG1 | 2025 | 1497 | 1618 | 30 |
| ROU1 | 2025 | 1471 | 1604 | 16 |
| SRB1 | 2025 | 1430 | 1612 | 16 |
| COL1 | 2025 | 1419 | 1545 | 20 |

## Sınırlar
- Kaggle'a 2024'te eklenen liglerin (Sırbistan, Hırvatistan, Romanya, Brezilya, Arjantin...)
  geçmişi kısa; Elo'ları oturana kadar belirsizlik yüksek.
- Güney Amerika'yı Avrupa'ya bağlayan maç sayısı az (Kulüpler Dünya Kupası). FotMob'dan
  Libertadores/Sudamericana eklenince Güney Amerika ligleri kendi içinde daha iyi bağlanacak.
- Tarafsız saha bilinmiyor; finallerde de ev sahibi avantajı uygulanıyor.
