// Sistem sayfası uyarı kuralları: iş başarısız/kısmi bitti ya da belirtilen süreden eski
export const SAAT = 3600 * 1000;
export const GUN = 24 * SAAT;
export const SINIR = { gonderim: 8 * GUN, hafif: GUN, yedek: 36 * SAAT };   // yedek gecelik çalışır

export function uyariMi(kart, sinirMs, simdi = Date.now()) {
  if (!kart) return true;
  if (kart.durum === "failed" || kart.durum === "partial") return true;
  return !kart.at || simdi - new Date(kart.at).getTime() > sinirMs;
}

// Son çalışma başarılı değilse "son başarılı" zamanı da gösterilir (yalnız kartta bu alan varsa: gönderim)
export function sonBasariliGoster(kart) {
  if (!kart || !("son_basarili" in kart)) return false;
  return kart.son_basarili !== kart.at;
}
