"""Kural metinlerindeki {sinyal} alanlarını doldurur; güven notunu üretir.

    {rakip.ad}                       değer olduğu gibi
    {rakip.korner_gol_payi:yuzde}    %35 / 35%
    {rakip.korner_gol_payi:yuzde|si} %35'i (ek yalnız Türkçede; assistant.cevap.ek)
    {rakip.ad|de}                    Beşiktaş'ta
Biçimler: yuzde, sayi, sira (92. / 92nd), ondalik, dakika, ad (sinyalin etiketi: "en golcü" gibi iki parçalı sinyallerde oyuncu adı).
"""

import re

from assistant.cevap import ek, ondalik


class SablonHatasi(ValueError):
    pass


ALAN = re.compile(r"\{([a-z]+\.[a-z0-9_]+)(?::([a-z]+))?(?:\|([a-z]+))?\}")
BICIMLER = {"yuzde", "sayi", "sira", "ondalik", "dakika", "ad", None}
EKLER = {"de", "in", "e", "si"}


def alanlar(metin):
    sonuc = set()
    for m in ALAN.finditer(metin):
        if m.group(2) not in BICIMLER:
            raise SablonHatasi(f"bilinmeyen biçim: {m.group(2)}")
        if m.group(3) is not None and m.group(3) not in EKLER:
            raise SablonHatasi(f"bilinmeyen ek: {m.group(3)}")
        sonuc.add(m.group(1))
    return sonuc


def _bicimle(s, bicim, ek_, dil):
    if bicim == "ad":
        return s.etiket or "—"
    if s.deger is None:
        return "—"
    if bicim == "yuzde":
        sayi = str(round(float(s.deger) * 100))
        return (f"%{ek(sayi, ek_) if ek_ else sayi}") if dil == "tr" else f"{sayi}%"
    if bicim == "sira":
        n = round(float(s.deger))
        if dil == "tr":
            return f"{n}."
        son = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{son}"
    if bicim in ("sayi", "dakika"):
        metin = str(round(float(s.deger)))
    elif bicim == "ondalik" or isinstance(s.deger, float):
        metin = ondalik(s.deger, dil, 1)
    else:
        metin = str(s.deger)
    if bicim == "dakika":
        return f"{metin}." if dil == "tr" else f"{metin}'"
    return ek(metin, ek_) if ek_ and dil == "tr" else metin


def doldur(metin, sinyaller, dil):
    def yerine(m):
        ad, bicim, ek_ = m.groups()
        if ad not in sinyaller:
            raise SablonHatasi(f"bilinmeyen sinyal: {ad}")
        return _bicimle(sinyaller[ad], bicim, ek_, dil)

    alanlar(metin)
    return ALAN.sub(yerine, metin)


# ---------------- güven notu ----------------

# tur → (orta için en az, sağlam için en az)
ESIKLER = {"mac": (5, 10), "gol": (6, 15), "sut": (6, 15), "oyuncu": (6, 10)}
SIRA = {"az": 0, "orta": 1, "saglam": 2}
BIRIM = {"tr": {"mac": "maça", "gol": "gole", "sut": "şuta", "oyuncu": "oyuncuya"},
         "en": {"mac": "matches", "gol": "goals", "sut": "shots", "oyuncu": "players"}}
SEVIYE_METNI = {"tr": {"az": "az veri", "orta": "orta güven", "saglam": "sağlam veri"},
                "en": {"az": "little data", "orta": "moderate confidence", "saglam": "solid data"}}


def _seviye(s):
    if s.tur not in ESIKLER:              # durum: anlık bilgi
        return "saglam"
    orta, saglam = ESIKLER[s.tur]
    return "saglam" if s.ornek >= saglam else "orta" if s.ornek >= orta else "az"


def guven(sinyal_adlari, sinyaller, dil):
    olculen = [sinyaller[a] for a in sorted(sinyal_adlari) if a in sinyaller and sinyaller[a].tur in ESIKLER]
    if not olculen:
        return {"seviye": "saglam", "metin": SEVIYE_METNI[dil]["saglam"]}
    zayif = min(olculen, key=lambda s: (SIRA[_seviye(s)], s.ornek))
    seviye = _seviye(zayif)
    if dil == "tr":
        metin = f"{zayif.ornek} {BIRIM['tr'][zayif.tur]} dayanıyor, {SEVIYE_METNI['tr'][seviye]}"
    else:
        metin = f"based on {zayif.ornek} {BIRIM['en'][zayif.tur]}, {SEVIYE_METNI['en'][seviye]}"
    return {"seviye": seviye, "metin": metin}
