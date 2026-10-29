// Vücut haritası bölge özeti testi (npm test)
import assert from "node:assert/strict";

import { BOLGELER, bolgeOzeti, govdeYolu, pencereBaslangici } from "../src/lib/vucut.js";

const kayitlar = [
  { date_from: "2026-02-18", days_out: 12, body_part: "calf", category: "muscle" },
  { date_from: "2025-11-05", days_out: 21, body_part: "calf", category: "muscle" },
  { date_from: "2025-09-06", days_out: 40, body_part: "hamstring", category: "muscle" },
  { date_from: "2025-12-08", days_out: 8, body_part: null, category: "illness" },          // hastalık: haritada yok
  { date_from: "2025-08-26", days_out: 6, body_part: "general", category: "load" },        // bölgesi belirsiz
  { date_from: "2025-07-01", days_out: null, body_part: "leg", category: "unknown" },      // bölgesi belirsiz, gün yok
  { date_from: "2019-03-01", days_out: 90, body_part: "knee", category: "ligament" },      // 3 yıldan eski
];

// Tüm kariyer
const tum = bolgeOzeti(kayitlar, null);
assert.deepEqual(tum.bolgeler.calf, { adet: 2, gun: 33 });
assert.deepEqual(tum.bolgeler.hamstring, { adet: 1, gun: 40 });
assert.deepEqual(tum.bolgeler.knee, { adet: 1, gun: 90 });
assert.equal(tum.bolgeler.head, undefined);
assert.equal(tum.belirsiz, 2);
assert.equal(tum.enCokGun, 90);

// Son 3 yıl (bugün 2026-10-25 kabul edilerek)
const bas = pencereBaslangici("3y", new Date("2026-10-25"));
const son = bolgeOzeti(kayitlar, bas);
assert.equal(son.bolgeler.knee, undefined);
assert.equal(son.enCokGun, 40);
assert.equal(pencereBaslangici("all", new Date("2026-10-25")), null);

// Her bölgenin tek bir görünümü var (ön / arka) ve anahtarlar benzersiz
assert.equal(new Set(BOLGELER.map((b) => b.anahtar)).size, BOLGELER.length);
assert.ok(BOLGELER.every((b) => b.gorunum === "on" || b.gorunum === "arka"));
for (const k of ["knee", "hamstring", "calf", "achilles", "ankle", "groin", "thigh", "foot", "hip", "back",
                 "shoulder", "head", "arm", "abdomen", "chest"]) {
  assert.ok(BOLGELER.some((b) => b.anahtar === k), k);
}

// Silüet tek parça ve simetrik: tepeden başlar, aynalanmış yarıyla aynı noktada kapanır
const yol = govdeYolu();
assert.ok(yol.startsWith("M60 5 C") && yol.endsWith(" 60 5 Z"));
const sayilar = yol.match(/-?\d+(\.\d+)?/g).map(Number);
const xler = sayilar.filter((_, i) => i % 2 === 0);
assert.equal(Math.min(...xler) + Math.max(...xler), 120);
