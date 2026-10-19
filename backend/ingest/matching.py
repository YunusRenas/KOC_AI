"""Farklı kaynaklardaki aynı oyuncuyu / kulübü eşleştirme (saf fonksiyonlar).

Kural:
  - Doğum tarihi aynı ve isim benzerliği ≥ ISIM_ESIGI_DOGUMLU → eşleşme
  - Doğum tarihi bilinmiyorsa isim ≥ ISIM_ESIGI_DOGUMSUZ ve kulüp aynı olmalı
  - Bir aday birden fazla oyuncuya eşleşemez (en yüksek skor kazanır)
Kulüpler, eşleşen oyuncuların çoğunluk oyuyla eşleştirilir. Sonra ikinci turda
aynı kulüpte, ismi birebir ve doğum tarihi yakın olanlar eşleşir.
"""

import re
import unicodedata
from collections import Counter, defaultdict

from rapidfuzz import fuzz


ISIM_ESIGI_DOGUMLU = 70
ISIM_ESIGI_DOGUMSUZ = 92
ISIM_ESIGI_AYNI_KULUP = 95
DOGUM_TOLERANS_GUN = 400
KULUP_MIN_OY = 3

# NFKD ile ayrışmayan harfler
_OZEL_HARFLER = str.maketrans({
    "đ": "dj", "Đ": "dj", "ı": "i", "İ": "i", "ø": "o", "Ø": "o", "ł": "l", "Ł": "l",
    "ß": "ss", "æ": "ae", "Æ": "ae", "œ": "oe", "þ": "th", "ð": "d",
})


def normalize_name(isim):
    if not isim:
        return ""

    metin = str(isim).translate(_OZEL_HARFLER)
    metin = unicodedata.normalize("NFKD", metin)
    metin = "".join(h for h in metin if not unicodedata.combining(h))
    metin = re.sub(r"[^a-z0-9 ]", " ", metin.lower())

    return re.sub(r"\s+", " ", metin).strip()


def name_score(a, b):
    """0-100. Sıra farkını ('Santos Hevertton') ve eksik ikinci adları tolere eder."""

    a, b = normalize_name(a), normalize_name(b)

    if not a or not b:
        return 0

    return max(fuzz.token_sort_ratio(a, b), fuzz.token_set_ratio(a, b))


def match_players(kaynak, hedef):
    """kaynak / hedef: [{"id", "name", "date_of_birth", "club"}] listeleri.

    Dönen: {kaynak_id: (hedef_id, skor)}
    """

    dogum_indeksi = defaultdict(list)

    for h in hedef:
        dogum_indeksi[h.get("date_of_birth")].append(h)

    adaylar = []

    for k in kaynak:
        dogum = k.get("date_of_birth")

        if dogum is not None:
            for h in dogum_indeksi.get(dogum, []):
                skor = name_score(k["name"], h["name"])

                if skor >= ISIM_ESIGI_DOGUMLU:
                    # Doğum tarihi tutan eşleşmeye bonus: aynı isimli ikizlerden ayırt eder
                    adaylar.append((skor + 100, k["id"], h["id"], skor))
        else:
            for h in hedef:
                if normalize_name(k.get("club")) != normalize_name(h.get("club")):
                    continue

                # Doğum tarihi yokken tek adın tam isme 100 alması riskli → sadece sıra toleransı
                skor = fuzz.token_sort_ratio(normalize_name(k["name"]), normalize_name(h["name"]))

                if skor >= ISIM_ESIGI_DOGUMSUZ:
                    adaylar.append((skor, k["id"], h["id"], skor))

    # Açgözlü atama: en güçlü eşleşmeden başla, her iki taraf bir kez kullanılır
    adaylar.sort(key=lambda a: a[0], reverse=True)
    kullanilan_k, kullanilan_h, sonuc = set(), set(), {}

    for _, k_id, h_id, skor in adaylar:
        if k_id in kullanilan_k or h_id in kullanilan_h:
            continue

        sonuc[k_id] = (h_id, skor)
        kullanilan_k.add(k_id)
        kullanilan_h.add(h_id)

    return sonuc


def match_players_same_club(kaynak, hedef, max_gun_farki=DOGUM_TOLERANS_GUN):
    """İkinci tur: ilk turda eşleşmeyenler için.

    Kaynaklar genç oyuncuların doğum tarihinde sık anlaşamıyor (1 gün kayma,
    gün/ay karışması, '1 Ocak' yer tutucusu). Aynı kulüpteki, ismi neredeyse
    birebir aynı ve doğum tarihi en fazla `max_gun_farki` gün farklı oyuncu eşleşir.
    Burada 'club' alanları kulüp eşleşmesinden sonra ortak kimliği taşımalıdır.
    """

    adaylar = []

    for k in kaynak:
        for h in hedef:
            if k.get("club") is None or k.get("club") != h.get("club"):
                continue

            d1, d2 = k.get("date_of_birth"), h.get("date_of_birth")

            if d1 is not None and d2 is not None and abs((d1 - d2).days) > max_gun_farki:
                continue

            skor = fuzz.token_sort_ratio(normalize_name(k["name"]), normalize_name(h["name"]))

            if skor >= ISIM_ESIGI_AYNI_KULUP:
                adaylar.append((skor, k["id"], h["id"]))

    adaylar.sort(reverse=True)
    kullanilan_k, kullanilan_h, sonuc = set(), set(), {}

    for skor, k_id, h_id in adaylar:
        if k_id in kullanilan_k or h_id in kullanilan_h:
            continue

        sonuc[k_id] = (h_id, skor)
        kullanilan_k.add(k_id)
        kullanilan_h.add(h_id)

    return sonuc


def match_clubs(oyuncu_eslesmeleri, kaynak_kulup, hedef_kulup, min_oy=KULUP_MIN_OY):
    """Eşleşen oyuncuların kulüplerinden çoğunluk oyu ile kulüp eşleştirmesi.

    oyuncu_eslesmeleri: {kaynak_oyuncu_id: (hedef_oyuncu_id, skor)}
    kaynak_kulup / hedef_kulup: {oyuncu_id: kulup_id}
    Dönen: {kaynak_kulup_id: hedef_kulup_id}
    """

    oylar = defaultdict(Counter)

    for k_oyuncu, (h_oyuncu, _) in oyuncu_eslesmeleri.items():
        k_kulup, h_kulup = kaynak_kulup.get(k_oyuncu), hedef_kulup.get(h_oyuncu)

        if k_kulup is not None and h_kulup is not None:
            oylar[k_kulup][h_kulup] += 1

    sonuc = {}

    for k_kulup, sayac in oylar.items():
        h_kulup, oy = sayac.most_common(1)[0]

        if oy >= min_oy:
            sonuc[k_kulup] = h_kulup

    return sonuc
