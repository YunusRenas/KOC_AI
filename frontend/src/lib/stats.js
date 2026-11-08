// Profilde pozisyona göre gösterilecek FotMob istatistikleri (sırasıyla).
// Adları dil sözlüğünde: i18n/{tr,en}.js → domain.stat
// per90 = 90 dakika başına, pct90 = aynı pozisyondaki oyunculara göre yüzdelik dilim (0-100,
// yüksek = iyi; FotMob ters istatistiklerde, ör. yenilen gol, dilimi zaten ters çevirir).
export const POZISYON_ISTATISTIKLERI = {
  Attack: ["goals", "expected_goals", "non_penalty_xg", "shots", "assists", "expected_assists",
           "chances_created", "dribbles_succeeded", "touches_opp_box", "poss_won_att_3rd_team_title"],
  Midfield: ["successful_passes", "successful_passes_accuracy", "line_breaking_passes", "chances_created",
             "expected_assists", "dribbles_succeeded", "recoveries", "interceptions", "duel_won_percent",
             "expected_goals"],
  Defender: ["matchstats.headers.tackles", "interceptions", "clearances", "blocked_shots", "aerials_won_percent",
             "duel_won_percent", "recoveries", "dribbled_past", "long_balls_accurate", "successful_passes_accuracy"],
  Goalkeeper: ["saves", "save_percentage", "goals_prevented", "clean_sheet_team_title", "keeper_sweeper",
               "keeper_high_claim", "long_balls_accurate", "successful_passes_accuracy"],
};

// Keşif ve profil (“daha ucuz bul”) aynı bütçe basamaklarını kullanır
export const BUTCELER = [500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000, 25_000_000, 50_000_000];

export const FIZIKSEL = ["physical_metrics_distance_covered", "physical_metrics_number_of_sprints",
                         "physical_metrics_intensive_runs", "physical_metrics_topspeed"];

export function yuzde(anahtar) {
  return anahtar.includes("accuracy") || anahtar.includes("percent") || anahtar === "save_percentage";
}
