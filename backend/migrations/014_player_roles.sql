-- Oyun rolleri (ml.roles her çalıştırmada yeniden yazar)
CREATE TABLE core.player_roles (
    player_id       BIGINT  PRIMARY KEY REFERENCES core.players(id) ON DELETE CASCADE,
    position_group  TEXT    NOT NULL,
    cluster         SMALLINT NOT NULL,
    probability     REAL    NOT NULL,     -- role ait olma olasılığı (düşük = karma profil)
    role            JSONB   NOT NULL,     -- {"side", "depth", "traits": [..], "size"}
    computed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
