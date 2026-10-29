# Model kartı: Asistan niyet modeli

Üretim: `python -m assistant.niyet`

## Ne yapar
Soruyu 16 niyetten birine ayırır (oyuncu profili, istatistik, sakatlık, gol dökümü,
karşılaştırma, oyuncu bulma, benzer oyuncu, takım analizi, sıradaki maç, maç tahmini, izleme listesi
göster/ekle/çıkar, taktik tavsiye, selam/yardım, kapsam dışı). Oyuncu ve kulüp adları önce
`assistant/varliklar.py` ile bulunup maskelenir; model isimleri değil soru kalıbını görür.
Dış hizmet yok, internet gerekmez.

## Veri
Şablonlardan üretilmiş Türkçe + İngilizce sorular (`assistant/veri_uret.py`), yazım hatası eklenmiş.
Eğitim: 6,400 örnek. Test: 1,920 örnek, **eğitimde hiç kullanılmayan şablonlardan** (cümle kalıbı
düzeyinde ayrım; aynı kalıbın varyasyonları teste sızmaz).
Geliştirme seti: kullanıcının 30 sorusu (`docs/asistan_gelistirme_seti.json`). Şablonlar yazılırken bu sorular
görüldüğü için bu sayı iyimserdir; asıl ölçüm kullanıcının yeni, görülmemiş sorularıyla yapılacak.

## Karşılaştırma
| Model | Test isabet | Test macro-F1 | Geliştirme isabet | Geliştirme ilk-2 | İşlemcide ms/soru |
|---|---|---|---|---|---|
| ML: TF-IDF (harf 2-5 + kelime 1-2) + lojistik regresyon | 0.705 | 0.705 | 1.0 | 1.0 | 3.98 |
| DL: multilingual-e5-small, ince ayar | 0.810 | 0.806 | 0.9667 | 0.9667 | 39.34 |
| DL: multilingual-e5-small anlam vektörü (sabit) + lojistik regresyon | 0.763 | 0.762 | 1.0 | 1.0 | 38.8 |
| Topluluk: ML + DL ince ayar (olasılık ortalaması) | 0.815 | 0.811 | 1.0 | 1.0 | 48.76 |

**Kazanan: ensemble_ml_dl** (ölçüt: test macro-F1, eşitlikte geliştirme isabeti, sonra hız).

Güven eşiği 0.0: test setinde soruların %100.0'i kabul edilir,
kabul edilenlerin %81.5'i doğru. Eşiğin altındaki sorularda asistan
"anlamadım" der ve en olası iki niyeti öneri olarak sunar.

### Sınıf bazında (kazanan, test)
| Niyet | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|
| player_profile | 0.62 | 0.96 | 0.75 |
| player_stats | 0.71 | 0.85 | 0.77 |
| player_injuries | 0.82 | 0.84 | 0.83 |
| player_goals | 0.99 | 0.75 | 0.85 |
| compare_players | 1.00 | 0.98 | 0.99 |
| find_players | 0.89 | 0.87 | 0.88 |
| similar_players | 0.97 | 0.98 | 0.98 |
| team_analysis | 0.47 | 0.80 | 0.59 |
| next_match | 1.00 | 0.74 | 0.85 |
| predict_match | 1.00 | 1.00 | 1.00 |
| watchlist_show | 0.96 | 1.00 | 0.98 |
| watchlist_add | 1.00 | 0.38 | 0.55 |
| watchlist_remove | 0.61 | 0.96 | 0.74 |
| tactical_advice | 0.93 | 0.57 | 0.71 |
| greeting_help | 0.98 | 0.98 | 0.98 |
| out_of_scope | 0.87 | 0.38 | 0.52 |

### Geliştirme setinde yanlış sınıflananlar (kazanan)
| No | Maskeli soru | Beklenen | Tahmin | Olasılık |
|---|---|---|---|---|
| — | — | — | — | — |

## Sınırlar
- Öğretilen 16 niyetin dışındaki istekleri anlamaz; "kapsam dışı" ya da düşük güvenle "anlamadım" der.
- Şablonlardan üretilmiş veriyle eğitildi; gerçek kullanıcı soruları ve 👍/👎 geri bildirimiyle yeniden eğitilecek.
- Bir soruda birden çok istek varsa ("X'in yaşı ve sakatlıkları") tek niyet seçilir.
