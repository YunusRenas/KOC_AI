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
| ML: TF-IDF (harf 2-5 + kelime 1-2) + lojistik regresyon | 0.754 | 0.751 | 0.9667 | 1.0 | 0.93 |
| DL: multilingual-e5-small, ince ayar | 0.836 | 0.833 | 0.9667 | 1.0 | 10.73 |
| DL: multilingual-e5-small anlam vektörü (sabit) + lojistik regresyon | 0.750 | 0.739 | 0.9333 | 0.9333 | 10.83 |
| Topluluk: ML + DL ince ayar (olasılık ortalaması) | 0.839 | 0.835 | 0.9667 | 1.0 | 11.55 |

**Kazanan: ensemble_ml_dl** (ölçüt: test macro-F1, eşitlikte geliştirme isabeti, sonra hız).

Güven eşiği 0.0: test setinde soruların %100.0'i kabul edilir,
kabul edilenlerin %83.9'i doğru. Eşiğin altındaki sorularda asistan
"anlamadım" der ve en olası iki niyeti öneri olarak sunar. Eşik bilerek düşük tutuluyor (kullanıcı kararı
2026-11-02): kabul edilenlerin %95'i doğru olsun diye gereken eşik
0.85 olurdu ve asistan çok sık geri sorardı.

### Sınıf bazında (kazanan, test)
| Niyet | Kesinlik | Duyarlılık | F1 |
|---|---|---|---|
| player_profile | 0.76 | 0.97 | 0.85 |
| player_stats | 0.98 | 0.81 | 0.89 |
| player_injuries | 0.85 | 0.90 | 0.87 |
| player_goals | 0.90 | 0.86 | 0.88 |
| compare_players | 1.00 | 0.75 | 0.86 |
| find_players | 0.94 | 1.00 | 0.97 |
| similar_players | 0.88 | 0.95 | 0.92 |
| team_analysis | 0.54 | 0.76 | 0.63 |
| next_match | 0.97 | 0.82 | 0.89 |
| predict_match | 0.99 | 1.00 | 1.00 |
| watchlist_show | 0.97 | 0.93 | 0.95 |
| watchlist_add | 0.98 | 0.35 | 0.52 |
| watchlist_remove | 0.60 | 0.96 | 0.74 |
| tactical_advice | 0.81 | 0.53 | 0.64 |
| greeting_help | 0.98 | 1.00 | 0.99 |
| out_of_scope | 0.72 | 0.83 | 0.77 |

### Geliştirme setinde yanlış sınıflananlar (kazanan)
| No | Maskeli soru | Beklenen | Tahmin | Olasılık |
|---|---|---|---|---|
| 9 | `sence KULUPADI takimi nasil bir taktikle karsimiza cikacak` | team_analysis | tactical_advice | 0.757 |

## Sınırlar
- Öğretilen 16 niyetin dışındaki istekleri anlamaz; "kapsam dışı" ya da düşük güvenle "anlamadım" der.
- Şablonlardan üretilmiş veriyle eğitildi; gerçek kullanıcı soruları ve 👍/👎 geri bildirimiyle yeniden eğitilecek.
- Bir soruda birden çok istek varsa ("X'in yaşı ve sakatlıkları") tek niyet seçilir.
