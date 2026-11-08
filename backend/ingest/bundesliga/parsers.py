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

    oyuncu = istatistik = sezon = None
    for d in _gez(durum):
        if oyuncu is None and str(d.get("id", "")).startswith("DFL-OBJ-") and isinstance(d.get("names"), dict):
            oyuncu = d
        # Çeviri sözlüklerinde aynı anahtarlar metinle geçer; istatistikte değer {"value": x} sözlüğüdür
        if istatistik is None and isinstance(d.get("distanceCovered"), dict) and isinstance(d.get("matchesPlayed"), dict):
            istatistik = d
        if sezon is None and d.get("seasonState") == "running" and isinstance(d.get("season"), dict):
            sezon = d["season"]

    if oyuncu is None:
        raise ParseError("oyuncu nesnesi yok")

    # Yoğun koşu oyuncu istatistiğinde değil, sayfaya gömülü sıralama yanıtında:
    # {"b": {"dflDatalibraryObjectId", "value"}, "u": ".../<DFL-COM-…>/seasons/…/playerRankings/intensiveRuns/<oyuncu>.json"}
    yogun, yogun_ligi = None, None
    if isinstance(durum, dict):
        for kayit in durum.values():
            b = kayit.get("b") if isinstance(kayit, dict) else None
            u = re.search(r"/(DFL-COM-\w+)/seasons/[^/]+/stats/playerRankings/intensiveRuns/", str(kayit.get("u", ""))) \
                if isinstance(b, dict) else None
            if u and b.get("dflDatalibraryObjectId") == oyuncu["id"]:
                yogun, yogun_ligi = b.get("value"), YARISMA.get(u.group(1))

    adlar = oyuncu["names"]
    sezon_id = (sezon or {}).get("seasonId")
    yarismalar = (((oyuncu.get("seasons") or {}).get(sezon_id) or {}).get("competitions") or {}) if sezon_id else {}
    ligler = {YARISMA[k] for k in yarismalar if k in YARISMA}
    if len(ligler) != 1 and yogun_ligi:          # iki lig ya da hiç: sıralama yanıtının yarışması belirler
        ligler = {yogun_ligi}
    sezon_adi = (sezon or {}).get("name")
    mac = _deger(istatistik, "matchesPlayed")

    return {
        "dfl_id": oyuncu["id"],
        "name": adlar.get("alias") or adlar.get("full"),
        "birth_date": _tarih((oyuncu.get("birth") or {}).get("date")),
        "club_dfl_id": ((oyuncu.get("club") or {}).get("externalClubIds") or {}).get("dflDatalibraryClubId"),
        "league": next(iter(ligler)) if len(ligler) == 1 else None,
        "leagues": ligler,
        "season": sezon_adi.replace("-", "/") if sezon_adi else None,
        "matches": int(mac or 0),
        "distance_km": _deger(istatistik, "distanceCovered"),
        "sprints": _deger(istatistik, "sprints"),
        "intensive_runs": yogun,
        "top_speed": _deger(istatistik, "maximumSpeed"),
    }
