# Model kartı: Sakatlık şiddeti (beklenen gün)

`python -m ml.injury_severity`

## Ne yapar
Bir sakatlık oluştuğunda oyuncunun kaç gün sahalardan uzak kalacağını tahmin eder ve tek sayı
yerine aralık verir (çeyrekler arası: p25–p75) + ciddi (28+ gün) olma olasılığı.

## Veri ve bölme
Transfermarkt sakatlık geçmişi (hastalıklar hariç). Zamana göre: eğitim < 2022-07-01,
doğrulama 2022-07-01 – 2023-07-01 (yöntem seçimi), test ≥ 2023-07-01
(21,458 sakatlık, sadece raporlama).

## Yöntem seçimi
Doğrulama ortalama mutlak hatası: dağılım tablosu 27.42 gün,
LightGBM 27.17 gün. Seçilen: **Bölge × tür dağılım tablosu** (LightGBM doğrulamada %2'den fazla iyileştirme sağlamadı; daha basit ve belirsizliği gösteren yöntem seçildi).

## Test sonuçları
| | Dağılım tablosu (bölge × tür ortancası) | LightGBM (+ yaş, geçmiş) |
|---|---|---|
| Ortalama mutlak hata (gün) | 27.65 | 27.17 |
| Ortanca mutlak hata (gün) | 11.0 | 11.25 |
| Doğru şiddet sınıfı (UEFA) | 53.2% | 54.4% |

**Bulgu:** Sakatlık süresini neredeyse tamamen vücut bölgesi ve tür belirliyor; yaş ve sakatlık
geçmişi bu veride ölçülebilir katkı yapmıyor. Veri büyüdükçe (tüm ligler) karşılaştırma
her eğitimde otomatik tekrarlanır.

## LightGBM özellik önemi (kazanç)
| Özellik | Pay |
|---|---|
| category | 41.0% |
| body_part | 19.2% |
| prior_mean_days | 14.0% |
| days_since_prev | 7.1% |
| age | 6.1% |
| prior_injuries | 4.6% |
| height_cm | 4.2% |
| position | 1.5% |
| prior_severe | 1.3% |
| prior_same_part | 1.0% |
| prior_surgeries | 0.1% |

## Sınırlar
- Sakatlık geçmişi sadece bugün kadrolarda olan oyuncular için toplandı (hayatta kalan yanlılığı).
- "Ayak bileği sakatlığı" gibi türü belirtilmemiş kayıtlarda aralık geniş.
- Alt liglerde sakatlıklar eksik kaydedilebiliyor.
