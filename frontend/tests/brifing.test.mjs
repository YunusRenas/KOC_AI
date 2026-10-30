// Brifing yardımcıları testi (npm test): gruplama, olay → çeviri anahtarı, iki dilde metin
import assert from "node:assert/strict";

import en from "../src/i18n/en.js";
import tr from "../src/i18n/tr.js";
import { ANAHTARLAR, grupla, olayAnahtari, olayParametreleri } from "../src/lib/brifing.js";

const olay = (id, type, details = {}) => ({ id, type, happened_on: "2026-10-29", player: { id: 1, name: "X" }, details });

// Sıra sunucudan gelir; yalnız okunmamış / önceki ayrımı yapılır
const { yeni, onceki } = grupla([olay(9, "injury_new"), olay(7, "form_up"), olay(3, "value_change")], 5);
assert.deepEqual(yeni.map((o) => o.id), [9, 7]);
assert.deepEqual(onceki.map((o) => o.id), [3]);
assert.deepEqual(grupla([], 0), { yeni: [], onceki: [] });

// Her tür ve varyant
assert.equal(olayAnahtari(olay(1, "injury_new", { until: "2026-11-18" })), "briefing.event.injury_new");
assert.equal(olayAnahtari(olay(1, "injury_new", { until: null })), "briefing.event.injury_new_noDate");
assert.equal(olayAnahtari(olay(1, "injury_return", { days: 31 })), "briefing.event.injury_return");
assert.equal(olayAnahtari(olay(1, "injury_return", { days: null })), "briefing.event.injury_return_noDays");
assert.equal(olayAnahtari(olay(1, "club_change", { fee_eur: 4000000 })), "briefing.event.club_change_fee");
assert.equal(olayAnahtari(olay(1, "club_change", { fee_eur: null })), "briefing.event.club_change");
assert.equal(olayAnahtari(olay(1, "value_change", { pct: 15 })), "briefing.event.value_up");
assert.equal(olayAnahtari(olay(1, "value_change", { pct: -12 })), "briefing.event.value_down");
assert.equal(olayAnahtari(olay(1, "injury_extended", { from: "2026-10-29", to: "2026-11-15" })),
             "briefing.event.injury_extended");
assert.equal(olayAnahtari(olay(1, "injury_extended", { from: null, to: "2026-11-15" })),
             "briefing.event.injury_extended_noFrom");
assert.equal(olayAnahtari(olay(1, "injury_extended", { from: "2026-10-29", to: null })),
             "briefing.event.injury_extended_noDate");
for (const tur of ["contract_extended", "contract_expiring", "inactive", "form_up", "form_down",
                   "minutes_lost"]) {
  assert.equal(olayAnahtari(olay(1, tur)), `briefing.event.${tur}`);
}

// Ham parametreler: yüzde mutlak değer, dakikalar liste
assert.equal(olayParametreleri(olay(1, "value_change", { from: 10, to: 8, pct: -20 })).pct, 20);
assert.deepEqual(olayParametreleri(olay(1, "minutes_lost", { minutes: [0, 12, 0] })).minutes, [0, 12, 0]);

// Üretilebilen her anahtar iki dilde de var
const bul = (sozluk, yol) => yol.split(".").reduce((n, k) => n?.[k], sozluk);
for (const anahtar of ANAHTARLAR) {
  assert.equal(typeof bul(tr, anahtar), "string", `tr: ${anahtar}`);
  assert.equal(typeof bul(en, anahtar), "string", `en: ${anahtar}`);
}
assert.equal(ANAHTARLAR.length, 17);

// Kısmi / başarısız güncelleme uyarıları ve Veri Sağlığı etiketleri iki dilde
for (const anahtar of ["briefing.refreshFailed", "briefing.refreshPartial", "data.source.hafif", "data.job.briefing"]) {
  assert.equal(typeof bul(tr, anahtar), "string", `tr: ${anahtar}`);
  assert.equal(typeof bul(en, anahtar), "string", `en: ${anahtar}`);
}
