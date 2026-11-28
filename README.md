# KOÇ AI

Futbol analiz ve scout uygulaması: FastAPI + PostgreSQL arka uç (`backend/`), React + Vite arayüz (`frontend/`).

## İlk kurulum / giriş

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

### Ortam bayrakları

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
