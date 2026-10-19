// FotMob istatistik anahtarları → Türkçe ad. per90 = 90 dakika başına, pct90 = aynı
// pozisyondaki oyunculara göre yüzdelik dilim (0-100, yüksek = iyi; FotMob ters
// istatistiklerde, ör. yenilen gol, dilimi zaten ters çevirir).
export const ISTATISTIK = {
  goals: "Gol",
  assists: "Asist",
  expected_goals: "Beklenen gol (xG)",
  non_penalty_xg: "Penaltısız xG",
  expected_goals_on_target: "İsabetli şut xG'si (xGOT)",
  expected_assists: "Beklenen asist (xA)",
  shots: "Şut",
  ShotsOnTarget: "İsabetli şut",
  headed_shots: "Kafa şutu",
  chances_created: "Gol şansı yaratma",
  big_chance_created_team_title: "Büyük şans yaratma",
  touches_opp_box: "Rakip ceza sahasında topla buluşma",
  dribbles_succeeded: "Başarılı çalım",
  successful_passes: "İsabetli pas",
  successful_passes_accuracy: "Pas isabeti",
  long_balls_accurate: "İsabetli uzun top",
  line_breaking_passes: "Hat kıran pas",
  crosses_succeeeded: "İsabetli orta",
  touches: "Topla buluşma",
  fouls_won: "Kazanılan faul",
  dispossessed: "Top kaybı",
  recoveries: "Top kazanma",
  poss_won_att_3rd_team_title: "Hücum bölgesinde top kazanma",
  defensive_actions: "Savunma aksiyonu",
  "matchstats.headers.tackles": "Top çalma (tackle)",
  interceptions: "Pas arası",
  clearances: "Uzaklaştırma",
  blocked_shots: "Engellenen şut",
  duel_won: "Kazanılan ikili mücadele",
  duel_won_percent: "İkili mücadele başarısı",
  aerials_won: "Kazanılan hava topu",
  aerials_won_percent: "Hava topu başarısı",
  dribbled_past: "Çalımla geçilme",
  fouls: "Yapılan faul",
  saves: "Kurtarış",
  save_percentage: "Kurtarış yüzdesi",
  goals_prevented: "Önlenen gol",
  goals_conceded: "Yenilen gol",
  clean_sheet_team_title: "Gol yemeden biten maç",
  keeper_sweeper: "Libero kaleci çıkışı",
  keeper_high_claim: "Yüksek top hakimiyeti",
  physical_metrics_distance_covered: "Koşu mesafesi",
  physical_metrics_number_of_sprints: "Sprint sayısı",
  physical_metrics_topspeed: "En yüksek hız",
  rating: "FotMob reytingi",
};

// Pozisyona göre profilde gösterilecek istatistikler (sırasıyla)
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

export const FIZIKSEL = ["physical_metrics_distance_covered", "physical_metrics_number_of_sprints",
                         "physical_metrics_topspeed"];

export function yuzde(anahtar) {
  return anahtar.includes("accuracy") || anahtar.includes("percent") || anahtar === "save_percentage";
}
