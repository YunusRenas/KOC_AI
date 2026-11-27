"""Asistan paneli uçları (Aşama 8.5): soru sor, 👍/👎 ver, kayıt istatistiği.

Bağlam tarayıcıda tutulur; her soru bağımsız işlenir ve dönen bağlam bir sonraki soruyla geri gelir.
"""

import logging
import os
import threading
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from assistant.araclar import KULLANICI
from assistant.asistan import sor, tahminci
from assistant.cevap import cevapla
from assistant.cozumle import normalize
from assistant.kayit import NEDENLER, geri_bildirim, istatistik, kaydet
from assistant.panel import baglam_kur, donen_baglam, sayfa_metni
from hesap.bagimlilik import aktif_kullanici


HATA_METNI = {"tr": "Bir hata oldu, tekrar dener misin?", "en": "Something went wrong, could you try again?"}

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v2/assistant", tags=["Asistan (v2)"])


class Baglam(BaseModel):
    lang: Literal["tr", "en"] = "tr"
    my_club_id: int | None = None
    page: dict | None = None
    player_id: int | None = None
    club_id: int | None = None
    resolve: dict | None = None


class Soru(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    context: Baglam = Field(default_factory=Baglam)


class GeriBildirim(BaseModel):
    log_id: int
    rating: Literal[1, -1]
    reason: Literal[NEDENLER] | None = None
    note: str | None = Field(None, max_length=500)


def onyukle():
    """Niyet modelini arka planda yükler: ilk soru beklemez, API'nin açılışı da gecikmez."""

    if os.environ.get("KOC_ASISTAN_ONYUKLE") == "0":
        return
    threading.Thread(target=tahminci, daemon=True, name="asistan-onyukle").start()


@router.post("/ask")
def ask(govde: Soru, kullanici: dict = Depends(aktif_kullanici)):
    """Soruyu cevaplar; cevapla() çıktısını, yeni sohbet bağlamını ve kayıt numarasını döndürür."""

    baslangic = time.perf_counter()
    context = govde.context.model_dump(exclude_none=True)
    dil = govde.context.lang

    # Kişiye özel araçlar (izleme listesi) oturumdaki kullanıcının verisini kullanır
    belirtec = KULLANICI.set(kullanici["id"])
    try:
        c = sor(govde.question, baglam_kur(context))
        cevap, durum, niyet, guven = cevapla(c.to_dict(), dil, normalize(govde.question)), c.status, c.intent, c.confidence
        arac, yeni_baglam = c.tool, donen_baglam(c.context)
        if niyet == "out_of_scope" and durum == "ok":      # yapamadığımız istek: Veri sağlığında görünsün
            durum = "out_of_scope"
    except Exception:
        log.exception("asistan sorusu cevaplanamadı: %r", govde.question)
        cevap, durum, niyet, guven, arac = {"text": HATA_METNI[dil]}, "error", None, None, None
        yeni_baglam = donen_baglam(context)
    finally:
        KULLANICI.reset(belirtec)

    sure = round((time.perf_counter() - baslangic) * 1000)
    try:
        log_id = kaydet(kullanici["id"], govde.question, dil, sayfa_metni(govde.context.page), niyet, guven, durum, arac, sure)
    except Exception:                          # kayıt yüzünden kimse cevapsız kalmaz
        log.exception("asistan kaydı yazılamadı")
        log_id = None

    return {"ok": True, "log_id": log_id, "answer": cevap, "status": durum, "intent": niyet, "confidence": guven,
            "context": yeni_baglam}


@router.post("/feedback")
def feedback(govde: GeriBildirim, kullanici: dict = Depends(aktif_kullanici)):
    """👍/👎: aynı kayda ikinci gönderim öncekinin yerine geçer. Başkasının kaydı 404."""

    if not geri_bildirim(kullanici["id"], govde.log_id, govde.rating, govde.reason, govde.note):
        raise HTTPException(status_code=404, detail="Kayıt bulunamadı")
    return {"ok": True}


@router.get("/stats")
def stats(days: int = Query(default=30, ge=1, le=365, description="Son kaç gün"),
          kullanici: dict = Depends(aktif_kullanici)):
    """Veri sağlığı sayfası: soru sayısı, anlaşılma oranı, 👍/👎, anlaşılmayan sorular, 👎 alan cevaplar.

    Yönetici tüm hesapların kaydını görür (koçların sorularını görmesi kullanıcı kararı); koç yalnız kendisininkini.
    """

    sahip = None if kullanici["role"] == "yonetici" else kullanici["id"]
    return {"ok": True, **istatistik(sahip, days)}
