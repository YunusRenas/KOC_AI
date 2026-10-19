// Türkçe biçimlendirme yardımcıları

const sayi1 = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 1 });
const sayi0 = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });
const tarihFmt = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", year: "numeric" });
const kisaTarih = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short" });

export function euro(deger) {
  if (deger === null || deger === undefined) return "—";
  if (deger >= 1e6) return `${sayi1.format(deger / 1e6)} mn €`;
  if (deger >= 1e3) return `${sayi0.format(deger / 1e3)} bin €`;
  return `${sayi0.format(deger)} €`;
}

export function tarih(iso) {
  return iso ? tarihFmt.format(new Date(iso)) : "—";
}

export function gunAy(iso) {
  return iso ? kisaTarih.format(new Date(iso)) : "—";
}

export function ondalik(deger, basamak = 2) {
  if (deger === null || deger === undefined) return "—";
  return new Intl.NumberFormat("tr-TR", { maximumFractionDigits: basamak }).format(deger);
}

export const POZISYON = {
  Goalkeeper: "Kaleci",
  Defender: "Defans",
  Midfield: "Orta saha",
  Attack: "Hücum",
};

export const ALT_POZISYON = {
  Goalkeeper: "Kaleci",
  "Centre-Back": "Stoper",
  "Left-Back": "Sol bek",
  "Right-Back": "Sağ bek",
  Defender: "Defans",
  "Defensive Midfield": "Ön libero",
  "Central Midfield": "Merkez orta saha",
  "Attacking Midfield": "On numara",
  "Left Midfield": "Sol orta saha",
  "Right Midfield": "Sağ orta saha",
  Midfield: "Orta saha",
  "Left Winger": "Sol kanat",
  "Right Winger": "Sağ kanat",
  "Centre-Forward": "Santrfor",
  "Second Striker": "İkinci forvet",
  Attack: "Hücum",
};

export function pozisyonAdi(oyuncu) {
  return ALT_POZISYON[oyuncu.sub_position] ?? POZISYON[oyuncu.position] ?? "—";
}

export const AYAK = { right: "Sağ", left: "Sol", both: "İki ayak", Right: "Sağ", Left: "Sol" };

export const BOLGE = {
  turkey: "Türkiye",
  top5: "Avrupa'nın 5 büyük ligi",
  europe2: "Avrupa 2. ligleri",
  balkans: "Balkanlar",
  south_america: "Güney Amerika",
};

export const VERI_SEVIYESI = {
  A: "Tam veri: xG, şut, pas ve reyting var",
  B: "Orta veri: reyting ve istatistikler var, xG yok",
  C: "Temel veri: sadece gol, asist, dakika ve kart var",
};
