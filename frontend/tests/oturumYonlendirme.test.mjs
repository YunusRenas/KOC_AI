// Oturum yönlendirme kuralları (npm test): kim hangi sayfada kalır, nereye gönderilir
import assert from "node:assert/strict";

import { donusYolu, yenidenDenemeSuresi, yonlendirme } from "../src/lib/oturumYonlendirme.js";

const koc = { role: "koc", must_change_password: false };
const yonetici = { role: "yonetici", must_change_password: false };

// Kullanıcı yok: giriş sayfası dışında her yer girişe gider
assert.equal(yonlendirme(null, "/oyuncular"), "/giris");
assert.equal(yonlendirme(null, "/giris"), null);

// Geçici şifre: şifre sayfası dışında her yer şifre sayfasına gider
const zorunlu = { role: "koc", must_change_password: true };
assert.equal(yonlendirme(zorunlu, "/oyuncular"), "/sifre");
assert.equal(yonlendirme(zorunlu, "/sifre"), null);

// Girişli kullanıcı giriş sayfasında kalmaz
assert.equal(yonlendirme(koc, "/giris"), "/oyuncular");

// Koç yönetici alanlarına giremez
assert.equal(yonlendirme(koc, "/veri"), "/oyuncular");
assert.equal(yonlendirme(koc, "/yonetim/hesaplar"), "/oyuncular");

// Serbest durumlar
assert.equal(yonlendirme(yonetici, "/yonetim/hesaplar"), null);
assert.equal(yonlendirme(yonetici, "/veri"), null);
assert.equal(yonlendirme(koc, "/oyuncular"), null);

// Girişten sonra korumanın taşıdığı adrese dönülür
assert.equal(yonlendirme(koc, "/giris", "/oyuncular/42?sekme=mac#ozet"), "/oyuncular/42?sekme=mac#ozet");
assert.equal(yonlendirme(yonetici, "/giris", "/yonetim/hesaplar"), "/yonetim/hesaplar");
assert.equal(yonlendirme(koc, "/giris", undefined), "/oyuncular");
// Giriş/şifre sayfasına, site dışına ve koçun giremeyeceği yere dönülmez
assert.equal(yonlendirme(koc, "/giris", "/giris"), "/oyuncular");
assert.equal(yonlendirme(koc, "/giris", "/sifre?x=1"), "/oyuncular");
assert.equal(yonlendirme(koc, "/giris", "//kotu.example/yol"), "/oyuncular");
assert.equal(yonlendirme(koc, "/giris", "https://kotu.example"), "/oyuncular");
assert.equal(yonlendirme(koc, "/giris", "/veri"), "/oyuncular");
assert.equal(yonlendirme(koc, "/giris", "/yonetim/sorular?gun=7"), "/oyuncular");
// Önceki adres yalnız giriş sayfasındaki yönlendirmeyi etkiler
assert.equal(yonlendirme(null, "/oyuncular", "/izleme"), "/giris");
assert.equal(yonlendirme(zorunlu, "/oyuncular", "/izleme"), "/sifre");
assert.equal(donusYolu(koc, "/izleme"), "/izleme");
assert.equal(donusYolu(zorunlu, "/sifre"), "/oyuncular");

// Bağlantı yokken yeniden deneme: 2 sn, 5 sn, 10 sn, sonra 30 sn'de bir
assert.deepEqual([0, 1, 2, 3, 4, 50].map(yenidenDenemeSuresi), [2000, 5000, 10000, 30000, 30000, 30000]);
