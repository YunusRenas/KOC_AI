-- Oyuncu detay verileri (profil ekranı, grafikler, şut haritası için).
-- Toplu geçmiş (1.9M maç kaydı, ilk 11'ler, olaylar) Parquet'te kalır; burada sadece
-- uygulamanın oyuncu başına göstereceği veri tutulur.

-- Piyasa değeri geçmişi (Kaggle/Transfermarkt)
CREATE TABLE core.player_market_values (
    player_id       BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    date            DATE    NOT NULL,
    value_eur       BIGINT  NOT NULL,
    club_name       TEXT,
    source          TEXT    NOT NULL DEFAULT 'kaggle_tm',
    PRIMARY KEY (player_id, source, date)
);

-- Transfer geçmişi (Kaggle/Transfermarkt). Gelecek tarihli satırlar planlanmış kiralık dönüşleridir.
CREATE TABLE core.player_transfers (
    id                  BIGSERIAL PRIMARY KEY,
    player_id           BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    date                DATE,
    season              TEXT,
    from_club_name      TEXT,
    to_club_name        TEXT,
    from_club_tm_id     INTEGER,
    to_club_tm_id       INTEGER,
    fee_eur             BIGINT,
    market_value_eur    BIGINT,
    source              TEXT    NOT NULL DEFAULT 'kaggle_tm'
);
CREATE INDEX ON core.player_transfers (player_id);

-- Maç bazında oyuncu performansı (FotMob: son ~60 maç, reyting dahil)
CREATE TABLE core.player_matches (
    player_id           BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    source              TEXT    NOT NULL,
    match_id            BIGINT  NOT NULL,
    date                DATE,
    league_ref          TEXT,
    team_ref            TEXT,
    opponent_ref        TEXT,
    is_home             BOOLEAN,
    minutes             SMALLINT,
    goals               SMALLINT,
    assists             SMALLINT,
    yellow_cards        SMALLINT,
    red_cards           SMALLINT,
    rating              REAL,          -- NULL = o ligde detaylı veri yok
    on_bench            BOOLEAN,
    PRIMARY KEY (player_id, source, match_id)
);
CREATE INDEX ON core.player_matches (player_id, date DESC);

-- Şut haritası (FotMob, güncel sezon)
CREATE TABLE core.player_shots (
    player_id           BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    shot_id             BIGINT  NOT NULL,
    season              TEXT,
    minute              SMALLINT,
    x                   REAL,
    y                   REAL,
    xg                  REAL,
    xgot                REAL,
    result              TEXT,          -- Goal, Miss, AttemptSaved, Post ...
    shot_type           TEXT,
    situation           TEXT,
    source              TEXT    NOT NULL DEFAULT 'fotmob',
    PRIMARY KEY (player_id, source, shot_id)
);

-- Sahadaki pozisyon dağılımı (FotMob)
CREATE TABLE core.player_positions (
    player_id           BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    source              TEXT    NOT NULL DEFAULT 'fotmob',
    position            TEXT    NOT NULL,   -- rightwinger, centerback ...
    label               TEXT,
    matches             INTEGER,
    is_main             BOOLEAN,
    pitch_x             REAL,               -- 0-1, soldan sağa
    pitch_y             REAL,               -- 0-1, yukarıdan aşağıya
    PRIMARY KEY (player_id, source, position)
);
