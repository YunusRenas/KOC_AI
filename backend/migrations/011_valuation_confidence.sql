-- Adil değer tahmininin güven seviyesi: high / medium / low
-- high: lig + kulüp Elo'su var, 900+ dk, aynı ligde; medium: kulüp Elo'su var, 450+ dk; low: kulüp Elo'su yok
ALTER TABLE core.player_valuation ADD COLUMN confidence TEXT;
