// Rakip oyun yapısı (8.7b) metin anahtarları iki dilde (npm test)
import assert from "node:assert/strict";

import en from "../src/i18n/en.js";
import tr from "../src/i18n/tr.js";
import { GRUPLAR, NOT_YONLERI, PANEL_ANAHTARLARI, SINYALLER } from "../src/lib/rakipOyun.js";

const bul = (sozluk, yol) => yol.split(".").reduce((n, k) => n?.[k], sozluk);

assert.deepEqual(NOT_YONLERI, ["forward", "back", "left", "right"]);
assert.deepEqual(SINYALLER, ["dribbled_past", "dispossessed", "aerial_lost", "ground_lost"]);

const anahtarlar = [
  ...PANEL_ANAHTARLARI,
  ...NOT_YONLERI.map((k) => `note.${k}`),
  ...SINYALLER.map((k) => `signal.${k}`),
  ...GRUPLAR.map((k) => `group.${k}`),
];
for (const k of anahtarlar) {
  for (const [ad, d] of [["tr", tr], ["en", en]]) {
    assert.equal(typeof bul(d, `opponent.play.${k}`), "string", `${ad}: opponent.play.${k}`);
  }
}

// Sayıya sabit ek eklenmez (%12'inden yanlış; Türkçe ek sayıya göre değişir)
for (const k of SINYALLER) {
  assert.doesNotMatch(tr.opponent.play.signal[k], /\{\{pct\}\}'/, `tr signal.${k}`);
}
