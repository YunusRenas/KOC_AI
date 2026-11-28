-- iz: hesap
-- Koç hesapları: kullanıcılar ve oturumlar.
CREATE SCHEMA IF NOT EXISTS hesap;

CREATE TABLE hesap.users (
    id                   BIGSERIAL PRIMARY KEY,
    username             TEXT NOT NULL,
    password_hash        TEXT NOT NULL,
    role                 TEXT NOT NULL CHECK (role IN ('yonetici', 'koc')),
    lang                 TEXT NOT NULL DEFAULT 'tr' CHECK (lang IN ('tr', 'en')),
    must_change_password BOOLEAN NOT NULL DEFAULT true,
    is_active            BOOLEAN NOT NULL DEFAULT true,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at        TIMESTAMPTZ
);
CREATE UNIQUE INDEX users_username_lower_uq ON hesap.users (lower(username));

CREATE TABLE hesap.sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES hesap.users (id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX sessions_user_id_idx ON hesap.sessions (user_id);

-- Kullanılamaz şifre özeti ('!'): ilk şifre CLI ile (hesap.cli gecici-sifre) verilir.
INSERT INTO hesap.users (username, password_hash, role) VALUES ('yonetici', '!', 'yonetici');
