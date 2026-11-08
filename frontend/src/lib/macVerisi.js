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
  { grup: "physical", anahtarlar: ["distance", "running_distance", "sprint_distance", "sprints", "top_speed"] },
];

// Koşu verisi: metre → km; en yüksek hız 90 dk değeri değil, dönemin en büyüğü (value)
const FIZIKSEL_BICIM = {
  distance: (s, f) => `${f.ondalik(s.p90 / 1000, 1)} km`,
  running_distance: (s, f) => `${f.ondalik(s.p90 / 1000, 1)} km`,
  sprint_distance: (s, f) => `${f.ondalik(s.p90, 0)} m`,
  sprints: (s, f) => f.ondalik(s.p90, 1),
  top_speed: (s, f, t) => `${f.ondalik(s.value, 1)} ${t("player.kmh")}`,
};

export const EN_BUYUK = new Set(["top_speed"]);
export const FIZIKSEL_ANAHTARLAR = new Set(Object.keys(FIZIKSEL_BICIM));

// Fiziksel istatistiğin metni; fiziksel değilse null (çağıran olağan 90 dk biçimini kullanır)
export function fizikselMetin(k, s, f, t) {
  const bicim = FIZIKSEL_BICIM[k];
  return bicim ? bicim(s, f, t) : null;
}

// Satırda gösterilecek sayı: en yüksek hızda value, diğerlerinde p90
export function gosterilenDeger(k, s) {
  return EN_BUYUK.has(k) ? s?.value : s?.p90;
}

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
    ? ["goalkeeping", "passing", "physical"]
    : ["passing", "attack", "defense", "duels", ...(kaleci ? ["goalkeeping"] : []), "physical"];
  return sira
    .map((grup) => ({
      grup,
      anahtarlar: MAC_GRUPLARI.find((g) => g.grup === grup).anahtarlar
        .filter((k) => var_.some((p) => gosterilenDeger(k, p.stats[k]) != null)),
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
