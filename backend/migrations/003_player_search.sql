-- Aksan/harf duyarsız oyuncu araması.
-- "dzeko" → "Džeko", "djordjevic" → "Đorđević" (đ → dj), "guler" → "Güler"
-- Sadeleştirme veritabanında yapılır; oyuncu hangi süreçten yüklenirse yüklensin
-- arama alanı otomatik hesaplanır.

CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- unaccent() IMMUTABLE değil; sözlüğü açıkça veren sarmalayıcı üretilmiş sütunda kullanılabilir.
CREATE OR REPLACE FUNCTION core.search_norm(metin TEXT)
RETURNS TEXT
LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$
    SELECT btrim(regexp_replace(
        lower(public.unaccent('public.unaccent'::regdictionary,
              translate(replace(replace(metin, 'đ', 'dj'), 'Đ', 'Dj'), 'ıİøØłŁ', 'iIoOlL'))),
        '[^a-z0-9]+', ' ', 'g'))
$$;

ALTER TABLE core.players
    ADD COLUMN search_name TEXT GENERATED ALWAYS AS (core.search_norm(name)) STORED;

CREATE INDEX players_search_name_trgm ON core.players USING gin (search_name gin_trgm_ops);
