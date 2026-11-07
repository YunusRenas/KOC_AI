"""Kural motoru: sinyaller + kural kitabı → sıralı, gerekçeli öneriler.

Sıralama: öncelik (1 önce) → güven (sağlam > orta > az) → id. Kısa liste ilk KISA_LISTE öneri.
Koşulu "veri yok" çıkan kurallar öneri vermez, `calismayanlar`'da hangi sinyalin eksik olduğuyla listelenir.
"""

from taktik.kitap import kitap as kitap_yukle
from taktik.sablon import SIRA, SablonHatasi, doldur, guven
from taktik.sinyaller import Sinyal, hesapla
from taktik.veri import yukle


KISA_LISTE = 5


class AyniTakim(ValueError):
    """Kendi takım ve rakip aynı kulüp."""


def calistir(sinyaller, kitap, dil, biz_var, kategori=None, yon=None):
    degerler = {ad: s.deger for ad, s in sinyaller.items()}
    oneriler, calismayanlar, hatalar, etkiler = [], [], list(kitap.hatalar), {}

    for k in kitap.kurallar:
        if (kategori and k.kategori != kategori) or (yon and k.yon != yon) or (k.taraf == "iki_taraf" and not biz_var):
            continue
        try:
            sonuc = k.kosul.degerlendir(degerler)
        except Exception as h:              # bir kuralın bozulması motoru düşürmez
            hatalar.append({"dosya": k.dosya, "id": k.id, "mesaj": f"koşul değerlendirilemedi: {h!r}"})
            continue
        if sonuc is None:
            calismayanlar.append({"id": k.id, "kategori": k.kategori, "baslik": k.baslik[dil],
                                  "eksik_sinyaller": sorted(a for a in k.kosul.sinyaller if degerler.get(a) is None)})
            continue
        if not sonuc:
            continue
        try:
            oneri, neden = doldur(k.oneri[dil], sinyaller, dil), doldur(k.neden[dil], sinyaller, dil)
        except SablonHatasi as h:
            hatalar.append({"dosya": k.dosya, "id": k.id, "mesaj": f"metin doldurulamadı: {h}"})
            continue
        oneriler.append({"id": k.id, "kategori": k.kategori, "baslik": k.baslik[dil], "oneri": oneri, "neden": neden,
                         "guven": guven(k.kosul.sinyaller, sinyaller, dil), "durum": k.durum, "yazar": k.yazar,
                         "oncelik": k.oncelik})

    # Aynı öneriyi daha güçlü kanıtla veren kural tetiklendiyse zayıfı gizlenir: öneriden, calismayanlar'dan
    # ve diziliş etkisinden çıkar (spec §4.3)
    bastirilan = {b for k in kitap.kurallar if k.bastirir and any(o["id"] == k.id for o in oneriler) for b in k.bastirir}
    oneriler = [o for o in oneriler if o["id"] not in bastirilan]
    calismayanlar = [c for c in calismayanlar if c["id"] not in bastirilan]
    kalan = {o["id"] for o in oneriler}
    for k in kitap.kurallar:
        if k.id in kalan:
            for dizilis, puan in k.dizilis_etkisi.items():
                etkiler[dizilis] = etkiler.get(dizilis, 0.0) + puan
    oneriler.sort(key=lambda o: (o["oncelik"], -SIRA[o["guven"]["seviye"]], o["id"]))
    return {"oneriler": oneriler, "kisa_liste": oneriler[:KISA_LISTE], "calismayanlar": calismayanlar,
            "hatalar": hatalar, "dizilis_etkileri": etkiler,
            "sinyaller": {ad: {"deger": s.deger, "ornek": s.ornek, "etiket": s.etiket} for ad, s in sinyaller.items()}}


def _kulup(t):
    return {"id": t.kulup.get("id"), "name": t.kulup.get("name")}


def _mac_modeli(rakip, biz, saha):
    """biz.kazanma_olasiligi ve biz.guc_farki (Elo farkı) maç modelinden."""

    from opponent_routes import predict_match

    ev, dep = (biz.kulup["id"], rakip.kulup["id"]) if saha == "ev" else (rakip.kulup["id"], biz.kulup["id"])
    t = predict_match(home=ev, away=dep)
    p = t.get("prediction")
    if not p:
        return {"biz.kazanma_olasiligi": Sinyal(None, 0, "durum"), "biz.guc_farki": Sinyal(None, 0, "durum")}
    biz_elo, rakip_elo = (t["home"]["elo"], t["away"]["elo"]) if saha == "ev" else (t["away"]["elo"], t["home"]["elo"])
    return {"biz.kazanma_olasiligi": Sinyal(p["home_win"] if saha == "ev" else p["away_win"], 1, "durum"),
            "biz.guc_farki": Sinyal(float(biz_elo - rakip_elo), 1, "durum")}


def oneriler(rakip_id, kendi_id=None, son=10, dil="tr", kategori=None, saha="ev", yon=None):
    if kendi_id is not None and kendi_id == rakip_id:
        raise AyniTakim("ayni_takim")

    rakip = yukle(rakip_id, son)
    biz = yukle(kendi_id, son) if kendi_id is not None else None
    kimlik = {"rakip": _kulup(rakip), "biz": _kulup(biz) if biz else None}

    if rakip.analiz is None:
        return {"oneriler": [], "kisa_liste": [], "calismayanlar": [], "hatalar": [], "dizilis_etkileri": {},
                "sinyaller": {}, "neden": "mac_verisi_yok", **kimlik}

    s = hesapla(rakip, biz)
    if biz is not None:
        s |= _mac_modeli(rakip, biz, saha)
    return {**calistir(s, kitap_yukle(), dil, biz_var=biz is not None, kategori=kategori, yon=yon), **kimlik}
