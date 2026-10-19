-- Sakatlık şiddet sınıfı (UEFA uzlaşı tanımı: minimal 1-3, mild 4-7, moderate 8-28, severe >28 gün)
ALTER TABLE core.player_injuries ADD COLUMN severity TEXT;
CREATE INDEX ON core.player_injuries (category);
