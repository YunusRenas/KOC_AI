-- Oyuncu başına son 12 ay profili (Aşama 8.7d): bütün ligler toplanır, yüzdelik ana lig + mevki grubuna göre.
CREATE TABLE core.player_profile_12m (
    player_id       BIGINT PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    window_start    DATE NOT NULL,
    window_end      DATE NOT NULL,
    competition_ref TEXT,
    club_id         BIGINT REFERENCES core.clubs(id) ON DELETE SET NULL,
    position_group  TEXT,
    matches         INTEGER NOT NULL DEFAULT 0,
    minutes         REAL NOT NULL DEFAULT 0,
    leagues         JSONB NOT NULL DEFAULT '[]',
    stats           JSONB NOT NULL DEFAULT '{}',
    peer_count      INTEGER,
    heat            INTEGER[],
    heat_matches    INTEGER NOT NULL DEFAULT 0,
    zones           JSONB,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ON core.player_profile_12m (competition_ref, position_group);

ALTER TABLE core.player_similar ADD COLUMN model TEXT NOT NULL DEFAULT 'sezon';
