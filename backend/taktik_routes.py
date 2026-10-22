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
    kartlar = [{"id": c.id, "dizilis": c.dizilis, "konu": c.konu, "metin": c.metin, "durum": c.durum,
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
    except ValueError as h:
        raise HTTPException(status_code=400, detail="Kendi takımın ve rakip aynı olamaz") from h
    return _temiz({"ok": True, **sonuc})
