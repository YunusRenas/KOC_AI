# Model kartı: Potansiyel (23 yaş altı, 2 yıllık değer artışı)

`python -m ml.potential`

## Ne yapar
23 yaş ve altı oyuncunun piyasa değerinin 2 yıl içinde kaç katına çıkacağını tahmin eder;
aynı yaş grubundaki oyunculara göre potansiyel yüzdelik dilimi verir.

## Veri ve bölme
Her 1 Temmuz anlık görüntüsü (Kaggle ligleri), değeri ≥ 25,000 €. Etiket: 1–2 yıl sonraki son değerleme.
Eğitim 2014–2021 (12,188), test 2022–2024 (3,911).

## Sonuçlar (test)
| | LightGBM | Baz: yaşa göre ortanca artış |
|---|---|---|
| Spearman sıra korelasyonu | **0.3277** | 0.2131 |
| log10 MAE | **0.3425** | 0.3475 |
| İlk %10 isabeti (gerçekte en çok değerlenen %25'te) | **54.1%** | 40.4% |

Rastgele seçimde "ilk %10 isabeti" %25 olurdu.

## Sınırlar
- Piyasa değeri artışı = potansiyelin vekili; gerçek gelişim (beceri) değil, piyasanın algısı.
- Değeri çok düşük (25 bin € altı) oyuncular hariç; alt liglerin en genç oyuncuları bu yüzden eksik kalabilir.
- Hayatta kalma: 2 yıl sonra değerlemesi olmayan (futbolu bırakan, kayıt dışı lige giden) oyuncular etiketlenemez.

Bugün puanlanan genç oyuncu: 1,509.
