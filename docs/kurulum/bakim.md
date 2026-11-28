# KOÇ AI bakım rehberi (yönetici için)

Kurulum için: [sunucu.md](sunucu.md). Komutlar, aksi belirtilmedikçe sunucuda `/srv/kocai` klasöründe çalışır
(`ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<sunucu-ip>` ile bağlanın) ve `docker compose -f compose.sunucu.yml`
kullanır.

## Sistem sayfası: önce buraya bakın

Yönetici olarak `https://<alt-alan>.duckdns.org/yonetim/sistem`. Sayfa şunları gösterir: son gönderim, son günlük
güncelleme, son yedek, disk, aktif hesap sayısı, son 24 saat hata. Uyarı çıkma koşulları:

| Konu | Ne zaman uyarır |
| --- | --- |
| Yedek | Son yedek başarısız ya da 36 saatten eski |
| Gönderim | Son gönderim 8 günden eski (haftalık gönderim kaçmış) |
| Günlük güncelleme | Son güncelleme 24 saatten eski (`GUNLUK_SUNUCUDA=0` iken sunucuda hiç çalışmaz: uyarı beklenir) |
| Disk | Doluluk %90 ve üstü |
| Hatalar | Son 24 saatte hata var |

Haftalık gönderim yalnız evdeki bilgisayar açık ve oturum açıkken çalışır. Bir hafta kaçarsa uygulama eski veriyle
çalışmaya devam eder; bilgisayarı açıp oturum açınca görev kaldığı yerden sürer (bkz. sunucu.md 13. adım). Tarama
tamamlanıp yalnız gönderim başarısız olduysa, sonraki oturum açılışında tarama atlanır ve yalnız gönderim yeniden
denenir.

## Gönderim hatasını okuma

1. Sistem sayfasında "Son gönderim" Başarısız ya da Kısmi ise kartın altındaki iletiyi okuyun (hangi adımın
   başarısız olduğunu söyler, aşağıdaki tabloya bakın); "Son başarılı" en son başarılı gönderimin zamanıdır.
   "Son hatalar" listesine de bakın.
2. Evde ayrıntılı günlük: `backend\data_lake\logs\gonderim_<YYYYAAGG_SSDD>.log` (en yeni tarihli dosya).
   Hata satırları `ERROR` ile başlar; sunucudaki yüklemenin çıktısı da buraya yazılır.
3. Haftalık görevin kendi günlüğü: `backend\data_lake\logs\haftalik_gorev_<tarih>.log` (tarama aşaması).
4. Sunucu tarafı: yükleme günlüğü `/srv/kocai/loglar/yukle_<paket>.log` (son 10 tutulur) ve
   `docker compose -f compose.sunucu.yml logs --tail 100 backend`.

Ev ile sunucu arasındaki bağlantı yükleme sırasında koparsa (zaman aşımı, oturum kapatma) sunucudaki yükleme yine
sonuna kadar sürer; evdeki günlük o zaman başarısız der, gerçek sonuç Sistem sayfasında ve sunucu günlüğündedir.

İletinin başındaki adım adı:

| İleti | Durum | Anlamı |
| --- | --- | --- |
| `paket_eksik`, `kod_denetimi`, `hazirla` | Başarısız | Paket bozuk/eksik ya da kod arşivinin sha256'sı tutmadı. Canlı veri değişmedi. Gönderimi yeniden başlatın. |
| `deploy_esitleme`, `derleme`, `migrations_kopyalama` | Başarısız | Yeni kod kurulamadı; önceki kod geri kondu, canlı veri ve uygulama değişmedi. |
| `core_seviyesi_uyumsuz`, `sayim_uyumsuz`, `sha256 ...` vb. | Başarısız | `core` değişimi denetimden geçmedi; canlı veri değişmedi. |
| `baslatma`, `hesap_yedegi`, `hesap_gecisi`, `kod_onayi`, `olay_uretimi` | Kısmi | Yeni veri yüklendi, bu adım (ve sonrakiler) yapılmadı. Aşağıya bakın. |
| `beklenmeyen_hata` | Başarısız/Kısmi | Betik beklenmedik bir komutta durdu; sunucu günlüğüne bakın. |

Kısmi durumda: sorunu günlükten giderin, sonra gönderimi yeniden başlatın (`python -m dagitim.gonder`). Kod onayı
yapılmadığı için kod yeniden gönderilir; yedek, hesap geçişleri ve olay üretimi yeniden denenir. Hesap geçişi
başarısızsa elle de çalıştırılabilir (aşağıda "Hesap geçişleri").

Sık nedenler ve çözümleri:

- **Bağlantı/zaman aşımı (ssh/scp hatası):** internet ya da sunucu IP'si. `ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<sunucu-ip>`
  elle çalışıyor mu? Çalışıyorsa gönderimi yeniden başlatın: `python -m dagitim.gonder` (`backend` klasöründe).
  Gönderim güvenle tekrarlanabilir; sunucudaki canlı veri yalnız yükleme tamamen başarılı olunca değişir.
- **"Ayar hatası: SUNUCU_SSH tanımlı değil":** evdeki `backend/.env` içinde `SUNUCU_SSH` yok.
- **Sahiplik hatası (`hazirla.sh` iletisi):** sunucuda mesajdaki `sudo chown -R ...` komutunu çalıştırın.
- **Disk dolu:** Sistem sayfasında Disk bölümüne bakın. Kodlu her başarılı yüklemeden sonra `docker image prune -f`
  kendiliğinden çalışır (elle de çalıştırılabilir); `/srv/kocai/veri/gelen/` altında yalnız son 2 paket tutulur.
- **Kod derlenemedi (`derleme`):** derleme `core` değişiminden önce yapılır; başarısızsa yükleme önceki kodu geri
  koyar, canlı veri değişmez, eski sürüm çalışmaya devam eder; ayrıntı sunucu günlüğünde.

## Yedek ve yedekten geri dönme (`hesap`)

Sunucuda her gün 03:00'te `hesap` şeması (hesaplar, oturumlar, izleme listeleri, asistan soruları, çalışma
kayıtları) `/srv/kocai/yedek/hesap_<YYYYAAGG>.dump` olarak yedeklenir; son 7 gün tutulur. Her haftalık gönderimde
bu dosyalar evdeki `backend\data_lake\sunucu_yedek\` klasörüne de çekilir (sunucu kaybolursa ev kopyası kalır).
`core` (oyuncu verisi) yedeklenmez: her hafta evden yeniden gönderilir.

Anlık yedek almak için: `docker compose -f compose.sunucu.yml exec yedek bash /deploy/yedek.sh --bir-kez`

### Geri yükleme

Sunucu sağlamsa ve yalnız hesap verisi bozulduysa. Dosya adını seçin (örn. `hesap_20261128.dump`):

```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml stop backend
docker compose -f compose.sunucu.yml exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < yedek/hesap_20261128.dump
docker compose -f compose.sunucu.yml start backend
docker compose -f compose.sunucu.yml exec backend python migrate.py --iz hesap
```

Neden bu sırayla: uygulama çalışırken şema silinip yeniden yazılırsa yarım veri görülür; bu yüzden önce durdurulur.
Son komut, yedeğin alındığı günden sonra eklenmiş hesap geçişleri varsa (`--durum` ile bakılabilir:
`python migrate.py --iz hesap --durum`) uygular. Bu yedeğin tarihinden sonraki hesap değişiklikleri (yeni
hesaplar, izleme listesi) kaybolur.

Yedek dosyası sunucuda yoksa evdeki kopyayı önce gönderin:
`scp -i $HOME\.ssh\kocai_ed25519 backend\data_lake\sunucu_yedek\hesap_20261128.dump ubuntu@<sunucu-ip>:/srv/kocai/yedek/`
(dosya sahibi `KOC_UID` kullanıcısı olmayabilir; geri yükleme için okunabilir olması yeterlidir).

## Şifre sıfırlama

- Arayüzden (tercih): yönetici olarak **Hesaplar** sayfasında kişinin satırından **Şifre sıfırla**; geçici şifre bir
  kez gösterilir, kişiye iletin. Kişinin açık oturumları kapanır, ilk girişte yeni şifre belirler.
- Yönetici kendi şifresini unuttuysa (sunucuda):
  ```bash
  docker compose -f compose.sunucu.yml exec backend python -m hesap.cli gecici-sifre yonetici
  ```
  Aynı komut herhangi bir kullanıcı adı için de çalışır.

## Hesap geçişleri (`migrate.py --iz hesap`)

Kod haftalık paketle geldiğinde yükleme, yeni kod başladıktan sonra önce bir `hesap` yedeği alır
(`yedek.sh --bir-kez`, `/srv/kocai/yedek/hesap_<tarih>.dump`), sonra bekleyen hesap geçişlerini kendiliğinden uygular.
Yedek alınamazsa geçişler uygulanmaz. Geçiş başarısız olursa Sistem sayfasında "Son gönderim" Kısmi olur
(`hesap_gecisi: ...`); sorunu giderip gönderimi yeniden başlatın ya da geçişleri elle uygulayın:

```bash
docker compose -f compose.sunucu.yml exec backend python migrate.py --iz hesap
```

Elle uyguladıysanız kod sürümü bir sonraki gönderimde onaylanır (kod yeniden gönderilir, sorun değil). Geçiş veriyi
bozduysa yukarıdaki "Geri yükleme" ile geçişten hemen önce alınan yedeğe dönün.

Durumu görmek için `--durum` ekleyin (`✓` uygulanmış, `·` bekliyor). Sunucuda `python migrate.py` (bayraksız) da
zaten yalnız hesap izini uygular; `core` geçişleri sunucuda çalışmaz, `core` ev bilgisayarından gelir.

## Oracle: boştaki makinenin geri alınması

Oracle, Always Free makinelerden uzun süre boşta kalanları geri alabilir: CPU, ağ ve bellek kullanımının p95 değeri
7 gün boyunca %20'nin altında kalırsa makine geri alınma adayı olur (26 Kasım 2026 araştırması; Oracle'ın güncel
koşullarına mutlaka bakın, değişebilir).

Ne yapmalı:

- Oracle'dan gelen e-postaları (kayıt e-postanız) okuyun; geri alma öncesi uyarı gönderilebilir.
- Makineyi kullanımda tutun: uygulama ve gece yedeği bir miktar etkinlik üretir, ama yeterli olmayabilir.
  Uyarı gelirse Oracle'ın önerdiği yolu izleyin (ör. makineyi yeniden başlatmak ya da kullanım artırmak).
- Geri alındıysa: yeni bir makine oluşturup [sunucu.md](sunucu.md)'yi baştan uygulayın (aynı reserved IP'yi yeniden
  bağlayabiliyorsanız DuckDNS'i değiştirmeniz gerekmez). `hesap` verisini evdeki en son yedekten (yukarıdaki geri
  yükleme komutu, `backend\data_lake\sunucu_yedek\`) yükleyin, sonra `python -m dagitim.gonder` ile `core`, modeller ve
  kodu yeniden gönderin. Haftalık gönderim yedekleri ev bilgisayarına çektiği için en çok bir haftalık hesap
  değişikliği kaybolur.

## Güncelleme ve kod sürümü

Kod, haftalık paketle kendiliğinden gelir (evdeki çalışma ağacı temizse; `python -m dagitim.gonder --kodsuz` kodu
atlar). Sistem sayfasında "Kod sürümü" sunucudaki sürümü gösterir. Evde commit edilmemiş değişiklik varsa kod
paketi eklenmez.
