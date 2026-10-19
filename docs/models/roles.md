# Model kartı: Rol kümeleme

`python -m ml.roles`

## Ne yapar
Pozisyon grubu içinde oyun tarzına göre doğal rolleri bulur (Gaussian Mixture, küme sayısı BIC ile
3–7 arasından). Profil benzer oyuncu modeliyle aynıdır.

## Adlandırma
Otomatik ve tutarlı: kümenin ortalama saha konumu (kanat/merkez, ileri/orta/geri) + grup ortalamasına
göre en belirgin iki istatistik. Arayüz bunları seçili dilde birleştirir.

## Bulunan roller
### Attack (6 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / advanced | goals, aerials_won | 228 | Hamza Igamane, Raúl Jiménez, Janderson, Victor Osimhen, Omar Sillah |
| wide / advanced | assists, expected_assists | 151 | Florian Thauvin, Lamine Yamal, Jarrod Bowen, Paulo Dybala, Mohamed Salah |
| wide / middle | non_penalty_xg, shots | 74 | Max Arfsten, Lorenzo Insigne, David Okereke, Alberto Moleiro, Simone D'Uffizi |
| central / middle | aerials_won, fouls_won | 43 | Pietro Cianci, Sirlord Conteh, Ryan Hedges, Cihan Çanak, Amin Nabizada |
| wide / middle | chances_created, expected_assists | 33 | Cristian Buonaiuto, Álex Baena, Bernat Guiu, Raffaele Russo, Ángel Pérez |
| central / middle | dispossessed, goals | 25 | Koki Saito, Matteo Politano, Quentin Ndjantou, Jannik Rochelt, Davide Lamesta |
### Midfield (3 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / middle | chances_created, expected_assists | 390 | Rayan Cherki, Luca Magnino, Atakan Akkaynak, Maurice Neubauer, Alexandru Maxim |
| central / middle | aerials_won, successful_passes_accuracy | 248 | Marlon Pack, Iker Muñoz, Denis Zakaria, Nicolai Rapp, Salis Abdul Samed |
| wide / middle | fouls, crosses_succeeeded | 66 | Ngal'ayel Mukau, Stanis Idumbo, Felix Klaus, Romain Faivre, Yassin Belkhdim |
### Defender (4 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| wide / deep | crosses_succeeeded, long_balls_accurate | 389 | Yoan Koré, Christopher Operi, Ismaël Boura, Nacho Pérez, Aaron Cresswell |
| central / deep | successful_passes_accuracy, successful_passes | 363 | Noah Madsen, Castello Lukeba, Stefan Bell, Ashley Phillips, Maximilian Kilman |
| central / middle | crosses_succeeeded, clearances | 108 | Sebastian Revan, Mateus Lusuardi, Lucas Calodat, Jayden Bogle, Marius Wolf |
| central / middle | successful_passes, touches | 56 | Ermal Krasniqi, Alessandro Vogliacco, Tommaso Maggioni, Raoul Bellanova, Pervis Estupiñán |

## Sınırlar
- Güncel sezon verisine dayanır; sezon başında roller az maçla belirlenir.
- Kümeler yumuşaktır: oyuncunun role ait olma olasılığı da saklanır; düşük olasılık "karma profil" demektir.
