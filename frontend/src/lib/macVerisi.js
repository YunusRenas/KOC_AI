// Karşılaştırma sayfası: son 12 ay maç verisi yardımcıları (8.7d)

// Düşük olanın iyi olduğu istatistikler
export const TERS = new Set(["dispossessed", "dribbled_past", "fouls", "goals_conceded"]);

// Backend players_v2_routes.GRUPLAR ile aynı gruplar ve sıra
export const MAC_GRUPLARI = [
  { grup: "passing", anahtarlar: ["passes", "passes_final_third", "chances_created", "long_balls", "crosses", "xa"] },
  { grup: "attack", anahtarlar: ["touches", "touches_opp_box", "dribbles", "total_shots", "xg", "dispossessed"] },
  { grup: "defense", anahtarlar: ["tackles", "interceptions", "recoveries", "clearances", "blocks", "dribbled_past"] },
  { grup: "duels", anahtarlar: ["duels_won", "ground_duels", "aerial_duels", "was_fouled", "fouls"] },
  { grup: "goalkeeping", anahtarlar: ["saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions", "punches"] },
];

// Satırdaki en iyi değer(ler)in sırası; tek oyuncu ya da eşit değerlerde vurgu yok
export function enIyiler(degerler, yuksekIyi = true) {
  const sayilar = degerler.filter((x) => x != null);
  if (sayilar.length < 2) return new Set();
  const hedef = yuksekIyi ? Math.max(...sayilar) : Math.min(...sayilar);
  if (sayilar.every((x) => x === hedef)) return new Set();
  return new Set(degerler.map((x, i) => (x === hedef ? i : null)).filter((i) => i !== null));
}

// Gösterilecek grup ve istatistik satırları; yalnız en az bir profilde p90'ı olanlar
export function macSatirlari(profiller) {
  const var_ = profiller.filter((p) => p?.coverage?.stats && p.stats);
  if (!var_.length) return [];
  const kaleci = var_.some((p) => p.position_group === "GK");
  const hepsiKaleci = var_.every((p) => p.position_group === "GK");
  const sira = hepsiKaleci
    ? ["goalkeeping", "passing"]
    : ["passing", "attack", "defense", "duels", ...(kaleci ? ["goalkeeping"] : [])];
  return sira
    .map((grup) => ({
      grup,
      anahtarlar: MAC_GRUPLARI.find((g) => g.grup === grup).anahtarlar
        .filter((k) => var_.some((p) => p.stats[k]?.p90 != null)),
    }))
    .filter((g) => g.anahtarlar.length);
}

// "Sol %28 · Orta %32 · Sağ %40"; bölge verisi yoksa null
export function bolgeMetni(zones, t) {
  const seritler = zones?.lanes;
  if (!seritler) return null;
  return ["left", "center", "right"]
    .map((k) => t("compare.match.laneValue", { lane: t(`compare.match.lane.${k}`), pct: seritler[k] ?? 0 }))
    .join(" · ");
}
