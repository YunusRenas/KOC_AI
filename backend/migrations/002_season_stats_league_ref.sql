-- FotMob bazen takip etmediğimiz bir ligin istatistiğini verir (ör. kupa, başka ülke).
-- competition_key yabancı anahtar olarak buna izin vermiyordu; yerine serbest bir
-- league_ref kullanılır: takip edilen ligde 'BUL1', değilse 'fotmob:10216' gibi.

DROP TABLE core.player_season_stats;

CREATE TABLE core.player_season_stats (
    player_id           BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    source              TEXT        NOT NULL,
    league_ref          TEXT        NOT NULL,
    season              TEXT        NOT NULL,
    minutes             INTEGER,
    stats               JSONB       NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, source, league_ref, season)
);

-- Kulüp adı benzersiz olmayabilir; aramalar için indeks
CREATE INDEX ON core.clubs (competition_key);
