-- iz: hesap
-- Denetim (şema değişikliği yok): hesap şemasından core'a yabancı anahtar kalmamalı.
-- core haftalık taramada yeniden yazılır; hesap'taki kişisel veri ona bağlanırsa silme/yeniden
-- yükleme ya başarısız olur ya da kaskadla koçların verisini götürür (bkz. 025).

DO $$
DECLARE
    bulunan TEXT;
BEGIN
    SELECT string_agg(format('%I.%I (%s)', ns.nspname, cl.relname, con.conname), ', ')
      INTO bulunan
      FROM pg_constraint con
      JOIN pg_class cl      ON cl.oid = con.conrelid
      JOIN pg_namespace ns  ON ns.oid = cl.relnamespace
      JOIN pg_class ref     ON ref.oid = con.confrelid
      JOIN pg_namespace rns ON rns.oid = ref.relnamespace
     WHERE con.contype = 'f'
       AND ns.nspname = 'hesap'
       AND rns.nspname = 'core';

    IF bulunan IS NOT NULL THEN
        RAISE EXCEPTION '026: hesap şemasından core''a yabancı anahtar var: %', bulunan;
    END IF;
END $$;
