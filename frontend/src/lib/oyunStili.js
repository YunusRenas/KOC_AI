// Maç istatistikleri / ısı haritası yardımcıları (saf işlevler; arayüz OyunBolumu.jsx'te)

export const GRUP_ANAHTARLARI = ["goalkeeping", "passing", "attack", "defense", "duels"];

export const ISTATISTIK_ANAHTARLARI = [
  "saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions", "punches",
  "passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa",
  "touches", "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed",
  "tackles", "interceptions", "recoveries", "clearances", "blocks", "dribbled_past",
  "duels_won", "ground_duels", "aerial_duels", "was_fouled", "fouls",
];

const SAHA_X = 105;
const SAHA_Y = 68;

// Izgara düz dizi: indeks = satır × sütun sayısı + sütun. Sütun saha boyunca (x), satır enine (y).
// Dikey sahada hücum yukarı: sütun c → üstten ters çevrilmiş y, satır r → soldan x.
export function hucre(i, cols, rows) {
  const c = i % cols;
  const r = Math.floor(i / cols);
  const h = SAHA_X / cols;

  return { x: (r * SAHA_Y) / rows, y: SAHA_X - (c + 1) * h, w: SAHA_Y / rows, h };
}

// FotMob (x: rakip kaleye doğru 0-105, y: 0 = hücum eden takımın solu) → dikey saha
export function nokta({ x, y }) {
  return { cx: y, cy: SAHA_X - x };
}

export function yuzdelikTonu(p) {
  if (p == null) return null;
  if (p >= 67) return "high";
  return p >= 34 ? "mid" : "low";
}
