-- iz: hesap
-- Sunucunun kendi iş kayıtları (günlük hafif güncelleme, haftalık gönderim, yedek, üretim).
-- core.ingest_runs'ta tutulmaz: core haftalık dump ile baştan yazılır, kayıtlar silinirdi.
CREATE TABLE IF NOT EXISTS hesap.calisma (
    id       BIGSERIAL PRIMARY KEY,
    tur      TEXT NOT NULL CHECK (tur IN ('hafif', 'gonderim', 'yedek', 'uret')),
    durum    TEXT NOT NULL DEFAULT 'running' CHECK (durum IN ('running', 'ok', 'partial', 'failed')),
    basladi  TIMESTAMPTZ NOT NULL DEFAULT now(),
    bitti    TIMESTAMPTZ,
    mesaj    TEXT,
    ayrinti  JSONB NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS calisma_tur_basladi_idx ON hesap.calisma (tur, basladi DESC);
