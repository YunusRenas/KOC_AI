"""bundesliga.com: oyuncu site haritası ve oyuncu sayfasındaki gömülü Angular durumu (<script id="ng-state">).

Sayfa sunucuda hazır gelir; koşu değerleri bu sezonun toplamıdır (dakika ve maç maç değer yok).
"""

import json
import re
from datetime import date


class ParseError(Exception):
    pass


YARISMA = {"DFL-COM-000001": "GER1", "DFL-COM-000002": "GER2"}

_DURUM = re.compile(r'<script id="ng-state"[^>]*>(.*?)</script>', re.S)
_ADRES = re.compile(r"/(?P<yarisma>DFL-COM-\w+)/seasons/(?P<sezon>DFL-SEA-\w+)/stats/"
                    r"(?P<tur>playerPage/|playerRankings/intensiveRuns/)")
_SLUG = re.compile(r"<loc>https?://www\.bundesliga\.com/en/player/([^<]+)</loc>")


def parse_sitemap(xml):
    """Oyuncu site haritası → slug listesi (sırası korunur)."""

    return _SLUG.findall(xml or "")


def _gez(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _gez(v)
    elif isinstance(o, list):
        for v in o:
            yield from _gez(v)


def _deger(istatistik, anahtar):
    x = (istatistik or {}).get(anahtar)
    return x.get("value") if isinstance(x, dict) else None


def _tarih(metin):
    try:
        return date.fromisoformat(metin) if metin else None
    except ValueError:
        return None


def parse_player(html):
    """Oyuncu sayfası → kimlik, doğum tarihi, kulüp, lig ve bu sezonun koşu toplamları."""

    m = _DURUM.search(html or "")
    if not m:
        raise ParseError("ng-state yok")
    try:
        durum = json.loads(m.group(1))
    except ValueError as hata:
        raise ParseError(f"ng-state okunamadı: {hata}") from hata

    oyuncu = sezon = None
    for d in _gez(durum):
        if oyuncu is None and str(d.get("id", "")).startswith("DFL-OBJ-") and isinstance(d.get("names"), dict):
            oyuncu = d
        if sezon is None and d.get("seasonState") == "running" and isinstance(d.get("season"), dict):
            sezon = d["season"]

    if oyuncu is None:
        raise ParseError("oyuncu nesnesi yok")
    sezon_id = (sezon or {}).get("seasonId")

    # Sayfa, oyuncu bu sezon oynamadıysa son oynadığı (eski) sezonun toplamını gömebiliyor (Lochoshvili: 2025/26
    # 2. Bundesliga, 33 maç). Sezon kimliği yalnız verinin adresinde: ".../<DFL-COM-…>/seasons/<DFL-SEA-…>/stats/...".
    # Yalnız yürüyen sezonunki alınır. İstatistik: {"b": {...}, "u": ".../playerPage/<oyuncu>/seasonStats.json"} ya da
    # "_getDataFromFirebase-<adres>": {...}. Yoğun koşu oyuncu istatistiğinde değil, sıralama yanıtında:
    # {"b": {"dflDatalibraryObjectId", "value"}, "u": ".../playerRankings/intensiveRuns/<oyuncu>.json"}
    # Aynı sezonda iki ligde (kış transferi) iki toplam olabilir: yarışmaya göre toplanır, ligin toplamı seçilir.
    istatistikler, yogunlar = {}, {}            # lig → veri
    for anahtar, kayit in (durum.items() if isinstance(durum, dict) else []):
        if not isinstance(kayit, dict):
            continue
        if str(anahtar).startswith("_getDataFromFirebase-"):
            adres, veri = anahtar, kayit
        else:
            adres, veri = kayit.get("u"), kayit.get("b")
        a = _ADRES.search(str(adres or ""))
        if a is None or not isinstance(veri, dict) or sezon_id is None or a.group("sezon") != sezon_id:
            continue
        yarisma = YARISMA.get(a.group("yarisma"))
        # Çeviri sözlüklerinde aynı anahtarlar metinle geçer; istatistikte değer {"value": x} sözlüğüdür
        if a.group("tur") == "playerPage/":
            if isinstance(veri.get("distanceCovered"), dict) and isinstance(veri.get("matchesPlayed"), dict):
                istatistikler.setdefault(yarisma, veri)
        elif veri.get("dflDatalibraryObjectId") == oyuncu["id"]:
            yogunlar[yarisma] = veri.get("value")

    adlar = oyuncu["names"]
    yarismalar = (((oyuncu.get("seasons") or {}).get(sezon_id) or {}).get("competitions") or {}) if sezon_id else {}
    ligler = {YARISMA[k] for k in yarismalar if k in YARISMA}
    if len(ligler) != 1:                        # iki lig ya da hiç: verisi olan tek yarışma belirler
        adaylar = (set(istatistikler) | set(yogunlar)) - {None}
        if len(adaylar) == 1:
            ligler = adaylar
    lig = next(iter(ligler)) if len(ligler) == 1 else None
    if lig is not None:
        istatistik, yogun = istatistikler.get(lig), yogunlar.get(lig)
    else:                                       # lig belli değil: tek toplam varsa o (toplayıcı ligi kendisi seçer)
        istatistik = next(iter(istatistikler.values())) if len(istatistikler) == 1 else None
        yogun = next(iter(yogunlar.values())) if len(yogunlar) == 1 else None
    sezon_adi = (sezon or {}).get("name")
    mac = _deger(istatistik, "matchesPlayed")

    return {
        "dfl_id": oyuncu["id"],
        "name": adlar.get("alias") or adlar.get("full"),
        "birth_date": _tarih((oyuncu.get("birth") or {}).get("date")),
        "club_dfl_id": ((oyuncu.get("club") or {}).get("externalClubIds") or {}).get("dflDatalibraryClubId"),
        "league": lig,
        "leagues": ligler,
        "season": sezon_adi.replace("-", "/") if sezon_adi else None,
        "matches": int(mac or 0),
        "distance_km": _deger(istatistik, "distanceCovered"),
        "sprints": _deger(istatistik, "sprints"),
        "intensive_runs": yogun,
        "top_speed": _deger(istatistik, "maximumSpeed"),
    }
