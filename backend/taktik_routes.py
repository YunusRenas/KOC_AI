from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from opponent_routes import _temiz
from taktik import motor
from taktik.kitap import kitap


router = APIRouter(prefix="/api/v2", tags=["Taktik motoru (v2)"])


# /tactics/{rakip_id}'den önce: yoksa "rules" kulüp kimliği sanılır
@router.get("/tactics/rules")
def get_rules():
    """Kural kitabının durumu: kurallar, bilgi kartları, dosyadaki hatalar."""

    k = kitap()
    kurallar = [{"id": r.id, "kategori": r.kategori, "baslik": r.baslik, "kosul": r.kosul.metin, "oneri": r.oneri,
                 "neden": r.neden, "durum": r.durum, "yazar": r.yazar, "oncelik": r.oncelik, "taraf": r.taraf,
                 "dizilis_etkisi": r.dizilis_etkisi} for r in k.kurallar]
    kartlar = [{"id": c.id, "dizilis": c.dizilis, "konu": c.konu, "anahtar": c.anahtar, "metin": c.metin, "durum": c.durum,
                "yazar": c.yazar} for c in k.kartlar]
    taslak = sum(r.durum == "taslak" for r in k.kurallar) + sum(c.durum == "taslak" for c in k.kartlar)
    return {"kurallar": kurallar, "kartlar": kartlar, "hatalar": k.hatalar,
            "sayilar": {"toplam": len(kurallar) + len(kartlar), "taslak": taslak,
                        "onayli": len(kurallar) + len(kartlar) - taslak}}


@router.get("/tactics/{rakip_id}")
def get_tactics(rakip_id: int,
                vs: int | None = Query(default=None, description="Kendi takımın (core kimliği)"),
                last: int = Query(default=10, ge=3, le=60, description="Son kaç maç"),
                lang: Literal["tr", "en"] = "tr",
                topic: str | None = Query(default=None, description="Kategori: duran_top, baski, savunma, …"),
                venue: Literal["ev", "dep"] = Query(default="ev", description="Kendi takımın ev sahibi mi")):
    """Rakibe göre gerekçeli taktik öneriler (kendi takım verilirse iki tarafa bakan kurallar da)."""

    try:
        sonuc = motor.oneriler(rakip_id, vs, last, lang, topic, venue)
    except motor.AyniTakim as h:
        raise HTTPException(status_code=400, detail="Kendi takımın ve rakip aynı olamaz") from h
    return _temiz({"ok": True, **sonuc})


def dizilis_onerisi(kendi_id, rakip_id=None, dil="tr"):
    """Kadroya göre en uygun 3 diziliş; rakip verilirse dizilis.yaml kurallarının etkisiyle (asistan da kullanır)."""

    from db import get_connection
    from taktik.dizilis import kadro_adaylari, kaliplar, oner

    if rakip_id is not None and rakip_id == kendi_id:
        raise motor.AyniTakim("ayni_takim")

    kurallar, etkiler = [], {}
    if rakip_id is not None:
        r = motor.oneriler(rakip_id, kendi_id, dil=dil, kategori="dizilis")
        kurallar, etkiler = r["oneriler"], r["dizilis_etkileri"]

    conn = get_connection()
    try:
        adaylar = kadro_adaylari(conn, kendi_id)
        with conn.cursor() as cur:
            cur.execute("SELECT formation FROM core.team_matches WHERE club_id = %s AND formation IS NOT NULL "
                        "ORDER BY date DESC LIMIT 10;", (kendi_id,))
            son = [x[0] for x in cur.fetchall()]
    finally:
        conn.close()

    mevcut = max(set(son), key=son.count) if son else None
    return {**oner(adaylar, kaliplar(), etkiler, mevcut), "kurallar": kurallar, "aday_sayisi": len(adaylar)}


@router.get("/tactics/lineup/{kendi_id}")
def get_lineup(kendi_id: int, vs: int | None = Query(default=None, description="Rakip (core kimliği)"),
               lang: Literal["tr", "en"] = "tr"):
    """Kendi kadrona göre en uygun 3 diziliş, ilk 11 ve zayıf yuvalar."""

    try:
        return _temiz({"ok": True, **dizilis_onerisi(kendi_id, vs, lang)})
    except motor.AyniTakim as h:
        raise HTTPException(status_code=400, detail="Kendi takımın ve rakip aynı olamaz") from h
