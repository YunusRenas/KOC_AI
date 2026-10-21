-- Rakip analizi (Aşama 7): takım bazında maç verisi.
-- Kaynaklar: Kaggle/Transfermarkt (geçmiş sezonlar) + FotMob maç sayfaları (bu sezon).
-- team_ref / player_ref kaynağa özgü kimliktir ('tm:123', 'fm:456'); club_id / player_id
-- core tablolarıyla eşleşebildiyse doludur. Analizler club_id üzerinden yapılır, böylece
-- aynı kulübün iki kaynaktaki maçları birleşir. Tablolar match_loader her çalıştığında
-- kaynak bazında baştan yazılır.

CREATE TABLE core.team_matches (
    source          TEXT     NOT NULL,          -- kaggle_tm, fotmob
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT     NOT NULL,
    club_id         BIGINT   REFERENCES core.clubs(id) ON DELETE SET NULL,
    team_name       TEXT,
    opponent_ref    TEXT     NOT NULL,
    opponent_club_id BIGINT  REFERENCES core.clubs(id) ON DELETE SET NULL,
    opponent_name   TEXT,
    date            DATE     NOT NULL,
    season          INTEGER,                     -- başlangıç yılı (2026/2027 → 2026)
    competition_ref TEXT,                        -- lig anahtarı (TUR1) ya da 'tm:CL' gibi
    is_home         BOOLEAN  NOT NULL,
    goals_for       SMALLINT,
    goals_against   SMALLINT,
    formation       TEXT,                        -- normalize: '4-2-3-1'
    formation_raw   TEXT,                        -- kaynaktaki hâli: '4-3-3 Attacking'
    coach           TEXT,
    xg_for          REAL,
    xg_against      REAL,
    possession      REAL,
    shots_for       SMALLINT,
    shots_against   SMALLINT,
    PRIMARY KEY (source, match_id, team_ref)
);
CREATE INDEX ON core.team_matches (club_id, date DESC);

-- Maçta oynayan oyuncular (ilk 11 + oyuna girenler)
CREATE TABLE core.match_players (
    source          TEXT     NOT NULL,
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT     NOT NULL,
    player_ref      TEXT     NOT NULL,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    name            TEXT,
    starter         BOOLEAN  NOT NULL,
    position        TEXT,                        -- FotMob pozisyon kodu ya da Transfermarkt pozisyon adı
    x               REAL,                        -- 0 kendi kalesi → 1 rakip kale (sadece ilk 11)
    y               REAL,                        -- 0-1 saha genişliği
    minute_in       SMALLINT,
    minute_out      SMALLINT,
    minutes         SMALLINT,
    rating          REAL,
    PRIMARY KEY (source, match_id, team_ref, player_ref)
);
CREATE INDEX ON core.match_players (player_id);

-- Goller ve kartlar
CREATE TABLE core.match_events (
    id              BIGSERIAL PRIMARY KEY,
    source          TEXT     NOT NULL,
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT     NOT NULL,          -- golde: skoru artan taraf (kendi kalesine gol dahil)
    type            TEXT     NOT NULL,          -- goal, own_goal, yellow, second_yellow, red
    minute          SMALLINT,                   -- normal süre dakikası (90+3 → 90)
    added           SMALLINT NOT NULL DEFAULT 0,
    player_ref      TEXT,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    assist_ref      TEXT,
    assist_player_id BIGINT  REFERENCES core.players(id) ON DELETE SET NULL,
    situation       TEXT,                       -- FotMob: RegularPlay, FastBreak, SetPiece, FromCorner, Penalty ...
    penalty         BOOLEAN  NOT NULL DEFAULT false
);
CREATE INDEX ON core.match_events (source, match_id);

-- Takım şut haritası (sadece FotMob, detaylı veri olan ligler)
CREATE TABLE core.match_shots (
    source          TEXT     NOT NULL DEFAULT 'fotmob',
    match_id        BIGINT   NOT NULL,
    team_ref        TEXT     NOT NULL,
    shot_id         BIGINT   NOT NULL,
    player_ref      TEXT,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    minute          SMALLINT,
    x               REAL,
    y               REAL,
    xg              REAL,
    xgot            REAL,
    result          TEXT,
    situation       TEXT,
    shot_type       TEXT,
    PRIMARY KEY (source, shot_id)
);
CREATE INDEX ON core.match_shots (source, match_id);

-- Kulübün son maçındaki eksikler (sakat, cezalı...). Kulüp başına sadece en güncel maç tutulur.
CREATE TABLE core.team_unavailable (
    club_id         BIGINT   NOT NULL REFERENCES core.clubs(id) ON DELETE CASCADE,
    player_ref      TEXT     NOT NULL,
    player_id       BIGINT   REFERENCES core.players(id) ON DELETE SET NULL,
    name            TEXT,
    type            TEXT,                        -- injury, suspension ...
    expected_return TEXT,                        -- kaynaktaki metin: 'Early November 2026'
    match_id        BIGINT,
    as_of           DATE     NOT NULL,           -- bilginin alındığı maçın tarihi
    PRIMARY KEY (club_id, player_ref)
);
