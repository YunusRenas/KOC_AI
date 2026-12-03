# Model kartı: Benzer oyuncu

`python -m ml.similarity [--kazanan sezon|mac12]`

## Ne yapar
Oyuncunun oyun profiline en yakın 50 oyuncuyu bulur. Sadece aynı pozisyon grubunda arar (komşular grubun
tamamında aranır; "ortak küme" ile sınırlı değildir).
İki model kurulur ve karşılaştırılır:

- **sezon**: FotMob güncel sezon istatistiklerinin yüzdelik dilimleri + ana konumun saha koordinatı
  (konuma ×2.0 ağırlık). Kapsam: bu sezon ≥ 300 dk (A/B seviyesi ligler).
- **mac12**: son 12 ayın maç verisinden yüzdelikler (`core.player_profile_12m`) + sahadaki yer
  (ısı haritası şerit/üçte bir payları; ısı haritası yoksa aynı alt mevkideki ısılı oyuncuların ortalaması,
  yetmezse aynı saha hücresindekilerin, o da yoksa Transfermarkt konumundan). Kapsam: ≥ 450 dk.

Ortak yöntem: eksik dilim = 50 → standartlaştırma → ağırlık → PCA (%90 varyans) → kosinüs.
Bir grupta 55'ten az oyuncu varsa o model o grupta yok.

## Karar
Kazanan: **mac12** (kayıtlı karar).

mac12 gömme yöntemi: **PCA** (Aşama 9 DL deneyi, bkz. [dl_deneyi.md](dl_deneyi.md)).

`core.player_similar`: kazananın kapsadığı oyuncular için kazananın listesi; kazananın kapsamadığı ama diğer
modelin kapsadığı oyuncular için diğerinin listesi (`model` sütunu hangisi olduğunu söyler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
Alt pozisyonu bilinmeyen oyuncu puanlanmaz; puanlanan oyuncunun alt pozisyonu bilinmeyen komşusu eşleşme sayılmaz
(payda 5). Bu yüzden `sezon` sayıları önceki karttakilerden farklıdır (düzeltme kasıtlıdır).

### sezon
| Grup | Oyuncu | Bileşen (k) | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 1,856 | 13 | **69.2%** | 34.6% |
| Midfield | 2,041 | 12 | **47.2%** | 31.1% |
| Defender | 2,582 | 13 | **88.1%** | 38.9% |
| Goalkeeper | 615 | 7 | **98.0%** | 98.2% |

### mac12
| Grup | Oyuncu | Bileşen (k) | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 2,212 | 10 | **78.8%** | 33.9% |
| Midfield | 2,347 | 11 | **59.6%** | 31.2% |
| Defender | 2,925 | 10 | **93.2%** | 38.9% |
| Goalkeeper | 627 | 10 | **98.9%** | 99.1% |

#### mac12: ısı haritası olmayan oyuncular
Isısız oyuncunun en benzer 5'inin kaçı yine ısısız? "Taban", gruptaki ısısız oyuncu payıdır; komşu oranı tabanın
çok üstündeyse ısısız oyuncular birbirine kümeleniyor demektir.

| Grup | Isısız oyuncu | Taban (gruptaki pay) | Komşuların ısısız oranı |
|---|---|---|---|
| Attack | 544 | 24.6% | 76.7% |
| Midfield | 546 | 23.3% | 69.3% |
| Defender | 689 | 23.6% | 50.8% |
| Goalkeeper | 167 | 26.6% | 74.1% |

### Ortak kapsanan oyuncular
Yalnız iki modelde de bulunan oyuncular puanlanır; komşuları yine kendi modelinin tüm grubunda aranır
(ortak kümeyle sınırlı değil). Ortak kümedeki rastgele taban, sezon grubunun tamamından çekilir.

| Grup | Ortak oyuncu | sezon | mac12 | Rastgele 5 |
|---|---|---|---|---|
| Attack | 1,687 | 70.1% | 79.4% | 33.7% |
| Midfield | 1,891 | 48.0% | 59.9% | 31.3% |
| Defender | 2,408 | 88.8% | 93.7% | 38.3% |
| Goalkeeper | 539 | 98.9% | 99.0% | 98.7% |

## Kapsam (lig başına oyuncu)
| Lig | sezon | mac12 |
|---|---|---|
| ARG1 | 576 | 603 |
| ENG2 | 471 | 513 |
| BRA1 | 482 | 450 |
| COL1 | 422 | 443 |
| ESP2 | 402 | 431 |
| ITA1 | 349 | 447 |
| ESP1 | 357 | 421 |
| ENG1 | 327 | 433 |
| ITA2 | 337 | 385 |
| ECU1 | 349 | 330 |
| TUR1 | 299 | 358 |
| CHI1 | 326 | 312 |
| GER1 | 280 | 351 |
| FRA1 | 286 | 327 |
| FRA2 | 308 | 302 |
| GER2 | 294 | 309 |
| ROU1 | 287 | 297 |
| PAR1 | 261 | 287 |
| SRB1 | 270 | 267 |
| GRE1 | 220 | 268 |
| CRO1 | 180 | 196 |
| TUR2 | 1 | 358 |
| URU1 | 7 | 9 |
| BUL1 | 1 | 11 |
| SVN1 | 1 | 3 |
| BIH1 | 1 | 0 |

## Örnekler (ilk 5)
| Oyuncu | sezon | mac12 |
|---|---|---|
| Haaland (Erling Haaland) | Cyriel Dessers, Michael Santos, Alexander Isak, Abou Kanté, Yassir Zabiri | Patrik Schick, Ange Lago, Orri Óskarsson, Luciano Pons, Jorge Rivaldo |
| Saka (Bukayo Saka) | Mateo Sanabria, Cristian Barrios, Ethan Mbappé, Andrés Martín, Tajon Buchanan | Michael Olise, Edon Zhegrova, Keny Arroyo, Lamine Yamal, Francisco Conceição |
| TUR2 (Ibrahim Sehic) | — | Vicente Bernedo, Nicolás Avellaneda, Alexander Domínguez, Sebastián Pérez, Balsa Popovic |
| SRB1 (Sasa Stamenkovic) | Ibrahim Koné, Arda Özçimen, Mehdi Jeannin, Lucas Arcanjo, Brice Maubleu | David Lazar, Igor Nikic, César, Elia Caprile, Vedat Karakuş |

## Sınırlar
- sezon modeli yalnız güncel sezonu görür; sezon başında profiller az maça dayanır.
- C seviyesi liglerde (sadece gol/asist/kart) sezon modeli yok; TUR2 gibi ligler artık `mac12` ile
  kapsanıyor (maç verisi olan oyuncular).
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir; öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
