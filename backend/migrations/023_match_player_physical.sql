-- Maç başı koşu verisi (FotMob physical_metrics; şimdilik yalnız Premier Lig).
-- distance, running_distance, sprint_distance: metre; sprints: adet; top_speed: km/s.
-- Mesafe yoksa hepsi null (oynamayan yedek, verisiz maç, diğer ligler); mesafe varsa eksik sprint alanları 0.
ALTER TABLE core.match_player_stats
    ADD COLUMN distance         REAL,
    ADD COLUMN running_distance REAL,
    ADD COLUMN sprint_distance  REAL,
    ADD COLUMN sprints          REAL,
    ADD COLUMN top_speed        REAL;
