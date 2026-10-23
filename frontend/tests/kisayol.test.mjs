// Esc yalnız paneli kapatır: sayfadaki bir kutu Esc'yi kullanıyorsa (ör. izleme notu düzenleme) panel kapanmaz
import assert from "node:assert/strict";

import { escPaneliKapatsin } from "../src/assistant/kisayol.js";

const panel = { contains: (x) => x === "panel-girdisi" };
const govde = "body";

assert.equal(escPaneliKapatsin({ defaultPrevented: false }, "panel-girdisi", panel, govde), true);
assert.equal(escPaneliKapatsin({ defaultPrevented: false }, govde, panel, govde), true);
assert.equal(escPaneliKapatsin({ defaultPrevented: false }, null, panel, govde), true);
assert.equal(escPaneliKapatsin({ defaultPrevented: false }, "izleme-notu", panel, govde), false);
assert.equal(escPaneliKapatsin({ defaultPrevented: true }, "panel-girdisi", panel, govde), false);

console.log("kisayol: tamam");
