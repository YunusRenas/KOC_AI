-- İzleme listesi (Aşama 6). Jarvis'in uyarıları da (Aşama 8) bu tabloyu okur.
-- owner: kullanıcı girişi gelene kadar (Aşama 10) herkes 'local'; o zaman kullanıcı kimliği olur.
CREATE TABLE core.watchlist (
    owner           TEXT        NOT NULL DEFAULT 'local',
    player_id       BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
    note            TEXT,
    value_at_add    BIGINT,                 -- eklendiği andaki piyasa değeri (değişimi göstermek için)
    added_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (owner, player_id)
);
