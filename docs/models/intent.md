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
| ML: TF-IDF (harf 2-5 + kelime 1-2) + lojistik regresyon | 0.779 | 0.778 | 0.9667 | 1.0 | 1.0 |
| DL: multilingual-e5-small, ince ayar | 0.823 | 0.802 | 0.9667 | 1.0 | 12.05 |
| DL: multilingual-e5-small anlam vektörü (sabit) + lojistik regresyon | 0.792 | 0.776 | 0.9333 | 0.9667 | 12.6 |
| Topluluk: ML + DL ince ayar (olasılık ortalaması) | 0.830 | 0.809 | 0.9667 | 1.0 | 11.98 |

**Kazanan: ensemble_ml_dl** (ölçüt: test macro-F1, eşitlikte geliştirme isabeti, sonra hız).

Güven eşiği 0.0: test setinde soruların %100.0'i kabul edilir,
kabul edilenlerin %83.0'i doğru. Eşiğin altındaki sorularda asistan
"anlamadım" der ve en olası iki niyeti öneri olarak sunar. Eşik bilerek düşük tutuluyor (kullanıcı kararı
2026-11-02): kabul edilenlerin %95'i doğru olsun diye gereken eşik
0.8 olurdu ve asistan çok sık geri sorardı.

### Sınıf bazında (kazanan, test)
| Niyet | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|
| player_profile | 0.62 | 0.83 | 0.71 |
| player_stats | 0.85 | 0.96 | 0.90 |
| player_injuries | 0.96 | 0.86 | 0.91 |
| player_goals | 0.98 | 1.00 | 0.99 |
| compare_players | 1.00 | 1.00 | 1.00 |
| find_players | 0.90 | 0.86 | 0.88 |
| similar_players | 0.99 | 0.80 | 0.88 |
| team_analysis | 0.65 | 0.79 | 0.71 |
| next_match | 0.85 | 0.99 | 0.92 |
| predict_match | 1.00 | 1.00 | 1.00 |
| watchlist_show | 0.98 | 0.94 | 0.96 |
| watchlist_add | 0.00 | 0.00 | 0.00 |
| watchlist_remove | 0.50 | 1.00 | 0.67 |
| tactical_advice | 0.98 | 0.73 | 0.84 |
| greeting_help | 0.97 | 1.00 | 0.98 |
| out_of_scope | 0.70 | 0.52 | 0.60 |

### Geliştirme setinde yanlış sınıflananlar (kazanan)
| No | Maskeli soru | Beklenen | Tahmin | Olasılık |
|---|---|---|---|---|
| 7 | `avrupada en cok kosan takim kim ve avrupada en cok kosan takimlarin siralamasi ortalama olarak ver` | team_analysis | out_of_scope | 0.798 |

## Sınırlar
- Öğretilen 16 niyetin dışındaki istekleri anlamaz; "kapsam dışı" ya da düşük güvenle "anlamadım" der.
- Şablonlardan üretilmiş veriyle eğitildi; gerçek kullanıcı soruları ve 👍/👎 geri bildirimiyle yeniden eğitilecek.
- Bir soruda birden çok istek varsa ("X'in yaşı ve sakatlıkları") tek niyet seçilir.
