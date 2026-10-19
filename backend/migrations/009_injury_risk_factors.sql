-- Oyuncu başına riski en çok artıran/azaltan etkenler (Cox katkıları)
-- [{"feature": "injuries_365", "effect": 0.21, "value": 3}, ...]
ALTER TABLE core.player_injury_risk ADD COLUMN factors JSONB;
