-- Kaynağın hiç sunmadığı öğeler (ör. FotMob'un kadro sekmesi olmayan takımlar) hata sayılmaz;
-- ayrı sayılır ki doğrulama raporu "kaynakta yok" diye gösterebilsin.
ALTER TABLE core.ingest_runs ADD COLUMN items_skipped INTEGER NOT NULL DEFAULT 0;
