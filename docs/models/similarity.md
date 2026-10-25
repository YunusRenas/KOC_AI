# Model kartı: Benzer oyuncu

`python -m ml.similarity`

## Ne yapar
Oyuncunun oyun profiline (FotMob güncel sezon istatistiklerinin pozisyona göre yüzdelik dilimleri
+ sahadaki ana konumu) en yakın 50 oyuncuyu bulur. Sadece aynı pozisyon grubunda arar.

## Yöntem
Eksik dilim = 50 (nötr) → standartlaştırma → konuma ×2.0 ağırlık → PCA (%90 varyans) → kosinüs.
Kapsam: bu sezon ≥ 300 dk ve en az 8 yüzdelik dilim verisi olan oyuncular (A/B seviyesi ligler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
| Grup | Oyuncu | PCA bileşeni | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 1,584 | 13 | **68.1%** | 33.5% |
| Midfield | 1,788 | 13 | **48.4%** | 30.3% |
| Defender | 2,283 | 13 | **88.0%** | 38.3% |
| Goalkeeper | 587 | 7 | **98.6%** | 98.3% |

## Sınırlar
- Sadece güncel sezon (FotMob geçmiş sezonları normal sayfalarda vermiyor); sezon başında profiller
  az maça dayanır, sezon ilerledikçe oturur.
- C seviyesi liglerde (sadece gol/asist/kart) oyun tarzı benzerliği yok.
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir — öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
