-- Maç tahmini (Aşama 7): lig içi Dixon-Coles takım güçleri. ml.match_model her eğitimde baştan yazar.
-- team_key: Elo geçmişindeki kulüp anahtarı ('tm:<Transfermarkt id>' ya da 'fm:<FotMob id>').
-- Ligin ortak parametreleri (ortalama, iç saha, rho) ve karışım ayarları models/match_model.json'da.
CREATE TABLE core.team_strength (
    league_ref      TEXT        NOT NULL,
    team_key        TEXT        NOT NULL,
    club_id         BIGINT      REFERENCES core.clubs(id) ON DELETE SET NULL,
    attack          REAL        NOT NULL,   -- log ölçeğinde, lig ortalaması ≈ 0 (yüksek = çok gol atar)
    defence         REAL        NOT NULL,   -- log ölçeğinde (yüksek = az gol yer)
    matches         INTEGER     NOT NULL,   -- pencere içindeki maç sayısı
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league_ref, team_key)
);
CREATE INDEX ON core.team_strength (club_id);
