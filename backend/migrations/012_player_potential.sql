-- Genç oyuncu potansiyeli (ml.potential her eğitimde yeniden yazar)
CREATE TABLE core.player_potential (
    player_id       BIGINT      PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    value_now_eur   BIGINT      NOT NULL,
    value_2y_eur    BIGINT      NOT NULL,      -- tahmini 2 yıl sonraki değer
    growth_factor   REAL        NOT NULL,      -- value_2y / value_now
    percentile      REAL,                      -- 23 yaş altı oyuncular arasında (yüksek = daha çok potansiyel)
    factors         JSONB,
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
