# KOÇ AI sunucu kurulumu (yönetici için, adım adım)

İngilizce sürüm: [server.md](server.md). Kurulum bittikten sonra bakım işleri için: [bakim.md](bakim.md).

Amaç: uygulamayı ücretsiz bir sunucuda (Oracle Cloud Always Free) herkesin tarayıcıdan açabileceği şekilde yayınlamak.
Ağır iş (veri tarama, model) evdeki bilgisayarda kalır; ev bilgisayarı her hafta sunucuya bir "paket" gönderir.
Sunucu yalnız uygulamayı sunar, koç hesaplarını ve gece yedeğini tutar.

Komutlarda `<...>` ile yazılanları kendi değerinizle değiştirin. Gerçek şifre, anahtar ve adresleri bu depoya
YAZMAYIN: yalnız evdeki `backend/.env`, evdeki `~/.ssh` klasörü ve sunucudaki `/srv/kocai/.env` içinde durur.

Komutların hangi bilgisayarda çalışacağı her adımda belirtilmiştir: **[EV]** = Windows bilgisayarınız
(PowerShell), **[SUNUCU]** = Oracle sunucusu (SSH ile bağlanınca).

## 1. Oracle Cloud hesabı

1. https://www.oracle.com/cloud/free/ adresinden hesap açın.
2. Kayıtta **kart doğrulaması** ister (küçük bir geçici provizyon; ücretsiz katmanda kalırsanız para çekilmez).
3. **Ev bölgesini (home region) dikkatle seçin: sonradan değiştirilemez.** Size yakın bir bölge seçin
   (örn. Frankfurt). Seçtiğiniz bölgede ücretsiz ARM kapasitesi dolu olabilir; makine oluştururken "kapasite yok"
   hatası alırsanız bir süre sonra yeniden deneyin.
4. Oracle'ın koşulları zamanla değişir (ARM kotası, boştaki makinelerin geri alınması vb.). Kurmadan önce
   Always Free sayfasındaki güncel koşullara bakın. Bu belgedeki sayılar 26 Kasım 2026 araştırmasına göredir.

## 2. SSH anahtarı (evde)

Sunucuya şifreyle değil anahtarla bağlanılır; ev bilgisayarının haftalık gönderimi de bu anahtarı kullanır.

**[EV]** (PowerShell):

```powershell
ssh-keygen -t ed25519 -f $HOME\.ssh\kocai_ed25519
```

Anahtar için parola sorarsa boş bırakın (otomatik gönderim parola soramaz). İki dosya oluşur:
`kocai_ed25519` (özel, kimseye vermeyin) ve `kocai_ed25519.pub` (genel, sunucuya verilir).
Genel anahtarı görmek için: `Get-Content $HOME\.ssh\kocai_ed25519.pub`

## 3. ARM sunucusunu oluşturma

Oracle konsolunda **Compute > Instances > Create instance**:

- Görüntü: **Canonical Ubuntu 24.04** (aarch64 / ARM sürümü).
- Şekil (shape): **VM.Standard.A1.Flex**, **2 OCPU, 12 GB bellek** (Always Free sınırı, 18 Ağustos 2026 itibarıyla).
- Ağ: genel IP (public IPv4) atansın; sonra bunu **Reserved public IP** (sabit adres) yapın ki adres değişmesin.
- SSH anahtarı: "paste public key" kısmına `kocai_ed25519.pub` içeriğini yapıştırın.
- Disk: varsayılan boyut yeterli olabilir; paketler ve modeller yer tutar, ücretsiz sınır içinde olabildiğince
  geniş tutmak iyi olur.

Oluşunca genel IP adresini not edin; bu belgede `<sunucu-ip>` olarak geçer. Ubuntu görüntüsünde kullanıcı adı
`ubuntu`'dur. Bağlantıyı deneyin:

**[EV]**
```powershell
ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<sunucu-ip>
```

## 4. Güvenlik duvarı (iki katman)

Sunucuya yalnız 22 (SSH), 80 ve 443 (web) açık olmalı. İki ayrı yerde ayarlanır:

1. **Oracle güvenlik listesi:** Konsolda sunucunun alt ağı (VCN > Subnet > Security List) > **Add Ingress Rules**.
   Kaynak `0.0.0.0/0`, TCP, hedef port `80` ve `443` için iki kural ekleyin (22 zaten açıktır).
   İsterseniz 443 için UDP kuralı da ekleyin (HTTP/3 için; zorunlu değil).
2. **Sunucudaki `ufw`:** Ubuntu'nun kendi güvenlik duvarı. **[SUNUCU]**
   ```bash
   sudo ufw allow 22/tcp
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw allow 443/udp
   sudo ufw enable
   ```
   Önce 22'yi eklemeden `enable` yapmayın, yoksa bağlantınız kopar.

Not: Oracle'ın Ubuntu görüntüsünde ayrıca `iptables` kuralları gelebilir. Siteye dışarıdan erişilemezse
`sudo iptables -L INPUT -n --line-numbers` ile 80/443'ün engellenip engellenmediğine bakın.

Neden iki katman: Oracle listesi ağa girişi, ufw makinenin kendisini korur. Veritabanı ve uygulama portları
zaten dışarı açılmaz (`compose.sunucu.yml` içinde yalnız web servisi 80/443 yayınlar).

## 5. Docker kurulumu

**[SUNUCU]**
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
```
Sonra bağlantıyı kapatıp yeniden bağlanın (grup üyeliği yeni oturumda geçerli olur) ve deneyin:
`docker compose version`. Haftalık gönderim sunucuda `docker` çalıştırdığı için bu grup üyeliği şarttır.

## 6. Alan adı (DuckDNS, ücretsiz)

HTTPS sertifikası bir alan adı ister.

1. https://www.duckdns.org adresinde hesapla giriş yapın.
2. İstediğiniz alt alan adını yazıp ekleyin (`<alt-alan>`), IP olarak `<sunucu-ip>` girin.
3. Tam ad: `<alt-alan>.duckdns.org`. IP sabit olduğu için bu **bir kez** ayarlanır; sürekli güncelleme
   gerekmez. Sunucu IP'si ileride değişirse DuckDNS sayfasında yeniden girin.

## 7. Sunucu klasörü ve kodun ilk kopyası

Sunucuda her şey `/srv/kocai` altında durur. İlk kurulumda kodu evden bir kez elle göndermeniz gerekir
(sonraki haftalarda kod haftalık paketle kendiliğinden gelir ve kurulur).

**[SUNUCU]**
```bash
sudo mkdir -p /srv/kocai
sudo chown ubuntu:ubuntu /srv/kocai
id -u        # çıkan sayıyı not edin (genelde 1000 veya 1001): .env içindeki KOC_UID
```

**[EV]** (depo klasöründe; arşiv son commit'ten alınır, değişiklikleriniz commit edilmiş olmalı):
```powershell
git archive --format=tar.gz -o $env:TEMP\kod.tar.gz HEAD
scp -i $HOME\.ssh\kocai_ed25519 $env:TEMP\kod.tar.gz ubuntu@<sunucu-ip>:/srv/kocai/
```

**[SUNUCU]**
```bash
cd /srv/kocai
mkdir -p kod && tar -xzf kod.tar.gz -C kod && rm kod.tar.gz
cp -r kod/deploy ./deploy
cp kod/compose.sunucu.yml ./compose.sunucu.yml
chmod 755 deploy/*.sh
cp deploy/.env.ornek .env
chmod 600 .env
nano .env
```

`.env` içinde doldurun (açıklamalar dosyada da var):

| Değişken | Ne yazılır |
| --- | --- |
| `DB_PASSWORD` | Uzun rastgele şifre; üretmek için `openssl rand -base64 32` |
| `ALAN_ADI` | `<alt-alan>.duckdns.org` |
| `KOC_UID` | Yukarıda `id -u` ile bulduğunuz sayı |
| `ACME_EMAIL` | İsteğe bağlı; sertifika bildirimleri için e-posta |
| `GUNLUK_SUNUCUDA` | Başlangıçta `0` kalsın (bkz. 12. adımın sonu) |

`DB_NAME` ve `DB_USER` hazır gelen değerlerle kalabilir.

Klasörleri ve sahipliklerini denetleyin (hata verirse mesajdaki `chown` komutunu çalıştırın):
```bash
/srv/kocai/deploy/hazirla.sh
```
Neden: backend konteyneri `veri/` klasörüne yalnız `KOC_UID` kullanıcısı olarak yazabilir; sahiplik uyuşmazsa
paket yükleme ve yedek sessizce başarısız olurdu.

## 8. Uygulamayı başlatma

**[SUNUCU]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml up -d --build
```
İlk derleme (ARM, torch dahil) uzun sürebilir. Bittiğinde durumu görün: `docker compose -f compose.sunucu.yml ps`
(db, backend, web, yedek çalışıyor olmalı). Tarayıcıdan `https://<alt-alan>.duckdns.org/api/v2/health`
adresi `{"ok": true}` döndürmeli ve sertifika uyarısı çıkmamalı (sertifika birkaç dakika içinde alınır).

## 9. Veritabanını ilk kez kurma

Sunucuda yalnız `hesap` (hesaplar, izleme listeleri vb.) kendi geçiş izini taşır; `core` (oyuncu verisi) ev
bilgisayarından gelir. İlk kurulumda iki izin de tabloları gerekir (ilk gönderim `core`'u değiştirebilsin diye).

**[SUNUCU]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml exec backend python migrate.py --ilk-kurulum
```
Sonraki zamanlarda sunucuda `python migrate.py` kendiliğinden yalnız `hesap` izine bakar (bkz. [bakim.md](bakim.md)).

## 10. Evdeki hesap verisini bir kez kopyalama (isteğe bağlı)

Evde zaten hesap ve izleme listesi kullandıysanız onları sunucuya bir kez taşıyabilirsiniz. Bu işlem sunucudaki
`hesap` şemasını **baştan yazar**; bu yüzden yönetici şifresi vermeden (11. adım) ve ilk gönderimden önce yapın.
Taşıyacak veri yoksa bu adımı atlayın.

**[EV]** (`<DB_USER>`, `<DB_NAME>` ve port için `backend/.env` içindeki `DB_USER`, `DB_NAME`, `DB_PORT` değerlerine
bakın; PostgreSQL 17 araçları varsayılan yoldadır, başka yoldaysa `.env` içindeki `PG_DUMP` ile belirtilir):
```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -h 127.0.0.1 -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -n hesap -Fc -f $env:TEMP\hesap_ev.dump
scp -i $HOME\.ssh\kocai_ed25519 $env:TEMP\hesap_ev.dump ubuntu@<sunucu-ip>:/srv/kocai/
```

**[SUNUCU]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < hesap_ev.dump
docker compose -f compose.sunucu.yml exec backend python migrate.py --iz hesap
rm hesap_ev.dump
```
İkinci komut, dump'tan sonra eklenmiş hesap geçişleri varsa uygular. (Hesap şemasından `core`'a yabancı anahtar
yoktur; bu yüzden `core` henüz boşken de geri yükleme çalışır.)

## 11. Yönetici hesabı

`--ilk-kurulum` `yonetici` hesabını şifresi kullanılamaz halde açar (10. adımı yaptıysanız evdeki hesap gelir).
Ona geçici şifre verin:

**[SUNUCU]**
```bash
docker compose -f compose.sunucu.yml exec backend python -m hesap.cli gecici-sifre yonetici
```
Şifre bir kez ekrana yazılır, saklanmaz. `https://<alt-alan>.duckdns.org/giris` adresinde `yonetici` ve bu şifreyle
girin; ilk girişte yeni şifre belirlemeniz istenir. Koç hesaplarını arayüzde **Hesaplar** sayfasından açın.

## 12. Evden sunucuya ilk gönderim

**[EV]** `backend/.env` dosyasına ekleyin (bu dosya git'e girmez):

```
SUNUCU_SSH=ubuntu@<sunucu-ip>
SUNUCU_DIZIN=/srv/kocai
SUNUCU_SSH_ANAHTAR=~/.ssh/kocai_ed25519
```
`SUNUCU_SSH` zorunludur; diğer ikisi için verilen değerler varsayılandır, farklıysa değiştirin.
Anahtarla ilk bağlantıda sunucu parmak izi sorulur: bir kez elle `ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<sunucu-ip>`
yapıp `yes` deyin (otomatik gönderim soru soramaz).

Sonra `backend` klasöründe (sanal ortam etkin):
```powershell
python -m dagitim.gonder
```
Bu komut paketi hazırlar (core dökümü, dosyalar, değişen modeller, kod), sunucuya kopyalar, sunucuda
`deploy/yukle.sh` ile yükler ve sunucu yedeklerini evdeki `data_lake/sunucu_yedek/` klasörüne çeker.
İlk paket yüzlerce MB'tır, sürer. Yalnız denemek için `python -m dagitim.gonder --kuru` (ağ kullanmaz, yalnız
paketi hazırlar); kodu göndermeden göndermek için `--kodsuz`.

Bitince yönetici olarak **Sistem** sayfasına (`/yonetim/sistem`) bakın: "Son gönderim" Başarılı görünmeli.
Günlük dosyası: `backend\data_lake\logs\gonderim_<YYYYAAGG_SSDD>.log`.

İsteğe bağlı: sunucunun TM/FotMob gibi sitelere erişebildiği doğrulanırsa `/srv/kocai/.env` içinde
`GUNLUK_SUNUCUDA=1` yaparak günlük hafif güncellemeyi sunucuda çalıştırabilirsiniz (sonra
`docker compose -f compose.sunucu.yml up -d`). Doğrulanmadıysa `0` kalsın.

## 13. Haftalık otomatik görev (evde)

**[EV]** `backend` klasöründe PowerShell:
```powershell
.\dagitim\kur_gorev.ps1
```
"KOC AI haftalik" adlı Windows görevi kaydedilir. İki tetiği vardır:

- Her Cumartesi 14:00.
- Oturum açıldığında (bilgisayar o saatte kapalıydıysa ya da tarama yarıda kaldıysa): bu hafta tarama zaten
  tamamlandıysa (`data_lake/haftalik_gorev.son`) hemen çıkar; yarım kaldıysa kaldığı yerden sürer.

Görev 00:00-08:00 arasında başlamaz (08:00'e kadar bekler), ağın gelmesini bekler, en çok 18 saat çalışır. Yalnız
siz oturum açıkken çalışır (şifre saklanmaz). Elle denemek: `Start-ScheduledTask -TaskName "KOC AI haftalik"`.
Görevi silmek: `.\dagitim\kur_gorev.ps1 -Kaldir`.

## 14. Son kontrol listesi

- [ ] `https://<alt-alan>.duckdns.org` telefondan da açılıyor, sertifika geçerli.
- [ ] `yonetici` ile giriş yapıldı, şifre değiştirildi.
- [ ] Sistem sayfasında "Son gönderim" Başarılı; "Son yedek" ilk gece 03:00'ten sonra görünür.
- [ ] Bir koç hesabı açıldı; [koç kılavuzu](../kilavuz/koc.md) kendisine verildi.
- [ ] Oracle'da bütçe uyarısı kuruldu (Billing > Budgets; ücretsiz kalmak istiyorsanız düşük bir eşik, örn. 1 USD).
