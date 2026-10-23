-- Asistan soru kaydı (Aşama 8.5): her soru bir satır; 👍/👎 aynı satıra yazılır.
-- owner: kullanıcı girişi gelene kadar (Aşama 10) herkes 'local'; o zaman kullanıcı kimliği olur.
CREATE TABLE core.assistant_log (
    id          BIGSERIAL   PRIMARY KEY,
    owner       TEXT        NOT NULL DEFAULT 'local',
    question    TEXT        NOT NULL,
    lang        TEXT        NOT NULL,
    page        TEXT,                                   -- "player:123", "club:140", "players:1,2"
    intent      TEXT,
    confidence  REAL,
    status      TEXT        NOT NULL,                   -- ok, unclear, need_entity, ambiguous, not_found, tool_error, error, ...
    tool        TEXT,
    ms          INTEGER     NOT NULL,
    rating      SMALLINT,                               -- 1 / -1 / NULL
    reason      TEXT,
    note        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON core.assistant_log (created_at DESC);
