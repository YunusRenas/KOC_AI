# KOÇ AI

> **Futbol koçları için scout, rakip analizi ve taktik asistanı.** 30 ligin verisini toplar, makine öğrenmesi
> modelleriyle işler ve koça gerekçeli, anlaşılır cevaplar verir. Arayüz Türkçe ve İngilizcedir.

**Durum: geliştirme sürüyor.** Çekirdek özellikler yerelde çalışıyor; sunucu kurulumu ve yayın aşaması devam ediyor.

**EN:** Scouting, opponent analysis and tactics assistant for football coaches: a data pipeline covering 30 leagues,
ML models for player value, similarity, injury risk and match prediction, a rule-based tactics engine and a
self-hosted Turkish/English question-answering assistant. FastAPI + PostgreSQL + React. Work in progress.

## Neler yapıyor?

- **Oyuncu arama ve keşif:** filtreleme, oyuncu profili, ısı haritası, 12 aylık yüzdelikler, benzer oyuncular, karşılaştırma
- **Rakip analizi:** diziliş, oyun yapısı, güçlü/zayıf yönler, eksik oyuncular, maç tahmini
- **Taktik motoru:** YAML ile yazılmış kural kitabı; her öneri rakamlı gerekçesi ve güven notuyla gelir
- **Asistan:** serbest metin soruları kendi niyet modelimizle anlar; dış LLM servisi kullanmaz
- **Brifing ve izleme listesi:** takip edilen oyuncu ve takımlardaki değişiklikler için uyarılar
- **Koç hesapları:** oturum, roller, yönetici sayfaları, sistem sağlığı

## Mimari

```mermaid
flowchart LR
    K[Kaggle / Transfermarkt / FotMob / Bundesliga] --> I[ingest: toplama ve önbellek]
    I --> P[(Parquet)]
    P --> E[Oyuncu ve kulüp eşleştirme]
    E --> D[(PostgreSQL)]
    D --> M[ML modelleri]
    M --> D
    D --> A[FastAPI]
    T[Taktik motoru ve asistan] --> A
    A --> R[React arayüzü]
```

| Katman | Teknolojiler |
|---|---|
| Arka uç | Python 3.12, FastAPI, PostgreSQL 17, DuckDB, Parquet |
| Makine öğrenmesi | LightGBM, scikit-learn, lifelines, PyTorch, Transformers |
| Arayüz | React 19, Vite, Tailwind CSS, TanStack Query, Recharts, i18next |
| Altyapı | Docker Compose, Caddy, GitHub Actions |

## Modeller ve sonuçlar

Maç, değer, potansiyel ve sakatlık modelleri zamana göre bölünür: geçmişle eğitilir, sonraki sezonlarda test edilir.
Her modelin sınırları model kartında yazılıdır.

| Problem | Yöntem | Test sonucu | Baz | Kart |
|---|---|---|---|---|
| Piyasa değeri | LightGBM | ortalama hata ×1,86 | ×2,72 | [market_value](docs/models/market_value.md) |
| Sakatlık riski (365 gün) | Cox regresyonu | AUC 0,704 | 0,613 | [injury_risk](docs/models/injury_risk.md) |
| Maç sonucu | Dixon-Coles + Elo | log-loss 1,018 | 1,074 | [match_prediction](docs/models/match_prediction.md) |
| Potansiyel (23 yaş altı) | LightGBM | Spearman 0,331 | 0,213 | [potential](docs/models/potential.md) |
| Benzer oyuncu (forvet, ilk 5'te aynı alt mevki) | PCA + kosinüs | %78,8 | %33,9 | [similarity](docs/models/similarity.md) |
| Soru niyeti (16 sınıf) | TF-IDF + e5-small topluluğu | macro-F1 0,809 | 0,778 (yalnız TF-IDF) | [intent](docs/models/intent.md) |

**Karmaşık model her zaman kazanmadı.** Benzer oyuncu için PCA yerine autoencoder denendi. Karar kuralı deneyden önce
kondu; 20 oyunculuk kör değerlendirmede PCA 10, autoencoder 7 oy aldı (3 eşit) ve PCA kaldı.
Ayrıntı: [dl_deneyi](docs/models/dl_deneyi.md).

## Proje yapısı

```
backend/ingest/      veri toplama, eşleştirme, yükleme
backend/features/    Elo, lig gücü, oyuncu profilleri
backend/ml/          modeller ve deneyler
backend/taktik/      kural motoru ve kural kitabı
backend/assistant/   soru anlama ve cevaplama
backend/hesap/       hesaplar ve oturumlar
backend/legacy/      ilk sürümden kalan betikler
frontend/            React arayüzü
deploy/              sunucu kurulumu ve yedekleme
docs/                model kartları, tasarımlar, kılavuzlar
```

## İlk kurulum / giriş

Toplanan veri ve eğitilmiş model dosyaları repoda yoktur; boş veritabanıyla uygulama açılır ama sayfalar veri göstermez.
Veri toplama: [`backend/ingest/README.md`](backend/ingest/README.md).

Önce bağımlılıkları kur, `backend/.env.example` dosyasını `backend/.env` olarak kopyala ve veritabanı bilgilerini yaz:

```bash
pip install -r backend/requirements-dev.txt
cd frontend && npm install
```

Uygulamadaki her uç oturum ister; hesaplar yalnız yönetici tarafından açılır (kayıt ekranı yok).

1. Veritabanı şemasını kur ya da güncelle (`backend/` klasöründen):

   ```bash
   python migrate.py
   ```

   Migration `024` şifresi kullanılamaz bir `yonetici` hesabı açar.

2. Yöneticiye geçici şifre ver (`backend/` klasöründen). Şifre bir kez ekrana yazılır, saklanmaz:

   ```bash
   python -m hesap.cli gecici-sifre yonetici
   ```

   Aynı komut şifresini unutan herhangi bir hesap için de kullanılır (o hesabın oturumları kapanır).

3. API'yi (`uvicorn api:app --port 8000`, `backend/` klasöründen; Windows'ta `--reload` olmadan) ve arayüzü
   (`npm run dev`, `frontend/` klasöründen) başlat, `/giris` sayfasından `yonetici` ve geçici şifreyle gir.
   İlk girişte yeni şifre belirlemek zorunludur; giriş sayfasında seçilen dil hesaba yazılır.

4. Koç hesapları arayüzde **Hesaplar** sayfasından açılır; her yeni hesap geçici şifreyle başlar ve ilk girişte
   şifresini değiştirir.

Oturum 30 gün kullanılmazsa düşer; her kullanımda süre yeniden 30 güne uzar.

#### Ortam bayrakları

| Bayrak | Varsayılan | Etki |
| --- | --- | --- |
| `ESKI_ARAYUZ` (arka uç) | `1` | Eski v1/sportmonks uçları. `0` ise eski router'lar hiç bağlanmaz, kalan eski uçlar 404 döner. |
| `KOC_SUNUCU` (arka uç) | `0` | Sunucu (üretim) kipi: `1` ise oturum çerezi yalnız HTTPS'te gönderilir (`Secure`), API belgeleri (`/docs`) kapanır. |
| `VITE_ESKI_ARAYUZ` (arayüz, derleme anında) | `1` | `0` ile derlenince `/eski` sayfası pakete girmez. |

## First setup / login (EN)

Run `python migrate.py`, then `python -m hesap.cli gecici-sifre yonetici` (both from `backend/`), start the API and
the UI, and log in at `/giris` as `yonetici` with the printed temporary password; the first login forces a password
change. Flags: `ESKI_ARAYUZ` (default 1), `KOC_SUNUCU` (default 0), `VITE_ESKI_ARAYUZ` (default 1).

## Sunucuya kurulum ve kılavuzlar / Server setup and guides

- Sunucu kurulumu (Oracle ücretsiz ARM + Docker + DuckDNS): [`docs/kurulum/sunucu.md`](docs/kurulum/sunucu.md) (EN: [`server.md`](docs/kurulum/server.md))
- Yönetici bakımı (yedekten dönme, şifre sıfırlama, gönderim hatası, Oracle boşta geri alma): [`docs/kurulum/bakim.md`](docs/kurulum/bakim.md)
- Koç kılavuzu: [`docs/kilavuz/koc.md`](docs/kilavuz/koc.md) (EN: [`coach.md`](docs/kilavuz/coach.md))

## Testler

```bash
cd backend && pytest -q      # tam sonuç için çalışan ve migrate edilmiş bir veritabanı gerekir
cd frontend && npm test
```

## Veri hakkında

Proje ticari değildir. Veriler ilgili kaynaklara aittir; kaynak seçimi ve erişim kuralları
[`docs/veri_kaynaklari.md`](docs/veri_kaynaklari.md) dosyasındadır.
