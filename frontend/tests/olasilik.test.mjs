// Olasılık gösterimi testi (npm test): model %99,5'i "%100" diye kesinmiş gibi göstermesin
import assert from "node:assert/strict";

import { olasilikMetni } from "../src/lib/olasilik.js";

assert.equal(olasilikMetni(0.995, "tr"), "%99+");
assert.equal(olasilikMetni(0.99, "en"), "99%+");
assert.equal(olasilikMetni(0.94, "tr"), "%94");
assert.equal(olasilikMetni(0.94, "en"), "94%");
assert.equal(olasilikMetni(0.0049, "tr"), "%0");
assert.equal(olasilikMetni(null, "tr"), "—");
assert.equal(olasilikMetni(undefined, "en"), "—");
