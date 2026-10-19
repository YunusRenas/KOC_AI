-- KOÇ AI — temiz veri katmanı (core şeması)
-- Eski public.unified_* tabloları, eski ekranlar yenileriyle değişene kadar dokunulmadan kalır.

CREATE SCHEMA IF NOT EXISTS core;

-- Her veri toplama çalışmasının kaydı (veri sağlığı paneli bunu okur)
CREATE TABLE core.ingest_runs (
    id              BIGSERIAL PRIMARY KEY,
    source          TEXT        NOT NULL,          -- kaggle_tm, transfermarkt, fotmob
    job             TEXT        NOT NULL,          -- ör. squads, injuries, players
    scope           TEXT,                          -- ör. lig kodu
    status          TEXT        NOT NULL DEFAULT 'running',  -- running, ok, partial, failed
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at     TIMESTAMPTZ,
    items_ok        INTEGER     NOT NULL DEFAULT 0,
    items_failed    INTEGER     NOT NULL DEFAULT 0,
    message         TEXT
);
CREATE INDEX ON core.ingest_runs (source, job, started_at DESC);

-- Takip edilen ligler (ingest/leagues.py ile senkron tutulur)
CREATE TABLE core.competitions (
    key             TEXT PRIMARY KEY,              -- iç anahtar, ör. ENG2
    name            TEXT        NOT NULL,
    country         TEXT        NOT NULL,
    tier            SMALLINT    NOT NULL,          -- 1 = birinci lig, 2 = ikinci lig
    region          TEXT        NOT NULL,          -- top5, turkey, europe2, balkans, south_america, other_europe
    tm_code         TEXT UNIQUE,
    fotmob_id       INTEGER UNIQUE,
    data_level      CHAR(1),                       -- FotMob veri seviyesi: A, B, C
    active          BOOLEAN     NOT NULL DEFAULT true
);

CREATE TABLE core.clubs (
    id              BIGSERIAL PRIMARY KEY,
    name            TEXT        NOT NULL,
    country         TEXT,
    competition_key TEXT REFERENCES core.competitions(key),
    tm_id           INTEGER UNIQUE,
    fotmob_id       INTEGER UNIQUE,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE core.players (
    id                  BIGSERIAL PRIMARY KEY,
    name                TEXT        NOT NULL,
    date_of_birth       DATE,
    nationality         TEXT,
    position            TEXT,                      -- Goalkeeper, Defender, Midfield, Attack
    sub_position        TEXT,                      -- Centre-Back, Left Winger ...
    foot                TEXT,
    height_cm           SMALLINT,
    current_club_id     BIGINT REFERENCES core.clubs(id),
    contract_until      DATE,
    market_value_eur    BIGINT,
    tm_id               INTEGER UNIQUE,
    fotmob_id           INTEGER UNIQUE,
    is_active           BOOLEAN     NOT NULL DEFAULT false,
    last_seen_date      DATE,                      -- son maç veya değerleme tarihi
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON core.players (is_active);
CREATE INDEX ON core.players (current_club_id);

-- Transfermarkt sakatlık geçmişi
CREATE TABLE core.player_injuries (
    id                  BIGSERIAL PRIMARY KEY,
    player_id           BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    season              TEXT,
    injury_raw          TEXT        NOT NULL,      -- sitedeki ham metin
    body_part           TEXT,                      -- normalize: knee, hamstring ...
    category            TEXT,                      -- muscle, ligament, bone, impact, illness, other
    date_from           DATE,
    date_until          DATE,                      -- NULL = hâlâ sakat
    days_out            INTEGER,
    games_missed        INTEGER,
    source              TEXT        NOT NULL DEFAULT 'transfermarkt',
    UNIQUE (player_id, injury_raw, date_from)
);
CREATE INDEX ON core.player_injuries (player_id);

-- Kaynak bazlı sezon istatistikleri (FotMob vb.), esnek JSON
CREATE TABLE core.player_season_stats (
    player_id           BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    source              TEXT        NOT NULL,
    competition_key     TEXT REFERENCES core.competitions(key),
    season              TEXT        NOT NULL,
    minutes             INTEGER,
    stats               JSONB       NOT NULL,      -- {"xg": {"value":..,"per90":..,"pct":..}, ...}
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, source, competition_key, season)
);
