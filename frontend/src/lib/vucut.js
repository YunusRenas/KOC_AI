// Vücut haritası: sakatlık kayıtlarını bölgelere toplar ve figürü tanımlar.
// Her bölge tek görünümde (ön ya da arka) durur; sol/sağ şekiller aynı bölgeye aittir.
// Koordinatlar 120 × 260'lık bir figür içindir; orta eksen x = 60.
//
// Bölge şekilleri kaba bantlardır: çizimde silüete kırpılır, böylece boyanan alan uzvun kendi
// biçimini alır (kırmızı uyluk kutu değil uyluk olarak görünür). Bantlar birbiriyle çakışmaz.

const kutu = (x, y, w, h) => ({ tip: "rect", x, y, w, h });
const ciftKutu = (x, y, w, h) => [kutu(x, y, w, h), kutu(120 - x - w, y, w, h)];
const ciftElips = (cx, cy, rx, ry) => [{ tip: "ellipse", cx, cy, rx, ry }, { tip: "ellipse", cx: 120 - cx, cy, rx, ry }];
const yol = (d) => ({ tip: "path", d });

export const BOLGELER = [
  { anahtar: "head", gorunum: "on", sekiller: [kutu(40, 0, 40, 36)] },
  { anahtar: "shoulder", gorunum: "on", sekiller: ciftElips(28, 55, 10, 11.5) },
  { anahtar: "chest", gorunum: "on", sekiller: [kutu(36, 39, 48, 37)] },
  { anahtar: "abdomen", gorunum: "on", sekiller: [kutu(37, 76, 46, 30)] },
  { anahtar: "arm", gorunum: "on", sekiller: ciftKutu(6, 66, 30, 86) },
  // Kalça ve kasık, kasık çizgileriyle (CIZGILER.on) ayrılır
  { anahtar: "hip", gorunum: "on", sekiller: [yol("M30 106 L40 106 Q50 112 58 121 L59.5 127 L30 127 Z"),
                                              yol("M90 106 L80 106 Q70 112 62 121 L60.5 127 L90 127 Z")] },
  { anahtar: "groin", gorunum: "on", sekiller: [yol("M40 106 L80 106 Q70 112 62 121 L60 124 L58 121 Q50 112 40 106 Z")] },
  { anahtar: "thigh", gorunum: "on", sekiller: ciftKutu(30, 127, 29.5, 37) },
  { anahtar: "knee", gorunum: "on", sekiller: ciftKutu(32, 164, 27.5, 16) },
  { anahtar: "ankle", gorunum: "on", sekiller: ciftKutu(36, 224, 23.5, 12) },
  { anahtar: "foot", gorunum: "on", sekiller: ciftKutu(34, 236, 25.5, 20) },
  { anahtar: "back", gorunum: "arka", sekiller: [kutu(37, 40, 46, 66)] },
  { anahtar: "hamstring", gorunum: "arka", sekiller: ciftKutu(30, 125, 29.5, 41) },
  { anahtar: "calf", gorunum: "arka", sekiller: ciftKutu(34, 180, 25.5, 36) },
  { anahtar: "achilles", gorunum: "arka", sekiller: ciftKutu(36, 216, 23.5, 16) },
];

// Silüetin sol yarısı: tepeden (60,5) başlayıp kasıkta (60,124) biten kübik eğriler.
// Her öğe [kontrol1, kontrol2, bitiş]. Sağ yarı bunun aynası; figür tam simetrik.
const YARI = [
  [60, 5],
  [[52, 5], [47, 12], [47, 20]],          // kafa
  [[47, 28], [51, 34], [54, 36]],         // çene
  [[54, 37], [54, 39], [54, 40]],         // boyun
  [[48, 43], [38, 44], [33, 47]],         // trapez
  [[26, 50], [23, 57], [23, 64]],         // omuz
  [[22, 78], [20, 88], [20, 96]],         // üst kol, dirsek
  [[19, 108], [17, 120], [16, 130]],      // ön kol
  [[15, 136], [13, 142], [15, 146]],      // el
  [[17, 150], [22, 148], [22, 142]],
  [[22, 136], [23, 132], [24, 128]],      // bilek iç
  [[26, 116], [28, 106], [29, 96]],       // ön kol iç
  [[30, 86], [32, 76], [35, 68]],         // üst kol iç, koltuk altı
  [[37, 80], [38, 90], [39, 98]],         // gövde yanı, bel
  [[38, 104], [37, 108], [37, 114]],      // kalça
  [[36, 130], [37, 150], [40, 170]],      // uyluk dış, diz
  [[41, 180], [40, 190], [41, 200]],      // baldır dış
  [[42, 212], [44, 222], [45, 230]],      // ayak bileği
  [[44, 236], [41, 242], [41, 246]],      // ayak dış
  [[41, 250], [46, 251], [52, 250]],      // parmaklar
  [[55, 249], [56, 246], [55, 240]],      // ayak iç
  [[55, 234], [55, 230], [55, 228]],      // bilek iç
  [[56, 215], [57, 205], [56, 195]],      // baldır iç
  [[56, 185], [56, 178], [56, 172]],      // diz iç
  [[57, 160], [58, 140], [60, 124]],      // uyluk iç, kasık
];

const ayna = ([x, y]) => [120 - x, y];
const nokta = (p) => p.join(" ");

// Sol yarıyı aşağı, aynasını geri yukarı çizer: tek parça, simetrik silüet yolu
export function govdeYolu(yari = YARI) {
  const [bas, ...egriler] = yari;
  const uclar = [bas, ...egriler.map((e) => e[2])];
  let d = `M${nokta(bas)}`;
  for (const [k1, k2, son] of egriler) d += ` C${nokta(k1)} ${nokta(k2)} ${nokta(son)}`;
  for (let i = egriler.length - 1; i >= 0; i--) {
    const [k1, k2] = egriler[i];
    d += ` C${nokta(ayna(k2))} ${nokta(ayna(k1))} ${nokta(ayna(uclar[i]))}`;
  }
  return `${d} Z`;
}

// Anatomik ince çizgiler (etkileşimsiz): figürü bir şema gibi okutur
const ciftYol = (d, aynali) => [d, aynali];
export const CIZGILER = {
  on: [
    ...ciftYol("M54 43 Q44 44 35 48", "M66 43 Q76 44 85 48"),             // köprücük
    ...ciftYol("M39 70 Q49 75 59 71", "M81 70 Q71 75 61 71"),             // göğüs alt çizgisi
    "M60 74 L60 104",                                                       // karın orta hattı
    ...ciftYol("M40 104 Q50 112 58 121", "M80 104 Q70 112 62 121"),       // kasık
    ...ciftYol("M44 168 Q48 162 52 168 Q48 176 44 168", "M76 168 Q72 162 68 168 Q72 176 76 168"), // diz kapağı
  ],
  arka: [
    "M60 40 L60 104",                                                       // omurga
    ...ciftYol("M45 50 Q39 60 46 72", "M75 50 Q81 60 74 72"),             // kürek kemiği
    "M60 106 L60 122",                                                      // kalça yarığı
    ...ciftYol("M41 122 Q50 128 59 124", "M79 122 Q70 128 61 124"),       // kalça kıvrımı
    ...ciftYol("M43 170 Q49 173 55 170", "M77 170 Q71 173 65 170"),       // diz arkası
  ],
};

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
