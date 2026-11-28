-- iz: hesap
-- Kişiye özel tablolar (izleme listesi, asistan kaydı, brifing durumu) ve brifing tabloları
-- (fotoğraf, olay günlüğü) core'dan hesap'a taşınır; owner TEXT ('local') → user_id (yönetici hesabı).
-- hesap'tan core'a yabancı anahtar kalmaz: veride artık olmayan oyuncu silinmez, "veride yok" görünür.

-- Haftalık tarama tabloları tutuyorsa sonsuza dek beklemesin (beklerken başka sorguları da kilitler)
SET LOCAL lock_timeout = '30s';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hesap.users WHERE username = 'yonetici') THEN
        RAISE EXCEPTION '025: hesap.users içinde username=''yonetici'' satırı yok; owner=''local'' kayıtları kime geçecek?';
    END IF;
END $$;

-- core'a giden yabancı anahtarlar (adlar pg_constraint'ten doğrulandı)
ALTER TABLE core.watchlist       DROP CONSTRAINT IF EXISTS watchlist_player_id_fkey;
ALTER TABLE core.player_snapshot DROP CONSTRAINT IF EXISTS player_snapshot_player_id_fkey;
ALTER TABLE core.player_events   DROP CONSTRAINT IF EXISTS player_events_player_id_fkey;
ALTER TABLE core.briefing_state  DROP CONSTRAINT IF EXISTS briefing_state_my_club_id_fkey;

-- İndeksler ve id dizileri tabloyla birlikte taşınır
ALTER TABLE core.watchlist       SET SCHEMA hesap;
ALTER TABLE core.assistant_log   SET SCHEMA hesap;
ALTER TABLE core.briefing_state  SET SCHEMA hesap;
ALTER TABLE core.player_snapshot SET SCHEMA hesap;
ALTER TABLE core.player_events   SET SCHEMA hesap;

-- 'local' dışındaki sahipler eski test kalıntılarıdır
DELETE FROM hesap.watchlist      WHERE owner <> 'local';
DELETE FROM hesap.assistant_log  WHERE owner <> 'local';
DELETE FROM hesap.briefing_state WHERE owner <> 'local';

-- izleme listesi
ALTER TABLE hesap.watchlist ADD COLUMN user_id BIGINT;
UPDATE hesap.watchlist SET user_id = (SELECT id FROM hesap.users WHERE username = 'yonetici');
ALTER TABLE hesap.watchlist DROP CONSTRAINT watchlist_pkey;
ALTER TABLE hesap.watchlist DROP COLUMN owner;
ALTER TABLE hesap.watchlist
    ALTER COLUMN user_id SET NOT NULL,
    ADD CONSTRAINT watchlist_user_id_fkey FOREIGN KEY (user_id) REFERENCES hesap.users (id) ON DELETE CASCADE,
    ADD CONSTRAINT watchlist_pkey PRIMARY KEY (user_id, player_id);

-- asistan kaydı
ALTER TABLE hesap.assistant_log ADD COLUMN user_id BIGINT;
UPDATE hesap.assistant_log SET user_id = (SELECT id FROM hesap.users WHERE username = 'yonetici');
ALTER TABLE hesap.assistant_log DROP COLUMN owner;
ALTER TABLE hesap.assistant_log
    ALTER COLUMN user_id SET NOT NULL,
    ADD CONSTRAINT assistant_log_user_id_fkey FOREIGN KEY (user_id) REFERENCES hesap.users (id) ON DELETE CASCADE;
CREATE INDEX assistant_log_user_id_created_at_idx ON hesap.assistant_log (user_id, created_at DESC);

-- brifing durumu (kendi takımım + okunan son olay)
ALTER TABLE hesap.briefing_state ADD COLUMN user_id BIGINT;
UPDATE hesap.briefing_state SET user_id = (SELECT id FROM hesap.users WHERE username = 'yonetici');
ALTER TABLE hesap.briefing_state DROP CONSTRAINT briefing_state_pkey;
ALTER TABLE hesap.briefing_state DROP COLUMN owner;
ALTER TABLE hesap.briefing_state
    ALTER COLUMN user_id SET NOT NULL,
    ADD CONSTRAINT briefing_state_user_id_fkey FOREIGN KEY (user_id) REFERENCES hesap.users (id) ON DELETE CASCADE,
    ADD CONSTRAINT briefing_state_pkey PRIMARY KEY (user_id);
