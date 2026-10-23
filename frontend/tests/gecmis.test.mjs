// Asistan geçmişi doğrulama testi (npm test): elle bozulmuş localStorage paneli düşürmemeli
import assert from "node:assert/strict";

import { gecmisiCoz } from "../src/assistant/gecmis.js";

const BOS = { mesajlar: [], baglam: {} };

// Bozuk JSON, null, yanlış biçim → boş geçmiş
assert.deepEqual(gecmisiCoz("bozuk{"), BOS);
assert.deepEqual(gecmisiCoz(null), BOS);
assert.deepEqual(gecmisiCoz('{"mesajlar":"x"}'), BOS);

// Geçerli JSON ama çizimi düşürecek mesajlar atılır (inceleme bulgusu 2)
const ham = JSON.stringify({
  mesajlar: [
    { id: "1", rol: "asistan" },                                   // cevap yok
    { id: "2", rol: "bilinmeyen", metin: "x" },                    // bilinmeyen rol
    { id: "3", rol: "kullanici", metin: { a: 1 } },                // metin nesne
    { id: "4", rol: "asistan", cevap: { text: "ok", items: "x" } }, // items dizi değil → temizlenir
    { id: "5", rol: "kullanici", metin: "merhaba" },
    { id: "6", rol: "hata", soru: "q" },
    { rol: "kullanici", metin: "id yok" },
  ],
  baglam: { player_id: 5 },
});
const g = gecmisiCoz(ham);
assert.deepEqual(g.mesajlar.map((m) => m.id), ["4", "5", "6"]);
assert.deepEqual(g.mesajlar[0].cevap, { text: "ok" });
assert.deepEqual(g.baglam, { player_id: 5 });

// Son 50 mesaj
const cok = JSON.stringify({ mesajlar: Array.from({ length: 60 }, (_, i) => ({ id: String(i), rol: "kullanici", metin: "q" })) });
assert.equal(gecmisiCoz(cok).mesajlar.length, 50);
assert.equal(gecmisiCoz(cok).mesajlar[0].id, "10");

console.log("gecmis: tamam");
