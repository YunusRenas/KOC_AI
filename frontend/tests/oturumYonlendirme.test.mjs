// Oturum yönlendirme kuralları (npm test): kim hangi sayfada kalır, nereye gönderilir
import assert from "node:assert/strict";

import { yonlendirme } from "../src/lib/oturumYonlendirme.js";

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
