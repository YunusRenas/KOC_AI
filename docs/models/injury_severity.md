# Model kartı: Sakatlık şiddeti (beklenen gün)

`python -m ml.injury_severity`

## Ne yapar
Bir sakatlık oluştuğunda oyuncunun kaç gün sahalardan uzak kalacağını tahmin eder ve tek sayı
yerine aralık verir (çeyrekler arası: p25–p75) + ciddi (28+ gün) olma olasılığı.

## Veri ve bölme
Transfermarkt sakatlık geçmişi (hastalıklar hariç). Zamana göre: eğitim < 2022-07-01,
doğrulama 2022-07-01 – 2023-07-01 (yöntem seçimi), test ≥ 2023-07-01
(4,981 sakatlık, sadece raporlama).

## Yöntem seçimi
Doğrulama ortalama mutlak hatası: dağılım tablosu 22.68 gün,
LightGBM 22.46 gün. Seçilen: **Bölge × tür dağılım tablosu** (LightGBM doğrulamada %2'den fazla iyileştirme sağlamadı; daha basit ve belirsizliği gösteren yöntem seçildi).

## Test sonuçları
| | Dağılım tablosu (bölge × tür ortancası) | LightGBM (+ yaş, geçmiş) |
|---|---|---|
| Ortalama mutlak hata (gün) | 23.87 | 24.0 |
| Ortanca mutlak hata (gün) | 10.0 | 10.2 |
| Doğru şiddet sınıfı (UEFA) | 52.3% | 53.7% |

**Bulgu:** Sakatlık süresini neredeyse tamamen vücut bölgesi ve tür belirliyor; yaş ve sakatlık
geçmişi bu veride ölçülebilir katkı yapmıyor. Veri büyüdükçe (tüm ligler) karşılaştırma
her eğitimde otomatik tekrarlanır.

## LightGBM özellik önemi (kazanç)
| Özellik | Pay |
|---|---|
| body_part | 21.0% |
| category | 20.6% |
| prior_mean_days | 15.2% |
| age | 12.6% |
| days_since_prev | 12.5% |
| height_cm | 6.7% |
| prior_injuries | 5.6% |
| position | 2.2% |
| prior_severe | 1.9% |
| prior_same_part | 1.5% |
| prior_surgeries | 0.0% |

## Sınırlar
- Sakatlık geçmişi sadece bugün kadrolarda olan oyuncular için toplandı (hayatta kalan yanlılığı).
- "Ayak bileği sakatlığı" gibi türü belirtilmemiş kayıtlarda aralık geniş.
- Alt liglerde sakatlıklar eksik kaydedilebiliyor.
