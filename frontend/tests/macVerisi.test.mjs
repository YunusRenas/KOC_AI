// Maç verisi yardımcıları (8.7d) (npm test)
import assert from "node:assert/strict";

import en from "../src/i18n/en.js";
import tr from "../src/i18n/tr.js";
import { MAC_GRUPLARI, TERS, bolgeMetni, enIyiler, fizikselMetin, macSatirlari } from "../src/lib/macVerisi.js";

const bul = (sozluk, yol) => yol.split(".").reduce((n, k) => n?.[k], sozluk);
const ceviri = (d) => (k, v = {}) =>
  String(bul(d, k) ?? k).replace(/\{\{(\w+)\}\}/g, (_, a) => v[a]);

const p = (grup, anahtarlar) => ({ coverage: { stats: true }, position_group: grup,
  stats: Object.fromEntries(anahtarlar.map((k) => [k, { p90: 1, pct: null, percentile: 50 }])) });

assert.deepEqual([...TERS].sort(), ["dispossessed", "dribbled_past", "fouls", "goals_conceded"]);
assert.deepEqual(MAC_GRUPLARI.map((g) => g.grup), ["passing", "attack", "defense", "duels", "goalkeeping", "physical"]);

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

// Koşu verisi: en yüksek hızın p90'ı yok, value var; grup yine görünür ve en sonda
const hizli = { coverage: { stats: true }, position_group: "MID",
  stats: { passes: { p90: 40, percentile: 50 }, top_speed: { p90: null, value: 34.2, percentile: 80 } } };
assert.deepEqual(macSatirlari([hizli]), [{ grup: "passing", anahtarlar: ["passes"] }, { grup: "physical", anahtarlar: ["top_speed"] }]);
assert.deepEqual(macSatirlari([p("GK", ["saves", "distance"])]).map((g) => g.grup), ["goalkeeping", "physical"]);

const f = { ondalik: (v, b) => v.toFixed(b).replace(".", ",") };
assert.equal(fizikselMetin("distance", { p90: 10432 }, f, ceviri(tr)), "10,4 km");
assert.equal(fizikselMetin("running_distance", { p90: 2100 }, f, ceviri(tr)), "2,1 km");
assert.equal(fizikselMetin("sprint_distance", { p90: 151.6 }, f, ceviri(tr)), "152 m");
assert.equal(fizikselMetin("sprints", { p90: 12.34 }, f, ceviri(tr)), "12,3");
assert.equal(fizikselMetin("top_speed", { p90: null, value: 34.2 }, f, ceviri(tr)), "34,2 km/sa");
assert.equal(fizikselMetin("top_speed", { value: 34.2 }, f, ceviri(en)), "34,2 km/h");
assert.equal(fizikselMetin("passes", { p90: 40 }, f, ceviri(tr)), null);

// Bundesliga sezon toplamı (12 ay profilinde source alanıyla): grup görünür, Premier Lig dışı oyuncuda da
const bl = { coverage: { stats: true }, position_group: "MID",
  stats: { distance: { p90: 9922.2, percentile: 70, source: "bundesliga" }, top_speed: { p90: null, value: 32.09, source: "bundesliga" } } };
assert.deepEqual(macSatirlari([bl]), [{ grup: "physical", anahtarlar: ["distance", "top_speed"] }]);
assert.equal(bul(tr, "physical.noDataShort"), "koşu verisi yok");
assert.ok(bul(en, "physical.seasonTotal") && bul(tr, "physical.bundesligaNote"));
