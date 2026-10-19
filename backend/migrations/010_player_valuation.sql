-- Adil piyasa değeri tahminleri (ml.market_value her eğitimde yeniden yazar)
CREATE TABLE core.player_valuation (
    player_id         BIGINT      PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    fair_value_eur    BIGINT      NOT NULL,
    market_value_eur  BIGINT,
    ratio             REAL,        -- adil / piyasa (>1 → değerinin altında)
    factors           JSONB,       -- SHAP: [{"feature", "effect_log10", "value"}]
    computed_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
