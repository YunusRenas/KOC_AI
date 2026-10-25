// 0–1 olasılık → "%94" / "94%". %99 ve üstü "%99+": model hiçbir zaman kesin değildir,
// %99,5'i "%100" diye göstermek yanıltır.
export function olasilikMetni(p, dil) {
  if (p === null || p === undefined) return "—";
  const tr = dil !== "en";
  if (p >= 0.99) return tr ? "%99+" : "99%+";
  const sayi = Math.round(p * 100);
  return tr ? `%${sayi}` : `${sayi}%`;
}
