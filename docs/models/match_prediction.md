# Model kartı: Maç sonucu tahmini

Üretim: 2026-10-21 — `python -m ml.match_model`

## Ne yapar
İki takım için galibiyet/beraberlik/mağlubiyet olasılığı, gol beklentisi ve en olası skorlar.
Aynı ligdeki iki takım için Dixon-Coles (takım bazında hücum/savunma gücü) ile Elo karışımı;
farklı liglerden takımlar için sadece Elo.

## Veri
Takip edilen liglerin lig maçları (35,427 maç), maç öncesi Elo puanlarıyla
(`features.league_strength`). Dixon-Coles her tahmin anında son 730 günü kullanır.

## Ayar seçimi (doğrulama sezonu 2024, test sezonuna dokunulmadı)
Her ayın başında o güne kadarki veriyle yeniden eğitilip o ayın maçları tahmin edildi.
Seçilen: ξ = **0.002** (günlük zaman sönümü), ceza = **0.005**, karışım a = **0.5**
(P = a·Dixon-Coles + (1 − a)·Elo). En iyi 8 ayar:

| ξ | ceza | a | log-loss | RPS |
|---|---|---|---|---|
| 0.002 | 0.005 | 0.5 | 0.9786 | 0.1994 |
| 0.004 | 0.005 | 0.5 | 0.9787 | 0.1994 |
| 0.002 | 0.0005 | 0.5 | 0.9788 | 0.1995 |
| 0.004 | 0.0005 | 0.5 | 0.9788 | 0.1995 |
| 0.001 | 0.005 | 0.5 | 0.9789 | 0.1996 |
| 0.001 | 0.0005 | 0.5 | 0.9792 | 0.1997 |
| 0.002 | 0.005 | 0.75 | 0.9794 | 0.1998 |
| 0.004 | 0.0005 | 0.25 | 0.9796 | 0.1996 |

## Test (sezon 2025, 3,317 lig maçı)
| Model | Log-loss (düşük = iyi) | RPS (düşük = iyi) | İsabet |
|---|---|---|---|
| Baz (sınıf sıklıkları) | 1.0748 | 0.2276 | 43.7% |
| Elo farkı → lojistik (Aşama 4 modeli) | 0.9988 | 0.2018 | 51.3% |
| Elo farkı → Poisson skor matrisi | 1.0005 | 0.2019 | 51.1% |
| Dixon-Coles tek başına | 1.0023 | 0.2025 | 51.2% |
| **Karışım (a = 0.5)** | 0.997 | 0.2012 | 51.7% |

### Lig bazında (karışım vs Elo lojistik, log-loss)
| Lig | Maç | Karışım | Elo lojistik |
|---|---|---|---|
| ARG1 | 240 | 1.0536 | 1.0471 |
| BRA1 | 177 | 1.0251 | 1.0222 |
| CRO1 | 180 | 1.0007 | 1.0004 |
| ENG1 | 380 | 1.0252 | 1.0296 |
| ESP1 | 380 | 0.9792 | 0.9843 |
| FRA1 | 306 | 0.9942 | 0.9942 |
| GER1 | 306 | 0.9693 | 0.964 |
| GRE1 | 182 | 0.9371 | 0.9401 |
| ITA1 | 380 | 0.9992 | 1.0067 |
| ROU1 | 240 | 1.0061 | 1.0137 |
| SRB1 | 240 | 0.9765 | 0.9786 |
| TUR1 | 306 | 0.994 | 0.9944 |

### Kalibrasyon (karışım; 30+ maçlık dilimler)
Tahmin edilen olasılık ile gerçekleşme oranı yakın olmalı.

| Sonuç | Tahmin | Gerçekleşen | Maç |
|---|---|---|---|
| H | 0.16 | 0.171 | 211 |
| H | 0.253 | 0.241 | 444 |
| H | 0.354 | 0.36 | 728 |
| H | 0.449 | 0.435 | 782 |
| H | 0.547 | 0.531 | 552 |
| H | 0.644 | 0.672 | 351 |
| H | 0.744 | 0.767 | 163 |
| H | 0.836 | 0.887 | 53 |
| D | 0.167 | 0.145 | 372 |
| D | 0.255 | 0.281 | 2728 |
| D | 0.317 | 0.284 | 197 |
| A | 0.072 | 0.042 | 168 |
| A | 0.156 | 0.136 | 640 |
| A | 0.252 | 0.24 | 897 |
| A | 0.345 | 0.319 | 767 |
| A | 0.444 | 0.426 | 437 |
| A | 0.547 | 0.568 | 257 |
| A | 0.644 | 0.636 | 107 |
| A | 0.743 | 0.711 | 38 |

## Sınırlar
- Kadro bilgisi (sakat/cezalı oyuncular, rotasyon) modele girmez; rakip analizi sayfası eksikleri ayrıca gösterir.
- Sezon başında, yeni yükselen takımlar ve az maçlı ligler için belirsizlik yüksek (ceza ortalamaya çeker, Elo dengeler).
- Tarafsız saha bilinmiyor; ev sahibi avantajı her maçta uygulanır.
- Farklı liglerden takımlarda sadece Elo kullanılır; ligler arası Elo farkının güvenilirliği Avrupa kupası maç sayısına bağlıdır.
