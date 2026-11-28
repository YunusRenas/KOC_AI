// Sistem sayfası uyarı kuralları testi (npm test)
import assert from "node:assert/strict";
import test from "node:test";

import { SAAT, SINIR, sonBasariliGoster, uyariMi } from "../src/lib/sistemUyari.js";

const simdi = Date.parse("2026-11-28T12:00:00Z");
const kart = (saatOnce, durum = "ok") => ({ at: new Date(simdi - saatOnce * SAAT).toISOString(), durum });

test("yedek 36 saati aşınca uyarır, altında uyarmaz", () => {
  assert.equal(uyariMi(kart(35), SINIR.yedek, simdi), false);
  assert.equal(uyariMi(kart(37), SINIR.yedek, simdi), true);
});

test("başarısız/kısmi ve hiç çalışmamış uyarır", () => {
  assert.equal(uyariMi(kart(1, "failed"), SINIR.yedek, simdi), true);
  assert.equal(uyariMi(kart(1, "partial"), SINIR.hafif, simdi), true);
  assert.equal(uyariMi(null, SINIR.yedek, simdi), true);
});

test("gönderim 8 gün, hafif 24 saat sınırı", () => {
  assert.equal(uyariMi(kart(24 * 7), SINIR.gonderim, simdi), false);
  assert.equal(uyariMi(kart(24 * 9), SINIR.gonderim, simdi), true);
  assert.equal(uyariMi(kart(25), SINIR.hafif, simdi), true);
});

test("son başarılı yalnız son çalışmadan farklıysa gösterilir", () => {
  const at = "2026-11-28T10:00:00+00:00";
  assert.equal(sonBasariliGoster({ at, durum: "ok", son_basarili: at }), false);
  assert.equal(sonBasariliGoster({ at, durum: "failed", son_basarili: "2026-11-21T10:00:00+00:00" }), true);
  assert.equal(sonBasariliGoster({ at, durum: "failed", son_basarili: null }), true);
  assert.equal(sonBasariliGoster({ at, durum: "failed" }), false);
  assert.equal(sonBasariliGoster(null), false);
});
