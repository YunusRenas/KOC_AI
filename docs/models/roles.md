# Model kartı: Rol kümeleme

`python -m ml.roles`

## Ne yapar
Pozisyon grubu içinde oyun tarzına göre doğal rolleri bulur (Gaussian Mixture, küme sayısı BIC ile
3–7 arasından). Profil benzer oyuncu modeliyle aynıdır.

## Adlandırma
Otomatik ve tutarlı: kümenin ortalama saha konumu (kanat/merkez, ileri/orta/geri) + grup ortalamasına
göre en belirgin iki istatistik. Arayüz bunları seçili dilde birleştirir.

## Bulunan roller
### Attack (4 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / advanced | successful_passes, dispossessed | 714 | Brandon Bokangu, Lucas Beltrán, Harry Kane, Federico Bonazzoli, Dayro Moreno |
| wide / advanced | dribbles_succeeded, assists | 420 | Jack Grealish, Bautista Merlini, Adrián Embarba, Leandro Trossard, Juan Cruz Policella |
| wide / advanced | touches_opp_box, assists | 318 | Thiago Aguirre, Monju Momuluh, Natanael Guzmán, Xavello Druiventak, Carlos Eduardo |
| wide / middle | touches_opp_box, ShotsOnTarget | 132 | Nicolás Maná, Pedro Zarza, Carlos Giménez, Elvis Patta, Wilfrido Báez |
### Midfield (4 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / middle | long_balls_accurate, successful_passes | 885 | Raniele, João Cruz, Matías Fernández, Óscar Romero, Iker Muñoz |
| central / middle | poss_won_att_3rd_team_title, recoveries | 696 | Kai Klefisch, Filippo Ranocchia, Mathias Rasmussen, Alexandru Maxim, Koke |
| wide / middle | dribbles_succeeded, shots | 144 | Antonio Sánchez, Cian Ashford, Iker Losada, Aleksa Latkovic, Ervin Bakos |
| wide / middle | chances_created, touches | 63 | Aleksandar Katai, Yusuf Yazıcı, Ignacio Tapia, Jefferson Savarino, Ignacio Rodríguez |
### Defender (7 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / deep | dribbles_succeeded, chances_created | 1239 | João Pedro Tchoca, Leandro Cabrera, Thiago Silva, Guilherme Garutti, Marlon Medranda |
| wide / deep | touches, successful_passes | 434 | Vukasin Djurdjevic, Imanol García de Albéniz, Jules Gaudin, Joel Bagan, Aboubaka Soumahoro |
| wide / middle | crosses_succeeeded, dribbled_past | 175 | José Carabalí, Ulises Coronel, Francisco Báez, Jayden Bogle, Gabriel Gudmundsson |
| wide / deep | successful_passes, successful_passes_accuracy | 171 | Kyle Walker-Peters, Pedro Velasco, Tomás Asta-Buruaga, Gonzalo Montiel, Mario Situm |
| wide / deep | matchstats.headers.tackles, duel_won | 123 | Franco Escobar, Maximiliano García, Léider Riascos, Juan Pertuz, Bruno Gutiérrez |
| wide / deep | blocked_shots, dribbled_past | 111 | Bryan Hernández, Alexandru Țîrlea, Deyovaisio Zeefuik, Ronaldo Junior, Javier Boñar |
| wide / deep | recoveries, matchstats.headers.tackles | 30 | Ridle Baku, Stick Castro, Lucas Soto, Juan Luis Alfaro, Milos Cvetkovic |

## Sınırlar
- Güncel sezon verisine dayanır; sezon başında roller az maçla belirlenir.
- Kümeler yumuşaktır: oyuncunun role ait olma olasılığı da saklanır; düşük olasılık "karma profil" demektir.
