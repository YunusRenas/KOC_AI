# Model kartı: DL deneyi — autoencoder vs PCA (benzer oyuncu, mac12)

`python -m ml.dl_deneyi calistir --oyuncular "…"` · `python -m ml.dl_deneyi oyla "1A 2B …"`

## Amaç
Benzer oyuncu listesinde (`mac12`) PCA sıkıştırmasının yerine autoencoder daha iyi liste veriyor mu? Girdiler
aynı (12 ay yüzdelikleri + 6 saha bölgesi); yalnız sıkıştırma adımı farklı.

## Yöntem
- AE: giriş → gizli → k → gizli → giriş (ReLU), MSE, Adam; 5 tohumla eğitilip kosinüsler ortalanır;
  CPU'da deterministik.
- Ayar: k ∈ [4, 6, 8, 10, 12, 16], gizli ∈ [32, 64]; yalnız **ayar yarısı** oyuncularının kendini bulma sonucuyla
  seçilir. Aşağıdaki sayılar ayarda hiç bakılmayan **rapor yarısından**.
- Kendini bulma: oyuncunun son 12 ay maçları dönüşümlü iki yarıya bölünür; A yarısına göre tüm B yarıları
  sıralanınca kendi B yarısı kaçıncı? (kapsam: iki yarısı da ≥ 450 dk.)
- Alt mevki uyumu: en benzer 5'in aynı alt mevkide olma oranı.

## Karar
Kör oy: AE 7, PCA 10, fark yok 3. **Kazanan: PCA**.

### Kör oylar (anahtar açıldı)
| No | Oyuncu | Oy | Seçilen |
|---|---|---|---|
| 1 | Cole Palmer | A | PCA |
| 2 | Arda Güler | B | PCA |
| 3 | Vitinha | A | PCA |
| 4 | Martin Ødegaard | B | autoencoder |
| 5 | Fermín López | B | PCA |
| 6 | Dani Olmo | B | PCA |
| 7 | Rayan Cherki | A | PCA |
| 8 | Aleksey Batrakov | A | autoencoder |
| 9 | Orkun Kökçü | A | autoencoder |
| 10 | Ernest Muci | B | autoencoder |
| 11 | Franco Orozco | = | fark yok |
| 12 | Ege Özkayımoğlu | = | fark yok |
| 13 | Thierry Tazemeta | B | autoencoder |
| 14 | Ethan Erhahon | A | autoencoder |
| 15 | Lucas Barrera | A | PCA |
| 16 | Julian Niehues | B | PCA |
| 17 | Lorenzo Bernasconi | A | PCA |
| 18 | Nathan Mendes | B | PCA |
| 19 | Guillaume Restes | = | fark yok |
| 20 | Álvaro Montero | A | autoencoder |

## Sonuçlar (rapor yarısı)
| Grup | Oyuncu | Kendini bulma n | Kendini bulma ilk 5 — PCA | — AE | — rastgele | Alt mevki — PCA | — AE | — rastgele |
|---|---|---|---|---|---|---|---|---|
| Attack | 2,212 | 746 | 25.6% | 30.7% | 0.3% | 79.7% | 80.7% | 33.8% |
| Midfield | 2,347 | 859 | 37.8% | 41.8% | 0.3% | 59.5% | 60.7% | 32.4% |
| Defender | 2,925 | 1122 | 22.5% | 28.0% | 0.2% | 94.2% | 94.9% | 39.3% |
| Goalkeeper | 627 | 251 | 12.4% | 12.4% | 1.0% | 99.0% | 99.0% | 98.8% |

### Kendini bulma ayrıntı
| Grup | Yöntem | İlk 1 | İlk 5 | Ortanca sıra | İlk 5 ısılı (n) | İlk 5 ısısız (n) |
|---|---|---|---|---|---|---|
| Attack | PCA (k=10) | 11.8% | 25.6% | 25.0 | 25.5% (561) | 25.9% (185) |
| Attack | AE (k=16, gizli=64) | 14.6% | 30.7% | 19.0 | 29.1% (561) | 35.7% (185) |
| Midfield | PCA (k=11) | 17.3% | 37.8% | 12.0 | 38.6% (665) | 35.1% (194) |
| Midfield | AE (k=16, gizli=64) | 20.1% | 41.8% | 9.0 | 41.4% (665) | 43.3% (194) |
| Defender | PCA (k=10) | 9.7% | 22.5% | 32.0 | 23.0% (851) | 21.0% (271) |
| Defender | AE (k=16, gizli=64) | 12.1% | 28.0% | 24.0 | 28.4% (851) | 26.6% (271) |
| Goalkeeper | PCA (k=10) | 4.4% | 12.4% | 67.0 | 10.9% (183) | 16.2% (68) |
| Goalkeeper | AE (k=12, gizli=64) | 4.4% | 12.4% | 47.0 | 11.5% (183) | 14.7% (68) |

Isısız yarım, tam profildeki bölge satırını alır; bu ısısız oyuncularda kendini bulmayı kolaylaştırır.

### AE tohum oynaklığı (seçilen ayar, tek tohumla ilk 5)
| Grup | Tohum 0–4 |
|---|---|
| Attack | 31.0%, 29.6%, 29.5%, 29.2%, 28.8% |
| Midfield | 39.1%, 39.1%, 36.9%, 37.6%, 37.5% |
| Defender | 28.3%, 25.7%, 25.1%, 26.0%, 26.0% |
| Goalkeeper | 12.4%, 13.1%, 10.0%, 13.1%, 14.3% |

### Ayar denemeleri (ayar yarısı)
| Grup | k | gizli | İlk 5 | İlk 1 |
|---|---|---|---|---|
| Attack | 4 | 32 | 16.2% | 5.4% |
| Attack | 4 | 64 | 12.7% | 4.0% |
| Attack | 6 | 32 | 19.8% | 8.0% |
| Attack | 6 | 64 | 21.6% | 8.3% |
| Attack | 8 | 32 | 26.1% | 10.9% |
| Attack | 8 | 64 | 26.1% | 11.7% |
| Attack | 10 | 32 | 30.0% | 13.7% |
| Attack | 10 | 64 | 28.4% | 12.7% |
| Attack | 12 | 32 | 32.3% | 15.5% |
| Attack | 12 | 64 | 31.5% | 14.7% |
| Attack | 16 | 32 | 29.5% | 14.7% |
| Attack | 16 | 64 | 32.6% | 15.4% |
| Midfield | 4 | 32 | 16.3% | 4.5% |
| Midfield | 4 | 64 | 19.0% | 4.3% |
| Midfield | 6 | 32 | 29.4% | 12.9% |
| Midfield | 6 | 64 | 28.5% | 11.5% |
| Midfield | 8 | 32 | 32.9% | 17.3% |
| Midfield | 8 | 64 | 34.2% | 16.3% |
| Midfield | 10 | 32 | 36.3% | 16.9% |
| Midfield | 10 | 64 | 37.0% | 18.7% |
| Midfield | 12 | 32 | 35.6% | 18.1% |
| Midfield | 12 | 64 | 38.8% | 19.3% |
| Midfield | 16 | 32 | 38.0% | 20.5% |
| Midfield | 16 | 64 | 40.8% | 22.1% |
| Defender | 4 | 32 | 11.0% | 3.4% |
| Defender | 4 | 64 | 10.6% | 2.5% |
| Defender | 6 | 32 | 17.7% | 5.4% |
| Defender | 6 | 64 | 16.5% | 5.7% |
| Defender | 8 | 32 | 19.3% | 7.0% |
| Defender | 8 | 64 | 18.3% | 6.9% |
| Defender | 10 | 32 | 21.5% | 7.1% |
| Defender | 10 | 64 | 21.1% | 7.8% |
| Defender | 12 | 32 | 20.7% | 7.8% |
| Defender | 12 | 64 | 22.4% | 7.6% |
| Defender | 16 | 32 | 23.3% | 9.8% |
| Defender | 16 | 64 | 26.5% | 10.9% |
| Goalkeeper | 4 | 32 | 8.3% | 2.8% |
| Goalkeeper | 4 | 64 | 6.3% | 2.4% |
| Goalkeeper | 6 | 32 | 11.5% | 3.2% |
| Goalkeeper | 6 | 64 | 11.9% | 4.0% |
| Goalkeeper | 8 | 32 | 13.5% | 6.0% |
| Goalkeeper | 8 | 64 | 13.5% | 5.2% |
| Goalkeeper | 10 | 32 | 16.3% | 4.4% |
| Goalkeeper | 10 | 64 | 13.9% | 4.4% |
| Goalkeeper | 12 | 32 | 16.3% | 4.4% |
| Goalkeeper | 12 | 64 | 16.3% | 4.8% |
