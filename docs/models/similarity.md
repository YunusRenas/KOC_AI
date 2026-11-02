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

`core.player_similar`: kazananın kapsadığı oyuncular için kazananın listesi; kazananın kapsamadığı ama diğer
modelin kapsadığı oyuncular için diğerinin listesi (`model` sütunu hangisi olduğunu söyler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
Alt pozisyonu bilinmeyen oyuncu puanlanmaz; puanlanan oyuncunun alt pozisyonu bilinmeyen komşusu eşleşme sayılmaz
(payda 5). Bu yüzden `sezon` sayıları önceki karttakilerden farklıdır (düzeltme kasıtlıdır).

### sezon
| Grup | Oyuncu | PCA bileşeni | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 1,585 | 13 | **68.0%** | 33.6% |
| Midfield | 1,788 | 13 | **48.3%** | 30.3% |
| Defender | 2,282 | 13 | **88.1%** | 38.5% |
| Goalkeeper | 587 | 7 | **98.5%** | 98.1% |

### mac12
| Grup | Oyuncu | PCA bileşeni | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
| Attack | 2,129 | 10 | **79.2%** | 34.1% |
| Midfield | 2,262 | 11 | **58.5%** | 31.6% |
| Defender | 2,851 | 10 | **93.1%** | 38.6% |
| Goalkeeper | 619 | 10 | **98.7%** | 98.7% |

#### mac12: ısı haritası olmayan oyuncular
Isısız oyuncunun en benzer 5'inin kaçı yine ısısız? "Taban", gruptaki ısısız oyuncu payıdır; komşu oranı tabanın
çok üstündeyse ısısız oyuncular birbirine kümeleniyor demektir.

| Grup | Isısız oyuncu | Taban (gruptaki pay) | Komşuların ısısız oranı |
|---|---|---|---|
| Attack | 520 | 24.4% | 77.0% |
| Midfield | 521 | 23.0% | 68.4% |
| Defender | 680 | 23.9% | 52.7% |
| Goalkeeper | 169 | 27.3% | 76.1% |

### Ortak kapsanan oyuncular
Yalnız iki modelde de bulunan oyuncular puanlanır; komşuları yine kendi modelinin tüm grubunda aranır
(ortak kümeyle sınırlı değil). Ortak kümedeki rastgele taban, sezon grubunun tamamından çekilir.

| Grup | Ortak oyuncu | sezon | mac12 | Rastgele 5 |
|---|---|---|---|---|
| Attack | 1,435 | 68.9% | 79.5% | 33.4% |
| Midfield | 1,651 | 48.5% | 59.7% | 31.1% |
| Defender | 2,132 | 88.7% | 93.7% | 39.6% |
| Goalkeeper | 511 | 99.1% | 98.9% | 98.8% |

## Kapsam (lig başına oyuncu)
| Lig | sezon | mac12 |
|---|---|---|
| ARG1 | 627 | 592 |
| BRA1 | 463 | 455 |
| ENG2 | 400 | 483 |
| COL1 | 407 | 429 |
| ESP2 | 335 | 400 |
| ESP1 | 309 | 422 |
| ENG1 | 268 | 434 |
| ITA1 | 261 | 438 |
| ECU1 | 333 | 328 |
| CHI1 | 310 | 307 |
| TUR1 | 253 | 350 |
| ITA2 | 243 | 359 |
| GER1 | 217 | 346 |
| FRA1 | 238 | 323 |
| GER2 | 252 | 290 |
| FRA2 | 255 | 287 |
| ROU1 | 253 | 286 |
| PAR1 | 252 | 281 |
| SRB1 | 228 | 254 |
| GRE1 | 163 | 256 |
| CRO1 | 161 | 182 |
| TUR2 | 0 | 333 |
| URU1 | 7 | 11 |
| BUL1 | 5 | 12 |
| SVN1 | 1 | 3 |
| BIH1 | 1 | 0 |

## Örnekler (ilk 5)
| Oyuncu | sezon | mac12 |
|---|---|---|
| Haaland (Erling Haaland) | Ricardo Márquez, Antonio Di Nardo, Will Lankshear, Bryan Mbeumo, Milton Giménez | Patrik Schick, Ange Lago, Jorge Rivaldo, Andrés Vombergar, Ante Budimir |
| Saka (Bukayo Saka) | Mateo Sanabria, Franco Mastantuono, Andrés Martín, Pablo Sáenz, Ethan Mbappé | Michael Olise, Edon Zhegrova, Kaio César, Endrick, Francisco Conceição |
| TUR2 (Ibrahim Sehic) | — | Vicente Bernedo, Zoran Popovic, Bahadır Güngördü, Fernando Muslera, Santiago Rojas |
| SRB1 (Sasa Stamenkovic) | Mehdi Jeannin, Ibrahim Koné, Matías Dufour, Antonio Sivera, Franco Fragueda | David Lazar, Djordje Nikolic, Ivan Covic, Mehdi Jeannin, Marcelo Rangel |

## Sınırlar
- sezon modeli yalnız güncel sezonu görür; sezon başında profiller az maça dayanır.
- C seviyesi liglerde (sadece gol/asist/kart) sezon modeli yok; TUR2 gibi ligler artık `mac12` ile
  kapsanıyor (maç verisi olan oyuncular).
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir; öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
