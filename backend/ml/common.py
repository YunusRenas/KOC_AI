"""Modeller için ortak yardımcılar: model klasörü, kayıt, model kartı yolu."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


KOK = Path(__file__).resolve().parents[2]
# Sunucuda MODEL_DIR=/modeller (kalıcı birim); geliştirmede depodaki models/
MODEL_DIR = Path(os.getenv("MODEL_DIR", "").strip() or KOK / "models")
KART_DIR = KOK / "docs" / "models"


def sql_df(conn, sorgu, params=None):
    with conn.cursor() as cur:
        cur.execute(sorgu, params)
        return pd.DataFrame(cur.fetchall(), columns=[k.name for k in cur.description])


def meta_yaz(ad, bilgi):
    """models/<ad>.json: sürüm, eğitim tarihi, metrikler, özellik listesi."""

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    bilgi = {"model": ad, "trained_at": datetime.now(timezone.utc).isoformat(), **bilgi}
    (MODEL_DIR / f"{ad}.json").write_text(json.dumps(bilgi, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return bilgi


def meta_oku(ad):
    yol = MODEL_DIR / f"{ad}.json"
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None
