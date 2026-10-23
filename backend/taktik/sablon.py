"""Kural metinlerindeki {sinyal} alanlarını doldurur; güven notunu üretir.

    {rakip.ad}                       değer olduğu gibi
    {rakip.korner_gol_payi:yuzde}    %35 / 35%
    {rakip.korner_gol_payi:yuzde|si} %35'i (ek yalnız Türkçede; assistant.cevap.ek)
    {rakip.ad|de}                    Beşiktaş'ta
Biçimler: yuzde, sayi, sira (92. / 92nd), ondalik, dakika, ad (sinyalin etiketi: "en golcü" gibi iki parçalı sinyallerde oyuncu adı).
sira ve dakika ek almaz (kendi noktaları/işaretleri var). Biçimsiz liste ", " ile birleşir; evet/hayır değerleri dile göre yazılır.
Tanınmayan her {…} alanı (büyük harf, bilinmeyen biçim/ek) SablonHatasi: metinde ham süslü parantez kalmaz.
"""

import re

from assistant.cevap import ek, ondalik


class SablonHatasi(ValueError):
    pass


ALAN = re.compile(r"\{([a-z]+\.[a-z0-9_]+)(?::([a-z]+))?(?:\|([a-z]+))?\}")
BICIMLER = {"yuzde", "sayi", "sira", "ondalik", "dakika", "ad", None}
EKLER = {"de", "in", "e", "si"}
EKSIZ_BICIMLER = {"sira", "dakika"}
_KALAN = re.compile(r"\{[^}]*\}")
EVET_HAYIR = {"tr": ("evet", "hayır"), "en": ("yes", "no")}


def alanlar(metin):
    sonuc = set()
    for m in ALAN.finditer(metin):
        if m.group(2) not in BICIMLER:
            raise SablonHatasi(f"bilinmeyen biçim: {m.group(2)}")
        if m.group(3) is not None and m.group(3) not in EKLER:
            raise SablonHatasi(f"bilinmeyen ek: {m.group(3)}")
        if m.group(3) is not None and m.group(2) in EKSIZ_BICIMLER:
            raise SablonHatasi(f"'{m.group(2)}' biçimi ek almaz")
        sonuc.add(m.group(1))
    kalan = _KALAN.search(ALAN.sub("", metin))
    if kalan:
        raise SablonHatasi(f"tanınmayan alan: {kalan.group(0)} (biçim: {{rakip.ad}}, {{rakip.x:yuzde|si}})")
    return sonuc


def _sayi(s, bicim):
    if isinstance(s.deger, (list, tuple, dict, str)):
        raise SablonHatasi(f"'{bicim}' biçimi sayı ister, değer: {s.deger!r}")
    try:
        return float(s.deger)
    except (TypeError, ValueError):
        raise SablonHatasi(f"'{bicim}' biçimi sayı ister, değer: {s.deger!r}") from None


def _bicimle(s, bicim, ek_, dil):
    def ekle(metin):
        return ek(metin, ek_) if ek_ and dil == "tr" else metin

    if bicim == "ad":
        return ekle(s.etiket) if s.etiket else "—"
    if s.deger is None:
        return "—"
    if bicim == "yuzde":
        sayi = str(round(_sayi(s, bicim) * 100))
        return (f"%{ek(sayi, ek_) if ek_ else sayi}") if dil == "tr" else f"{sayi}%"
    if bicim == "sira":
        n = round(_sayi(s, bicim))
        if dil == "tr":
            return f"{n}."
        son = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{son}"
    if bicim in ("sayi", "dakika"):
        metin = str(round(_sayi(s, bicim)))
    elif bicim == "ondalik":
        metin = ondalik(_sayi(s, bicim), dil, 1)
    elif isinstance(s.deger, bool):
        metin = EVET_HAYIR[dil][0 if s.deger else 1]
    elif isinstance(s.deger, float):
        metin = ondalik(s.deger, dil, 1)
    elif isinstance(s.deger, (list, tuple)):
        metin = ", ".join(str(e) for e in s.deger)
    else:
        metin = str(s.deger)
    if bicim == "dakika":
        return f"{metin}." if dil == "tr" else f"{metin}'"
    return ekle(metin)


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
