-- Takım Elo'su ve lig gücü (Aşama 4)

CREATE TABLE core.club_ratings (
    tm_club_id      INTEGER,            -- Kaggle/Transfermarkt kulüp kimliği
    fotmob_team_id  INTEGER,            -- FotMob fikstürlerinden gelen kulüpler için
    elo             REAL        NOT NULL,
    matches         INTEGER     NOT NULL,
    league_ref      TEXT,               -- son oynadığı lig
    last_match      DATE,
    source          TEXT        NOT NULL,
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON core.club_ratings (tm_club_id);
CREATE INDEX ON core.club_ratings (fotmob_team_id);

CREATE TABLE core.league_strength (
    league_ref      TEXT        NOT NULL,
    season          INTEGER     NOT NULL,   -- Transfermarkt sezon kimliği (başlangıç yılı)
    mean_elo        REAL        NOT NULL,
    median_elo      REAL,
    top3_elo        REAL,
    n_clubs         INTEGER     NOT NULL,
    source          TEXT        NOT NULL,
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (league_ref, season, source)
);
