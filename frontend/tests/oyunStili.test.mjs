// Oyun stili yardımcıları testi (npm test): ısı hücresi geometrisi, yüzdelik tonu, iki dilde anahtarlar
import assert from "node:assert/strict";

import en from "../src/i18n/en.js";
import tr from "../src/i18n/tr.js";
import { GRUP_ANAHTARLARI, ISTATISTIK_ANAHTARLARI, hucre, nokta, yuzdelikTonu } from "../src/lib/oyunStili.js";

const bul = (sozluk, yol) => yol.split(".").reduce((n, k) => n?.[k], sozluk);

assert.deepEqual(nokta({ x: 15, y: 9 }), { cx: 9, cy: 90 });
assert.deepEqual(hucre(0, 21, 14), { x: 0, y: 100, w: 68 / 14, h: 5 });
// Satır sırası: indeks = satır × sütun sayısı + sütun
assert.deepEqual(hucre(21, 21, 14), { x: 68 / 14, y: 100, w: 68 / 14, h: 5 });
assert.deepEqual(hucre(20, 21, 14), { x: 0, y: 0, w: 68 / 14, h: 5 });

assert.equal(yuzdelikTonu(67), "high");
assert.equal(yuzdelikTonu(50), "mid");
assert.equal(yuzdelikTonu(33), "low");
assert.equal(yuzdelikTonu(34), "mid");
assert.equal(yuzdelikTonu(66), "mid");
assert.equal(yuzdelikTonu(null), null);

for (const k of ISTATISTIK_ANAHTARLARI) {
  for (const d of [tr, en]) assert.equal(typeof bul(d, `player.matchProfile.stat.${k}`), "string", k);
}
for (const g of GRUP_ANAHTARLARI) {
  for (const d of [tr, en]) assert.equal(typeof bul(d, `player.matchProfile.group.${g}`), "string", g);
}
for (const k of ["heatTitle", "statsTitle", "season", "last5", "matchesNote_one", "matchesNote_other", "attackUp", "noHeatmap", "noStats",
  "peersNote", "minMinutesNote", "noPeers", "previousSeason", "accuracy", "heatAria", "tabsLabel", "avgPosition"]) {
  for (const d of [tr, en]) assert.equal(typeof bul(d, `player.matchProfile.${k}`), "string", k);
}
assert.equal(ISTATISTIK_ANAHTARLARI.length, 30);
assert.equal(new Set(ISTATISTIK_ANAHTARLARI).size, 30);
assert.equal(GRUP_ANAHTARLARI.length, 5);
