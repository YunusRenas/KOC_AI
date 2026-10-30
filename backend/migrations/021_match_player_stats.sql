-- Maç bazında oyuncu istatistikleri ve ısı haritası dokunuşları (Aşama 8.7a).
-- match_player_stats: FotMob maç sayfasındaki oyuncu istatistikleri; kesirliler <ad>_ok / <ad>_total.
-- match_player_touches: oyuncunun maçtaki dokunuş noktaları (0-105, 0-68 saha koordinatı).
-- player_match_profile: oyuncu x sezon x lig özeti (90 dk değerleri, yüzdelikler, ısı ızgarası).
CREATE TABLE core.match_player_stats (
    source          TEXT     NOT NULL DEFAULT 'fotmob',
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT,
    player_ref      TEXT     NOT NULL,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    club_id         BIGINT   REFERENCES core.clubs(id) ON DELETE SET NULL,
    opta_id         TEXT,
    name            TEXT,
    is_goalkeeper   BOOLEAN,
    date            DATE,
    season          SMALLINT,
    competition_ref TEXT,
    minutes            REAL,
    rating             REAL,
    goals              REAL,
    assists            REAL,
    total_shots        REAL,
    xg                 REAL,
    xa                 REAL,
    passes_ok          REAL,
    passes_total       REAL,
    passes_final_third REAL,
    chances_created    REAL,
    long_balls_ok      REAL,
    long_balls_total   REAL,
    crosses_ok         REAL,
    crosses_total      REAL,
    touches            REAL,
    touches_opp_box    REAL,
    dribbles_ok        REAL,
    dribbles_total     REAL,
    dispossessed       REAL,
    tackles            REAL,
    interceptions      REAL,
    clearances         REAL,
    blocks             REAL,
    recoveries         REAL,
    dribbled_past      REAL,
    defensive_actions  REAL,
    ground_duels_ok    REAL,
    ground_duels_total REAL,
    aerial_duels_ok    REAL,
    aerial_duels_total REAL,
    duels_won          REAL,
    duels_lost         REAL,
    fouls              REAL,
    was_fouled         REAL,
    saves              REAL,
    saves_inside_box   REAL,
    goals_conceded     REAL,
    goals_prevented    REAL,
    xgot_faced         REAL,
    diving_saves       REAL,
    high_claims        REAL,
    sweeper_actions    REAL,
    punches            REAL,
    throws             REAL,
    PRIMARY KEY (source, match_id, player_ref)
);
CREATE INDEX ON core.match_player_stats (player_id, season);

CREATE TABLE core.match_player_touches (
    source          TEXT     NOT NULL DEFAULT 'fotmob',
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT,
    player_ref      TEXT     NOT NULL,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    club_id         BIGINT   REFERENCES core.clubs(id) ON DELETE SET NULL,
    date            DATE,
    season          SMALLINT,
    competition_ref TEXT,
    xs              REAL[]   NOT NULL,
    ys              REAL[]   NOT NULL,
    PRIMARY KEY (source, match_id, player_ref)
);
CREATE INDEX ON core.match_player_touches (player_id, season);

CREATE TABLE core.player_match_profile (
    player_id           BIGINT   NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    season              SMALLINT NOT NULL,
    competition_ref     TEXT     NOT NULL,
    club_id             BIGINT   REFERENCES core.clubs(id) ON DELETE SET NULL,
    position_group      TEXT,                            -- GK, DEF, MID, ATT
    matches             INTEGER  NOT NULL DEFAULT 0,
    minutes             REAL     NOT NULL DEFAULT 0,
    stats               JSONB    NOT NULL DEFAULT '{}',   -- {anahtar: {p90, pct, percentile}}
    peer_count          INTEGER,
    heat_season         INTEGER[],                       -- 21x14, satır satır
    heat_last5          INTEGER[],
    avg_season          JSONB,                           -- {x, y} ya da null
    avg_last5           JSONB,
    heat_matches_season INTEGER  NOT NULL DEFAULT 0,
    heat_matches_last5  INTEGER  NOT NULL DEFAULT 0,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, season, competition_ref)
);
