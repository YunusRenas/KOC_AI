# Model kartı: Benzer oyuncu

`python -m ml.similarity`

## Ne yapar
Oyuncunun oyun profiline (FotMob güncel sezon istatistiklerinin pozisyona göre yüzdelik dilimleri
+ sahadaki ana konumu) en yakın 20 oyuncuyu bulur. Sadece aynı pozisyon grubunda arar.

## Yöntem
Eksik dilim = 50 (nötr) → standartlaştırma → konuma ×2.0 ağırlık → PCA (%90 varyans) → kosinüs.
Kapsam: bu sezon ≥ 300 dk ve en az 8 yüzdelik dilim verisi olan oyuncular (A/B seviyesi ligler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
| Grup | Oyuncu | PCA bileşeni | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 554 | 13 | **70.4%** | 33.8% |
| Midfield | 704 | 13 | **46.1%** | 32.4% |
| Defender | 916 | 13 | **84.8%** | 40.5% |
| Goalkeeper | 272 | 7 | **98.1%** | 97.9% |

## Sınırlar
- Sadece güncel sezon (FotMob geçmiş sezonları normal sayfalarda vermiyor); sezon başında profiller
  az maça dayanır, sezon ilerledikçe oturur.
- C seviyesi liglerde (sadece gol/asist/kart) oyun tarzı benzerliği yok.
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir — öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
