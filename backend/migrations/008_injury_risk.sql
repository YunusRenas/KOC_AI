-- Sakatlık yatkınlığı tahminleri (ml.injury_risk her eğitimde yeniden yazar)
CREATE TABLE core.player_injury_risk (
    player_id       BIGINT      PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    p_injury_180    REAL        NOT NULL,
    p_injury_365    REAL        NOT NULL,
    percentile      REAL,                   -- aynı pozisyondaki oyunculara göre (yüksek = daha riskli)
    model           TEXT        NOT NULL,
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
