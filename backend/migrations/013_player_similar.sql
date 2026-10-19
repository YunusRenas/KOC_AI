-- Oyun profiline göre benzer oyuncular (ml.similarity her çalıştırmada yeniden yazar)
CREATE TABLE core.player_similar (
    player_id   BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    similar_id  BIGINT  NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    score       REAL    NOT NULL,      -- kosinüs benzerliği (-1..1)
    rank        SMALLINT NOT NULL,
    PRIMARY KEY (player_id, similar_id)
);
CREATE INDEX ON core.player_similar (player_id, rank);
