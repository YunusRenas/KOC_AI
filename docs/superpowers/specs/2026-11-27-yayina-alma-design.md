# Aşama 10 — Yayına alma (koç hesapları + sunucu) — Tasarım

Tarih: 2026-11-27 · Durum: taslak (kullanıcı onayı bekliyor)

## 1. Amaç ve neden

KOÇ AI şu an yalnız kullanıcının kendi bilgisayarında, tek kişilik çalışıyor. Aşama 10'un amacı, kullanıcının
tanıdığı birkaç koçun da uygulamayı **internetten, kendi hesabıyla** kullanabilmesi. Ticari değil; ücretsiz
kalmalı; veri üçüncü taraflara çıkmamalı (Claude API / dış servis yok — 2026-10-21 kararı).

Başarı: kullanıcı bir koça kullanıcı adı + geçici şifre verir; koç telefondan/bilgisayardan HTTPS adresine girer,
şifresini değiştirir, kendi takımını seçer, izleme listesini kurar, sabah brifingini ve asistanı kullanır.
Haftalık veri yenilenmesi kimsenin elle bir şey yapmasına gerek kalmadan olur ve koçların hiçbir verisini bozmaz.
Plan dosyasındaki ölçüt de geçerli: başka bir bilgisayarda `docker compose up` ile tek komutta açılır.

## 2. Hedefler

1. **Hesaplar** (kullanıcı kararı 2026-11-26/27):
   - Hesapları yalnız yönetici (kullanıcı) açar; kendi kendine kayıt yok.
   - Kullanıcı adı + geçici şifre; ilk girişte şifre değiştirme zorunlu. E-posta yok. Şifre sıfırlamayı yönetici yapar
     (yeni geçici şifre üretir).
   - Roller: `yonetici`, `koc`. Yönetici hesap açar/kapatır/sıfırlar.
   - Hesap kapatma (kullanıcı onayı): **"Kapat"** → koç giriş yapamaz, verisi durur, yeniden açılınca her şey
     yerinde; **"Kalıcı sil"** (onay ister) → hesap, izleme listesi, takım seçimi, brifing durumu ve asistan
     sohbetleri silinir; gece yedeklerinden 7 gün içinde kendiliğinden düşer. Oturumları her iki durumda da hemen
     geçersiz olur.
   - Dil (tr/en) hesapta saklanır.
2. **Kişiye özel veriler** (kullanıcı kararı): kendi takımım + brifing okundu bilgisi (`briefing_state`), izleme
   listesi (`watchlist`), asistan geçmişi (`assistant_log`) hesap başına.
   - **Yönetici koçların asistan sohbetlerini görebilir ve niyet modeli bu sorularla yeniden eğitilebilir**
     (kullanıcının son kararı, 2026-11-27; arada verilen "yalnız koça özel" kararı geri alındı). Koçlar birbirinin
     sohbetini göremez.
   - Yönetici "Asistan soruları" sayfası: tüm hesapların soruları, hesap/tarih/durum (anlaşılmadı, bulunamadı, 👎)
     süzgeciyle; buradan eğitim verisine aktarma 8.8 akışıyla aynı (dışa aktarma dosyası).
   - "Yöneticiye gönder" düğmesi yok (gereksiz); mevcut 👍/👎 ve gerekçe notu koçlar için de çalışır.
   - **Bilgilendirme** (benim önerim): koç ilk girişte (şifre değiştirme ekranında) ve asistan panelinin altında
     kısa bir not görür: "Asistana sorduğun sorular yönetici tarafından görülebilir ve asistanı geliştirmek için
     kullanılır." Koç bunu bilerek kullanır.
   - Mevcut tek kişilik kayıtlar (`owner='local'`: Fenerbahçe takım seçimi, izleme listesi, asistan kaydı, brifing
     okundu) yöneticinin hesabına geçer.
3. **Sunucu** (kullanıcı kararı: yaklaşım A): Oracle Cloud Always Free ARM sanal makinesi (2026 koşulları:
   2 OCPU / 12 GB, aarch64), Docker Compose ile. Ücretsiz alt alan adı (DuckDNS) + Caddy ile otomatik HTTPS.
4. **Veri akışı:** tarama ev bilgisayarında kalır (bulut IP'leri TM/FotMob bot korumasına takılma riski).
   Haftalık zincir bitince futbol verisi otomatik olarak sunucuya gönderilir; gönderim koç verisine dokunmaz.
5. **Haftalık otomatik tarama** (önerim, kullanıcı "senin önerin" dedi): Windows Görev Zamanlayıcı, **her cumartesi
   14:00**; bilgisayar o saatte kapalıysa açıldığı ilk anda başlar, ama gece (00:00–08:00) başlamaz (gece internet
   kısıtlı). Şarjda değilse uyarı yazar ama başlar. Bitince sunucuya gönderimi kendisi tetikler.
6. **Günlük brifing güncellemesi** (önerim, onaylandı): sunucuda her sabah (06:30 + öğlene kadar saatlik deneme,
   8.6 kuralları aynen) tüm koçların hedef oyuncularının birleşimi için çalışır. Kurulumda sunucudan TM ve FotMob'a
   nazik deneme isteği atılır; engellenirse yedek yol (bkz. 5.4).
7. **Yedek** (önerim): sunucu her gece koç verisini (hesap şeması) yedekler, 7 gün saklar; her haftalık gönderimde
   bu yedekler ev bilgisayarına çekilir.
8. **Hata takibi** (önerim): loglar sunucuda dönen dosyalarda; yalnız yöneticinin gördüğü sağlık sayfasında son
   gönderim, son günlük güncelleme, son yedek, son 24 saatin hata sayısı ve disk doluluğu. Dış hata servisi yok.
9. **Belgeler:** README + kullanım kılavuzu Türkçe ve İngilizce (koç için kısa kılavuz; yönetici için kurulum ve
   bakım kılavuzu).

## 3. Hedef olmayanlar

- E-posta, kendi kendine kayıt, sosyal giriş, iki adımlı doğrulama.
- Ücretli hiçbir servis (alan adı dahil), Claude/OpenAI gibi dış API.
- Sunucuda tam tarama (haftalık TM/FotMob taraması ev bilgisayarında kalır).
- Mobil uygulama (mevcut duyarlı web arayüzü yeterli).
- Koçlar arası paylaşım (ortak izleme listesi vb.).
- Eski arayüz (`/eski`) ve eski veri aktarma uçlarının sunucuda çalışması.

## 4. Kesinlikle olmaması gerekenler (anti-hedefler)

- Bir koçun verisinin (izleme listesi, takım, sohbet) başka bir koça görünmesi.
- Koçun, sohbetinin yöneticiye göründüğünü bilmeden asistanı kullanması.
- Haftalık gönderimin koç verisini silmesi/bozması (bugünkü şemada `watchlist` → `core.players` `ON DELETE CASCADE`
  olduğu için oyuncu tablosunu baştan yazmak izleme listelerini siler — bu tasarımın çözmesi gereken asıl risk).
- Gönderim sırasında sitenin uzun süre (dakikalarca) kapalı ya da yarım veri göstermesi.
- Girişsiz erişilebilen herhangi bir veri ucu; veritabanı portunun internete açık olması.
- Verinin üçüncü taraf bir servise gitmesi.

## 5. Tasarım

### 5.1 Yaklaşımlar (sunucu)

| | Yaklaşım | Artı | Eksi | Karar |
|---|---|---|---|---|
| A | Oracle Always Free ARM VM + DuckDNS + Caddy; tarama evde, veri sunucuya | 12 GB bellek her şeye yeter; 7/24 açık; ücretsiz | Kayıtta kart doğrulaması; boşta geri alma kuralı; popüler bölgede kapasite bulmak deneme isteyebilir; ARM | **Seçildi** |
| B | Ev bilgisayarı sunucu + tünel | Kayıt yok | PC 7/24 açık değil, gece internet kısıtlı → koçlar giremez | Elendi |
| C | Google Cloud e2-micro ücretsiz | Kayıt kolay | 1 GB bellek: DB + niyet modeli (≈465 MB) + API sığmaz | Elendi |

Oracle boşta geri alma (7 günde CPU+ağ+bellek p95 < %20): kurulumda kullanıcıyla karar verilecek. Önerim hesabı
"Kullandıkça Öde"ye yükseltip Always Free sınırları içinde kalmak + 1 USD bütçe uyarısı (bu kural Kullandıkça Öde
hesaplarına uygulanmıyor); alternatif ücretsiz hesapta kalıp riski kabul etmek (geri alınırsa sunucu yeniden kurulur,
koç verisi ev bilgisayarındaki yedekten döner). Kurulum gününde Oracle'ın güncel kuralları yeniden kontrol edilecek.

### 5.2 Veritabanı ayrımı

Bugün kişiye özel tablolar (`core.watchlist`, `core.assistant_log`, `core.briefing_state`) ve brifing tabloları
(`core.player_snapshot`, `core.player_events`) futbol verisiyle aynı `core` şemasında, `core.players` /
`core.clubs`'a yabancı anahtarla bağlı.

Yeni düzen:
- **`core`** — yalnız futbol verisi + model çıktıları. Ev bilgisayarı tek doğru kaynak; sunucuda haftalık olarak
  bütünüyle değiştirilir.
- **`hesap`** (yeni şema) — sunucuya ait, gönderimin hiç dokunmadığı veri:
  - `hesap.users` (id, kullanici_adi benzersiz, sifre_hash, rol, dil, gecici_sifre bayrağı, aktif, oluşturma ve son
    giriş zamanı)
  - `hesap.sessions` (oturum anahtarının özeti, user_id, bitiş zamanı)
  - `hesap.watchlist`, `hesap.assistant_log`, `hesap.briefing_state` (`owner TEXT` → `user_id` yabancı anahtar
    `hesap.users`)
  - `hesap.player_snapshot`, `hesap.player_events` — brifing olayları sunucuda üretilir (bkz. 5.4); olay
    kimlikleri (`read_upto` bunlara dayanır) gönderimle değişmemeli.
- `hesap` tablolarından `core`'a **yabancı anahtar yok** (yalnız `player_id` / `club_id` değerleri). Oyuncu bir
  gönderimde kaybolursa (nadiren: TM birleştirme vb.) arayüz satırı "oyuncu artık veride yok" diye gösterir ve
  koç silebilir; sessizce silinmez. Oyuncu kimlikleri ev veritabanında kalıcı olduğu için gönderimler arasında
  aynı kalır — ev veritabanı baştan kurulmamalı (README'de uyarı).
- Yerel geliştirmede de aynı şemalar kullanılır; ev bilgisayarı kendi `hesap` şemasında yöneticinin hesabıyla çalışır.
- Taşıma (migration 024+): tabloları `hesap`'a taşı, yönetici hesabını oluştur, `owner='local'` satırlarını ona
  bağla, `core`'dan yabancı anahtarları kaldır.
- **Sunucunun kendi iş kayıtları** (günlük hafif güncellemenin çalışma kayıtları, gönderim kayıtları — bugün
  `core.ingest_runs`'ta) `core` değişiminde kaybolmamalı: sunucuda üretilen çalışma kayıtları `hesap` şemasında ayrı
  bir tabloya yazılır; zamanlayıcının "bugün başarılı oldu mu / haftalık sürüyor mu" kontrolleri ve sağlık sayfası
  bunu okur. (Benim kararım.)
- **İki ayrı taşıma (migration) yolu** (benim kararım): `core` taşımaları yalnız ev bilgisayarında çalışır ve
  hangi taşımaların uygulandığı `core` içinde bir tabloda tutulur (dump ile birlikte gider); `hesap` taşımaları
  sunucuda (ve evde) ayrı izlenir. Sunucu kodu dump'taki `core` taşıma seviyesini kontrol eder; beklediğinden farklıysa
  değişimi yapmaz, eski veriyle devam eder ve sağlık sayfasına yazar.
- **Yöneticinin kendi verisi** (benim kararım): ilk kurulumda evdeki `hesap` verisi (Fenerbahçe seçimi, izleme
  listesi, asistan geçmişi, brifing okundu) bir kez sunucuya kopyalanır. Bundan sonra asıl kullanım sunucuda; ev
  kurulumu geliştirme/deneme içindir (evdeki `hesap` verisi sunucuyla eşitlenmez). 8.8 ölçümü sunucudaki kayıtlarla
  yapılır.

### 5.3 Giriş ve yetki

- FastAPI tarafında oturum çerezi: `HttpOnly`, `Secure` (sunucuda), `SameSite=Lax`; oturum anahtarı DB'de özet
  olarak saklanır; 30 gün kayan süre. Şifre özeti argon2 ya da bcrypt (inşa eden seçer; saf-Python tekerleği ARM'da
  sorunsuz olan).
- Giriş denemesi sınırlaması (kullanıcı adı + IP başına, örn. 15 dakikada 10 hatalı deneme → bekletme).
- **Her uç varsayılan olarak giriş ister** (bağımlılık olarak tüm routerlara); giriş ekranı ve sağlık kontrolü
  (`/health`, yalnız "ayakta" bilgisi) hariç. Yönetici uçları ayrıca rol kontrolü.
- `SAHIP = "local"` sabitleri (`assistant_routes.py`, `briefing_routes.py`, `watchlist_routes.py`,
  `briefing/guncelle.py`) oturumdaki kullanıcıya bağlanır.
- Asistan araçları kişiye özel veri okuyorsa (izleme listesi, kendi takımım) oturumdaki kullanıcıyı alır.
- Arayüz: giriş sayfası, ilk girişte şifre değiştirme, menüde kullanıcı adı + çıkış, dil seçimi hesaba yazılır.
  Yönetici menüsünde "Hesaplar" (aç, kapat, geçici şifre üret — şifre bir kez gösterilir), "Asistan soruları"
  ve "Sistem" (sağlık) sayfaları. Tüm yeni metinler `i18n/{tr,en}.js`'e.
- Veri sağlığı sayfası (`/veri`) yalnız yönetici. Taktik kuralları (`/kurallar`) herkese salt okunur.
- **Eski arayüz ve eski uçlar** (`/eski`, `sportmonks_cache`, `unified_*` routerları, `/api/v1/*` uçları): sunucuda
  kapalı. Ayar bayrağıyla (`ESKI_ARAYUZ=0`) routerlar hiç eklenmez, arayüzde `/eski` yolu derlenmez. Yerelde açık
  kalabilir. (Silinmeleri ayrı bir temizlik işi; bu aşamanın kapsamında değil.)

### 5.4 Brifing ve günlük güncelleme

- Olay üretimi (`briefing.uretici.uret`) ve fotoğraflar sunucuda, `hesap` şemasında. Ev bilgisayarındaki haftalık
  zincirin olay üretici adımı sunucu verisini etkilemez; sunucu her gönderim yüklemesinden sonra `uret`'i kendisi
  çalıştırır. (Evde yerel kullanım için aynı adım yerel `hesap` şemasında çalışmaya devam eder.)
- Günlük hafif güncelleme hedefi: tüm aktif hesapların izleme listesi + kendi takım oyuncularının birleşimi
  (bugün tek sahip için). Olaylar oyuncu başına üretilir; her koç kendi hedefleriyle filtrelenmiş brifingi görür.
- Hafif güncelleme TM/FotMob'dan sayfa indirir ve `core`'a yazar (`load_hafif`). Sunucuda çalıştığında bu yazımlar
  bir sonraki haftalık gönderimde evdeki (daha yeni) veriyle değişir — kabul edilebilir.
- **Kurulumda deneme:** sunucudan TM ve FotMob'a birkaç nazik istek. Engellenirse **yedek yol**: ev bilgisayarında
  Görev Zamanlayıcı her sabah (bilgisayar açıksa) sunucudan hedef listesini çeker, hafif güncellemeyi yapar, sonucu
  (küçük, yalnız hedef oyuncular) sunucuya gönderir; bilgisayar kapalıysa o gün brifing güncellenmez ve brifing
  sayfası "son güncelleme" tarihini gösterir. Yedek yol yalnız deneme başarısız olursa yapılır.

### 5.5 Haftalık gönderim (ev → sunucu)

- Haftalık zincir başarıyla bitince (`Haftalık zincir tamamlandı`) gönderim adımı:
  1. `pg_dump -n core` (özel biçim, sıkıştırılmış) + API'nin diskten okuduğu dosyalar: `kaggle_tm/competitions.parquet`,
     `features/player_features_current.parquet`, en son FotMob fixtures anlık görüntüleri (asistan `araclar.py`) —
     ve **yalnız değiştiyse** model dosyaları (`models/` içindeki joblib/json, `intent_dl` ≈465 MB).
  2. SSH (anahtar ile) üzerinden sunucuya yükleme; yarıda kalırsa kaldığı yerden devam (rsync benzeri) ya da baştan.
  3. Sunucuda `core_yeni` şemasına geri yükleme → sayım kontrolü (oyuncu/kulüp sayısı ev ile aynı, boş tablo yok) →
     tek işlemde şema adı değişimi (`core` → `core_eski`, `core_yeni` → `core`) → `core_eski` silinir. Site bu sürede
     açık kalır; değişim anı saniyeler sürer.
  4. API'nin önbellekleri/model dosyaları yeniden yüklenir (gerekirse konteyner yeniden başlatma; kısa kesinti kabul).
  5. Sunucuda `uret` (olaylar) çalışır. **Sahte olay koruması** (benim kararım): günlük güncelleme sunucuda hedef
     oyuncular için evdeki cumartesi verisinden daha yeni bilgi yazmış olabilir; değişimden sonra `uret`'ten önce hedef
     oyuncular için hafif güncelleme bir kez daha çalıştırılır. Bu mümkün değilse (yedek yol), fotoğrafı gönderilen
     taramadan daha yeni olan oyuncular bu `uret` turunda atlanır — eski veriye dönüş "sakatlık yeniden başladı"
     ya da "değer geri düştü" gibi sahte olay üretmez.
  6. Sunucudaki son 7 gece yedeği ev bilgisayarına çekilir.
- Herhangi bir adım başarısızsa sunucudaki eski veri olduğu gibi kalır; hata loga ve sağlık sayfasına yazılır.
- Elle de çalıştırılabilir (`python -m dagitim.gonder` gibi).
- **Gizli bilgiler:** SSH anahtarı ve sunucu adresi ev bilgisayarında `.env` / kullanıcının `.ssh` klasöründe; repoya
  girmez.

### 5.6 Haftalık otomatik tarama (ev)

- Görev Zamanlayıcı görevi: cumartesi 14:00, "kaçırılırsa mümkün olan ilk anda başlat"; başlangıçta saat 00:00–08:00
  arasıysa 08:00'e kadar bekler. Ağ yoksa bekler/yeniden dener. Şarjda değilse logda uyarı.
- Mevcut `veri_topla.ps1` (iki pencere fm + tm) tabanı; ikisi de bitince 5.5 gönderimi. Biri hata verirse gönderim
  yine yapılır mı? → **Önerim: yalnız iki zincir de "tamamlandı" ise gönder**; aksi halde sunucuda eski veri kalır
  ve sağlık sayfasında görünür.
- `_uyanik_tut()` zaten var; kapak/pil uykusunu engellemediği bilinen sınırlama README'ye yazılır.

### 5.7 Sunucu kurulumu

- **Kod nasıl gider** (benim kararım): GitHub'a bağlı değil (push yalnız kullanıcı isteyince). Ev bilgisayarındaki
  gönderim aracı, kod değiştiyse o anki commit'in kaynak arşivini (`git archive`) de SSH ile yollar; sunucu imajları
  orada derler (ARM için yerinde derleme gerekir). Kod ve veri aynı gönderimde gittiği için birbirinden kopmaz;
  elle "yalnız kod gönder" de mümkün.
- `docker-compose.yml` iki profile/dosyaya ayrılır: yerel (mevcut, DB portu açık) ve sunucu (`compose.sunucu.yml`):
  `db` (postgres:17, port dışarıya **kapalı**), `backend` (uvicorn, reload'suz), `caddy` (80/443; derlenmiş arayüzü
  sunar, `/api`'yi backend'e yönlendirir, Let's Encrypt otomatik), `yedek` (gece `pg_dump -n hesap`, 7 gün).
- Arayüz aynı adresten sunulur (`VITE_API_URL` boş → göreli yollar; `client.js` buna hazır). CORS sunucuda gereksiz.
- Backend imajı ARM (aarch64) için çalışmalı: `requirements.txt` + `requirements-dl.txt` (torch CPU, transformers)
  aarch64 tekerlekleriyle denenecek.
- Güvenlik duvarı: yalnız 22 (yalnız anahtar ile SSH), 80, 443. Oracle güvenlik listesi + VM içi güvenlik duvarı.
- DuckDNS alt alan adı (örn. `kocai.duckdns.org`; adı kullanıcı seçer), IP güncelleme gerekmiyor (Oracle sabit IP).
- İlk kurulum: veri + modeller ilk gönderimle gelir; yönetici hesabı ilk kurulumda komutla oluşturulur
  (geçici şifreyle).

### 5.8 Hata takibi ve sağlık

- Backend logları dönen dosyalar (boyut sınırlı) + Docker log sınırı.
- Yönetici "Sistem" sayfası: son başarılı gönderim + içerdiği tarama tarihi, son günlük güncelleme (başarılı/yarım),
  son gece yedeği, son 24 saat hata sayısı + son 20 hata satırı, disk doluluğu, aktif hesap sayısı.
- Mevcut veri sağlığı (`/veri`, `dogrula`) yönetici sayfasında kalır.

## 6. Kısıtlar

- Ücretsiz; veri dışarı çıkmaz; iki dilli arayüz ve belgeler.
- Ev bilgisayarı: 16 GB RAM, boş bellek sık sık 1–2 GB; gece internet kısıtlı; 7/24 açık değil.
- Mevcut testler (≈1511 backend + frontend) yeşil kalmalı; yeni uçlar ve yetki kuralları testli
  (özellikle: koç A, koç B'nin verisini hiçbir uçtan göremez; koç yönetici uçlarına erişemez).
- Kalite kuralları (plan dosyası): test + CI, arayüzde gerçek veriyle deneme, aşama sonunda kullanıcıyla gözden geçirme.
- Push yalnız kullanıcı "github'a gönder" deyince.

## 7. İnşa edene bırakılanlar

- Şifre özeti kütüphanesi, oturum uygulaması ayrıntıları, giriş sınırlama mekanizması.
- Gönderimin aktarım aracı (rsync/scp/sftp) ve dosya biçimleri.
- Log döndürme ayarları, Caddy yapılandırması ayrıntıları.
- İş sırası; önerilen bölünme: (1) şema ayrımı + taşıma, (2) giriş/yetki + hesap ekranları, (3) yönetici sayfaları
  (hesaplar, asistan soruları, sistem) + bilgilendirme notu, (4) eski uçları kapatma bayrağı, (5) sunucu compose + Caddy + yedek (yerelde Docker ile
  denenir), (6) gönderim betiği, (7) Görev Zamanlayıcı, (8) Oracle kurulumu + TM/FotMob denemesi (kullanıcıyla,
  hesap açılışı kullanıcı yapar), (9) belgeler.

## 8. Açık noktalar (kurulum gününde kullanıcıyla)

- Oracle hesap türü (ücretsiz kal / Kullandıkça Öde + bütçe uyarısı).
- DuckDNS alt alan adı.
- TM/FotMob sunucu denemesi sonucu → günlük güncellemenin yeri.
