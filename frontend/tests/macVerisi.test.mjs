// Maç verisi yardımcıları (8.7d) (npm test)
import assert from "node:assert/strict";

import en from "../src/i18n/en.js";
import tr from "../src/i18n/tr.js";
import { MAC_GRUPLARI, TERS, bolgeMetni, enIyiler, macSatirlari } from "../src/lib/macVerisi.js";

const bul = (sozluk, yol) => yol.split(".").reduce((n, k) => n?.[k], sozluk);
const ceviri = (d) => (k, v = {}) =>
  String(bul(d, k) ?? k).replace(/\{\{(\w+)\}\}/g, (_, a) => v[a]);

const p = (grup, anahtarlar) => ({ coverage: { stats: true }, position_group: grup,
  stats: Object.fromEntries(anahtarlar.map((k) => [k, { p90: 1, pct: null, percentile: 50 }])) });

assert.deepEqual([...TERS].sort(), ["dispossessed", "dribbled_past", "fouls", "goals_conceded"]);
assert.deepEqual(MAC_GRUPLARI.map((g) => g.grup), ["passing", "attack", "defense", "duels", "goalkeeping"]);

assert.deepEqual(macSatirlari([p("ATT", ["xg", "tackles"]), p("MID", ["passes"])]).map((g) => g.grup),
                 ["passing", "attack", "defense"]);
assert.deepEqual(macSatirlari([p("ATT", ["xg"]), null]), [{ grup: "attack", anahtarlar: ["xg"] }]);
assert.deepEqual(macSatirlari([p("GK", ["saves", "passes"]), p("GK", ["saves"])]).map((g) => g.grup),
                 ["goalkeeping", "passing"]);
assert.deepEqual(macSatirlari([p("GK", ["saves"]), p("DEF", ["tackles"])]).map((g) => g.grup),
                 ["defense", "goalkeeping"]);
assert.deepEqual(macSatirlari([{ coverage: { stats: false } }]), []);
assert.deepEqual([...enIyiler([1, 3, null])], [1]);
assert.deepEqual([...enIyiler([2, 1], false)], [1]);
assert.deepEqual([...enIyiler([2, 2])], []);

const zones = { lanes: { left: 28, center: 32, right: 40 } };
assert.equal(bolgeMetni(zones, ceviri(tr)), "Sol %28 · Orta %32 · Sağ %40");
assert.equal(bolgeMetni(zones, ceviri(en)), "Left 28% · Centre 32% · Right 40%");
assert.equal(bolgeMetni(null, ceviri(tr)), null);
