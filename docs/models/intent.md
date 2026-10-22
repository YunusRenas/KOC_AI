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
| ML: TF-IDF (harf 2-5 + kelime 1-2) + lojistik regresyon | 0.741 | 0.720 | 1.0 | 1.0 | 4.1 |
| DL: multilingual-e5-small, ince ayar | 0.825 | 0.818 | 0.9667 | 0.9667 | 64.54 |
| DL: multilingual-e5-small anlam vektörü (sabit) + lojistik regresyon | 0.816 | 0.815 | 0.9333 | 0.9667 | 19.31 |
| Topluluk: ML + DL ince ayar (olasılık ortalaması) | 0.830 | 0.824 | 0.9667 | 1.0 | 69.4 |

**Kazanan: ensemble_ml_dl** (ölçüt: test macro-F1, eşitlikte geliştirme isabeti, sonra hız).

Güven eşiği 0.0: test setinde soruların %100.0'i kabul edilir,
kabul edilenlerin %83.0'i doğru. Eşiğin altındaki sorularda asistan
"anlamadım" der ve en olası iki niyeti öneri olarak sunar.

### Sınıf bazında (kazanan, test)
| Niyet | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|
| player_profile | 0.93 | 0.90 | 0.92 |
| player_stats | 0.90 | 0.95 | 0.93 |
| player_injuries | 0.95 | 1.00 | 0.98 |
| player_goals | 0.99 | 0.97 | 0.98 |
| compare_players | 0.98 | 1.00 | 0.99 |
| find_players | 0.92 | 0.98 | 0.95 |
| similar_players | 1.00 | 0.97 | 0.99 |
| team_analysis | 0.54 | 0.67 | 0.60 |
| next_match | 0.64 | 0.52 | 0.57 |
| predict_match | 0.98 | 1.00 | 0.99 |
| watchlist_show | 0.97 | 0.97 | 0.97 |
| watchlist_add | 0.52 | 0.82 | 0.64 |
| watchlist_remove | 0.54 | 0.24 | 0.33 |
| tactical_advice | 0.86 | 0.60 | 0.71 |
| greeting_help | 0.93 | 0.98 | 0.96 |
| out_of_scope | 0.66 | 0.71 | 0.69 |

### Geliştirme setinde yanlış sınıflananlar (kazanan)
| No | Maskeli soru | Beklenen | Tahmin | Olasılık |
|---|---|---|---|---|
| 29 | `OYUNCUADI oyuncusnun isi haritasini cikar` | out_of_scope | watchlist_remove | 0.607 |

## Sınırlar
- Öğretilen 16 niyetin dışındaki istekleri anlamaz; "kapsam dışı" ya da düşük güvenle "anlamadım" der.
- Şablonlardan üretilmiş veriyle eğitildi; gerçek kullanıcı soruları ve 👍/👎 geri bildirimiyle yeniden eğitilecek.
- Bir soruda birden çok istek varsa ("X'in yaşı ve sakatlıkları") tek niyet seçilir.
