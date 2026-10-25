// Vücut haritası: sakatlık kayıtlarını bölgelere toplar ve silüet şekillerini tanımlar.
// Her bölge tek görünümde (ön ya da arka) durur; sol/sağ şekiller aynı bölgeye aittir.
// Koordinatlar 120 × 260'lık bir figür içindir.

const elips = (cx, cy, rx, ry) => ({ tip: "ellipse", cx, cy, rx, ry });
const kutu = (x, y, w, h, r = 6) => ({ tip: "rect", x, y, w, h, r });
const ciftElips = (cx, cy, rx, ry) => [elips(cx, cy, rx, ry), elips(120 - cx, cy, rx, ry)];
const ciftKutu = (x, y, w, h, r) => [kutu(x, y, w, h, r), kutu(120 - x - w, y, w, h, r)];

export const BOLGELER = [
  { anahtar: "head", gorunum: "on", sekiller: [elips(60, 20, 13, 16)] },
  { anahtar: "shoulder", gorunum: "on", sekiller: ciftElips(35, 50, 11, 8) },
  { anahtar: "chest", gorunum: "on", sekiller: [kutu(40, 44, 40, 30)] },
  { anahtar: "abdomen", gorunum: "on", sekiller: [kutu(42, 76, 36, 28)] },
  { anahtar: "arm", gorunum: "on", sekiller: ciftKutu(16, 58, 12, 70) },
  { anahtar: "hip", gorunum: "on", sekiller: ciftElips(43, 111, 9, 7) },
  { anahtar: "groin", gorunum: "on", sekiller: [elips(60, 117, 7, 7)] },
  { anahtar: "thigh", gorunum: "on", sekiller: ciftKutu(40, 122, 16, 45, 7) },
  { anahtar: "knee", gorunum: "on", sekiller: ciftElips(48, 174, 8, 7) },
  { anahtar: "ankle", gorunum: "on", sekiller: ciftElips(48, 230, 6, 5) },
  { anahtar: "foot", gorunum: "on", sekiller: ciftElips(46, 244, 9, 6) },
  { anahtar: "back", gorunum: "arka", sekiller: [kutu(40, 44, 40, 60)] },
  { anahtar: "hamstring", gorunum: "arka", sekiller: ciftKutu(40, 122, 16, 45, 7) },
  { anahtar: "calf", gorunum: "arka", sekiller: ciftKutu(42, 184, 13, 32) },
  { anahtar: "achilles", gorunum: "arka", sekiller: ciftKutu(45, 218, 7, 12, 3) },
];

// Bölge olmayan gövde parçaları (sadece silüet için)
const GOVDE = [
  elips(60, 20, 13, 16), kutu(54, 34, 12, 10, 3), ...ciftElips(35, 50, 11, 8), kutu(40, 44, 40, 62),
  ...ciftKutu(16, 58, 12, 70), ...ciftElips(22, 133, 6, 7), kutu(40, 104, 40, 20, 8),
  ...ciftKutu(40, 122, 16, 45, 7), ...ciftElips(48, 174, 8, 7), ...ciftKutu(42, 180, 13, 50),
  ...ciftElips(46, 244, 9, 6),
];
export const SILUET = { on: GOVDE, arka: GOVDE };

// Transfermarkt'ta "sakatlık", "bacak problemi" gibi genel yazılmış kayıtlar haritada gösterilemez
const BELIRSIZ = new Set(["general", "leg"]);
const HARITADA = new Set(BOLGELER.map((b) => b.anahtar));

export function pencereBaslangici(pencere, bugun = new Date()) {
  if (pencere !== "3y") return null;
  const bas = new Date(bugun);
  bas.setFullYear(bas.getFullYear() - 3);
  return bas;
}

export function pencerede(kayit, baslangic) {
  return !baslangic || (kayit.date_from && new Date(kayit.date_from) >= baslangic);
}

// Hastalık bir bölgeye ait değildir; haritada ve "belirsiz" sayımında yer almaz
export function bolgesi(kayit) {
  if (kayit.category === "illness") return null;
  if (!kayit.body_part || BELIRSIZ.has(kayit.body_part)) return "belirsiz";
  return HARITADA.has(kayit.body_part) ? kayit.body_part : "belirsiz";
}

export function bolgeOzeti(kayitlar, baslangic) {
  const bolgeler = {};
  let belirsiz = 0;

  for (const k of kayitlar) {
    if (!pencerede(k, baslangic)) continue;
    const b = bolgesi(k);
    if (b === null) continue;
    if (b === "belirsiz") {
      belirsiz += 1;
      continue;
    }
    bolgeler[b] ??= { adet: 0, gun: 0 };
    bolgeler[b].adet += 1;
    bolgeler[b].gun += k.days_out || 0;
  }

  const enCokGun = Math.max(0, ...Object.values(bolgeler).map((x) => x.gun));
  return { bolgeler, belirsiz, enCokGun };
}
