-- Proaktif uyarılar ve brifing (Aşama 8.6).
-- player_snapshot: oyuncu başına son durum fotoğrafı; yenisiyle karşılaştırılıp olay üretilir.
-- player_events: olay günlüğü (silinmez; brifing son 30 günü gösterir).
-- briefing_state: sahip başına kendi kulübü ve okunan son olay (owner: Aşama 10'a kadar 'local').
CREATE TABLE core.player_snapshot (
    player_id       BIGINT      PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    taken_on        DATE        NOT NULL,
    club_id         BIGINT,
    contract_until  DATE,
    is_active       BOOLEAN     NOT NULL,
    market_value_eur BIGINT,
    injury_key      TEXT,                                -- "<başlangıç>|<ham metin>"
    injury_from     DATE,
    injury_until    DATE,
    form_state      TEXT,                                -- normal, high, low
    minutes_state   TEXT                                 -- regular, lost
);

CREATE TABLE core.player_events (
    id              BIGSERIAL   PRIMARY KEY,
    player_id       BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    type            TEXT        NOT NULL,
    happened_on     DATE        NOT NULL,
    details         JSONB       NOT NULL DEFAULT '{}',
    dedup_key       TEXT        NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON core.player_events (player_id, created_at DESC);
CREATE INDEX ON core.player_events (created_at DESC);

CREATE TABLE core.briefing_state (
    owner           TEXT        PRIMARY KEY,
    my_club_id      BIGINT      REFERENCES core.clubs(id) ON DELETE SET NULL,
    read_upto       BIGINT      NOT NULL DEFAULT 0,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
