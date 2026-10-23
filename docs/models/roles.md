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
| central / advanced | successful_passes, dispossessed | 714 | Brandon Bokangu, Lucas Beltrán, Federico Bonazzoli, Harry Kane, Dayro Moreno |
| wide / advanced | dribbles_succeeded, assists | 421 | Jack Grealish, Bautista Merlini, Adrián Embarba, Leandro Trossard, Juan Cruz Policella |
| wide / advanced | touches_opp_box, assists | 319 | Thiago Aguirre, Monju Momuluh, Natanael Guzmán, Xavello Druiventak, Rayan |
| wide / middle | touches_opp_box, ShotsOnTarget | 130 | Stefan Kutschke, Elvis Patta, Hancel Batalla, Mehdi Léris, Lander Astiazaran |
### Midfield (5 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / middle | matchstats.headers.tackles, interceptions | 859 | Raniele, Iker Muñoz, Óscar Romero, Gabriel Cortez, Yayo |
| central / middle | poss_won_att_3rd_team_title, recoveries | 686 | Konstantinos Fortounis, Amine Hemia, Mats Pannewig, Koke, Isco |
| wide / middle | dribbles_succeeded, fouls | 167 | Frank Ronstadt, Léon Bell, Jonathan Silva, Samuele Angori, Francesco Zampano |
| wide / advanced | chances_created, touches | 47 | Yusuf Yazıcı, Aleksandar Katai, Ignacio Tapia, Silviu Balaure, Stavros Pnevmonidis |
| central / middle | successful_passes, fouls | 29 | Josué, Raúl Cabral, Martin Ødegaard, Tiago Dantas, Alexis Fariña |
### Defender (7 rol, BIC ile)
| Konum | Öne çıkan | Oyuncu | Örnekler |
|---|---|---|---|
| central / deep | dribbles_succeeded, chances_created | 1218 | Ethan Pinnock, Gonzalo Escudero, Mateus Lusuardi, Nobel Mendy, John Egan |
| wide / deep | duel_won, matchstats.headers.tackles | 292 | Ayberk Karapo, Orlando Herrera, Juan Iglesias, Alcides Benítez, Jeremy Ngakia |
| wide / deep | successful_passes_accuracy, successful_passes | 238 | Kenji-Van Boto, Ryan Manning, Allan Linguet, David Raum, Oliver Sonne |
| wide / deep | recoveries, touches | 180 | Alphonso Davies, Carlos Castro, Alex Freeman, Lucas Soto, Nikola Djuricic |
| wide / middle | crosses_succeeeded, dribbled_past | 176 | Lasse Rosenboom, José Carabalí, Luis Palacios, Tiago Gonçalves, Tommaso Augello |
| wide / deep | aerials_won_percent, blocked_shots | 108 | Kerim Çalhanoğlu, Robert Sălceanu, Jordi Osei-Tutu, Calixte Ligue, Mateo Puerta |
| wide / deep | dribbled_past, crosses_succeeeded | 71 | Michal Karbownik, Viti Rozada, Juan Infante, Mads Pedersen, Ronaldo Junior |

## Sınırlar
- Güncel sezon verisine dayanır; sezon başında roller az maçla belirlenir.
- Kümeler yumuşaktır: oyuncunun role ait olma olasılığı da saklanır; düşük olasılık "karma profil" demektir.
