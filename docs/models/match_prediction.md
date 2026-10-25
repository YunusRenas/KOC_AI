# Model kartı: Maç sonucu tahmini

Üretim: 2026-10-25 — `python -m ml.match_model`

## Ne yapar
İki takım için galibiyet/beraberlik/mağlubiyet olasılığı, gol beklentisi ve en olası skorlar.
Aynı ligdeki iki takım için Dixon-Coles (takım bazında hücum/savunma gücü) ile Elo karışımı;
farklı liglerden takımlar için sadece Elo.

## Veri
Takip edilen liglerin lig maçları (52,391 maç), maç öncesi Elo puanlarıyla
(`features.league_strength`). Dixon-Coles her tahmin anında son 730 günü kullanır.

## Ayar seçimi (doğrulama sezonu 2024, test sezonuna dokunulmadı)
Her ayın başında o güne kadarki veriyle yeniden eğitilip o ayın maçları tahmin edildi.
Seçilen: ξ = **0.002** (günlük zaman sönümü), ceza = **0.005**, karışım a = **0.5**
(P = a·Dixon-Coles + (1 − a)·Elo). En iyi 8 ayar:

| ξ | ceza | a | log-loss | RPS |
|---|---|---|---|---|
| 0.002 | 0.005 | 0.5 | 1.0104 | 0.2065 |
| 0.004 | 0.005 | 0.5 | 1.0105 | 0.2065 |
| 0.001 | 0.005 | 0.5 | 1.0106 | 0.2065 |
| 0.004 | 0.0005 | 0.25 | 1.0108 | 0.2064 |
| 0.002 | 0.0005 | 0.25 | 1.0108 | 0.2065 |
| 0.001 | 0.0005 | 0.25 | 1.0109 | 0.2065 |
| 0.002 | 0.005 | 0.25 | 1.0109 | 0.2065 |
| 0.004 | 0.005 | 0.25 | 1.0109 | 0.2065 |

## Test (sezon 2025, 8,387 lig maçı)
| Model | Log-loss (düşük = iyi) | RPS (düşük = iyi) | İsabet |
|---|---|---|---|
| Baz (sınıf sıklıkları) | 1.074 | 0.2276 | 43.8% |
| Elo farkı → lojistik (Aşama 4 modeli) | 1.018 | 0.2084 | 49.2% |
| Elo farkı → Poisson skor matrisi | 1.0187 | 0.2084 | 49.1% |
| Dixon-Coles tek başına | 1.0242 | 0.2102 | 48.6% |
| **Karışım (a = 0.5)** | 1.0178 | 0.2084 | 49.2% |

### Lig bazında (karışım vs Elo lojistik, log-loss)
| Lig | Maç | Karışım | Elo lojistik |
|---|---|---|---|
| ALB1 | 186 | 1.0789 | 1.0846 |
| ARG1 | 450 | 1.0589 | 1.0574 |
| BIH1 | 180 | 0.9573 | 0.9522 |
| BRA1 | 309 | 1.0072 | 1.0007 |
| BUL1 | 292 | 1.008 | 1.0043 |
| CHI1 | 189 | 1.0387 | 1.0484 |
| CRO1 | 180 | 1.0007 | 1.0006 |
| ECU1 | 263 | 1.013 | 1.0118 |
| ENG1 | 380 | 1.0266 | 1.0332 |
| ENG2 | 555 | 1.0606 | 1.0586 |
| ESP1 | 380 | 0.9801 | 0.9849 |
| ESP2 | 468 | 1.0548 | 1.0497 |
| FRA1 | 306 | 0.9948 | 0.9956 |
| FRA2 | 304 | 1.082 | 1.0821 |
| GER1 | 306 | 0.9694 | 0.9647 |
| GER2 | 306 | 1.0506 | 1.0598 |
| GRE1 | 236 | 0.9665 | 0.9688 |
| ITA1 | 380 | 0.999 | 1.0058 |
| ITA2 | 390 | 1.0355 | 1.0309 |
| MKD1 | 197 | 0.963 | 0.9455 |
| MNE1 | 180 | 1.0671 | 1.0629 |
| PAR1 | 221 | 1.0242 | 1.0273 |
| ROU1 | 317 | 1.0217 | 1.0223 |
| SRB1 | 296 | 0.9946 | 0.9976 |
| SVN1 | 161 | 0.9412 | 0.9416 |
| TUR1 | 306 | 0.9967 | 0.9951 |
| TUR2 | 384 | 0.9503 | 0.9526 |
| URU1 | 265 | 1.0668 | 1.0757 |

### Kalibrasyon (karışım; 30+ maçlık dilimler)
Tahmin edilen olasılık ile gerçekleşme oranı yakın olmalı.

| Sonuç | Tahmin | Gerçekleşen | Maç |
|---|---|---|---|
| H | 0.079 | 0.048 | 42 |
| H | 0.162 | 0.186 | 345 |
| H | 0.257 | 0.251 | 959 |
| H | 0.356 | 0.361 | 2018 |
| H | 0.449 | 0.437 | 2400 |
| H | 0.544 | 0.536 | 1533 |
| H | 0.643 | 0.66 | 712 |
| H | 0.739 | 0.776 | 290 |
| H | 0.835 | 0.87 | 77 |
| D | 0.075 | 0.1 | 30 |
| D | 0.17 | 0.153 | 621 |
| D | 0.258 | 0.273 | 7347 |
| D | 0.314 | 0.291 | 388 |
| A | 0.072 | 0.056 | 267 |
| A | 0.158 | 0.15 | 1396 |
| A | 0.253 | 0.245 | 2706 |
| A | 0.345 | 0.326 | 2290 |
| A | 0.443 | 0.431 | 1043 |
| A | 0.544 | 0.539 | 456 |
| A | 0.644 | 0.677 | 167 |
| A | 0.746 | 0.778 | 54 |

## Sınırlar
- Kadro bilgisi (sakat/cezalı oyuncular, rotasyon) modele girmez; rakip analizi sayfası eksikleri ayrıca gösterir.
- Sezon başında, yeni yükselen takımlar ve az maçlı ligler için belirsizlik yüksek (ceza ortalamaya çeker, Elo dengeler).
- Tarafsız saha bilinmiyor; ev sahibi avantajı her maçta uygulanır.
- Farklı liglerden takımlarda sadece Elo kullanılır; ligler arası Elo farkının güvenilirliği Avrupa kupası maç sayısına bağlıdır.
