-- FotMob maç kayıtlarında turnuva adı (takip etmediğimiz kupalar için gerekli)
ALTER TABLE core.player_matches ADD COLUMN league_name TEXT;
