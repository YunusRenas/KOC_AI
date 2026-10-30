// Brifing olayları: okunmamış ayrımı ve olay → çeviri anahtarı + ham parametreler.
// Biçimlendirme (tarih, euro) bileşende useFormat ile yapılır; burada dil bilgisi yok.

const TEK = ["contract_extended", "contract_expiring", "inactive", "form_up", "form_down",
             "minutes_lost"];

export const ANAHTARLAR = [
  "injury_new", "injury_new_noDate", "injury_return", "injury_return_noDays", "injury_extended",
  "injury_extended_noFrom", "injury_extended_noDate", "club_change", "club_change_fee",
  "value_up", "value_down", ...TEK,
].map((k) => `briefing.event.${k}`);

// Sıra sunucudan gelir (okunmamış önce, sonra tarih ve önem)
export function grupla(olaylar, readUpto) {
  return {
    yeni: olaylar.filter((o) => o.id > readUpto),
    onceki: olaylar.filter((o) => o.id <= readUpto),
  };
}

export function olayAnahtari({ type, details = {} }) {
  const varyant = {
    injury_new: details.until ? "injury_new" : "injury_new_noDate",
    injury_return: details.days != null ? "injury_return" : "injury_return_noDays",
    // Yeniden açılan sakatlıkta önceki tahmini dönüş bilinmeyebilir; TM yeni tarih vermeyebilir
    injury_extended: !details.to ? "injury_extended_noDate" : !details.from ? "injury_extended_noFrom" : "injury_extended",
    club_change: details.fee_eur ? "club_change_fee" : "club_change",
    value_change: details.pct > 0 ? "value_up" : "value_down",
  }[type];
  return `briefing.event.${varyant ?? type}`;
}

export function olayParametreleri({ details = {} }) {
  return {
    until: details.until,
    days: details.days,
    from: details.from,
    to: details.to,
    fromClub: details.from_club,
    toClub: details.to_club,
    fee: details.fee_eur,
    pct: details.pct == null ? null : Math.abs(details.pct),
    last5: details.last5,
    season: details.season,
    minutes: details.minutes,
  };
}
