"""FotMob sayfalarından veri çıkaran saf fonksiyonlar (ağ erişimi yok).

FotMob'un robots.txt kuralı gereği /api uçları kullanılmaz; normal sayfaların
içine gömülü __NEXT_DATA__ JSON'u okunur.
"""

import json
import re
from datetime import date


_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)
_TEAM_URL_RE = re.compile(r"^/teams/(\d+)/")


class ParseError(Exception):
    pass


def page_props(html):
    eslesme = _NEXT_DATA_RE.search(html or "")

    if not eslesme:
        raise ParseError("__NEXT_DATA__ bulunamadı")

    return json.loads(eslesme.group(1))["props"]["pageProps"]


def _utc_tarih(deger):
    """{'utcTime': '1992-06-15T00:00:00.000Z'} veya '1992-06-15' → date."""

    if isinstance(deger, dict):
        deger = deger.get("utcTime")

    if not deger:
        return None

    return date.fromisoformat(str(deger)[:10])


def _sayi(deger):
    try:
        return float(deger)
    except (TypeError, ValueError):
        return None


# ---------------- lig ----------------

def parse_league_teams(html):
    """Lig sayfası → [{fotmob_id, name}]. Grup/yarı sezon gibi çoklu tabloları da tarar."""

    props = page_props(html)
    takimlar = {}

    def gez(dugum):
        if isinstance(dugum, dict):
            url = dugum.get("pageUrl")

            if isinstance(url, str) and "id" in dugum and "name" in dugum:
                eslesme = _TEAM_URL_RE.match(url)

                if eslesme:
                    takimlar[int(dugum["id"])] = {"fotmob_id": int(dugum["id"]), "name": dugum["name"]}

            for deger in dugum.values():
                gez(deger)
        elif isinstance(dugum, list):
            for deger in dugum:
                gez(deger)

    gez(props.get("table") or [])

    return list(takimlar.values())


# ---------------- takım kadrosu ----------------

def parse_team_squad(html):
    """Takım kadro sayfası → oyuncu listesi (teknik ekip hariç)."""

    props = page_props(html)
    takim = next(
        (v for k, v in (props.get("fallback") or {}).items() if k.startswith("team-")), None
    )

    if takim is None:
        raise ParseError("takım verisi bulunamadı")

    takim_id = (takim.get("details") or {}).get("id")
    oyuncular = []

    for grup in ((takim.get("squad") or {}).get("squad") or []):
        if grup.get("title") == "coach":
            continue

        for uye in grup.get("members") or []:
            sakatlik = uye.get("injury")

            oyuncular.append({
                "fotmob_id": int(uye["id"]),
                "name": uye.get("name"),
                "date_of_birth": _utc_tarih(uye.get("dateOfBirth")),
                "height_cm": uye.get("height"),
                "country": uye.get("cname"),
                "position_group": grup.get("title"),       # keepers, defenders, midfielders, attackers
                "positions": uye.get("positionIdsDesc"),   # ör. "RW,ST"
                "shirt_number": uye.get("shirtNumber"),
                "market_value_eur": uye.get("transferValue"),
                "injured": sakatlik is not None,
                "injury_note": json.dumps(sakatlik, ensure_ascii=False) if sakatlik else None,
                "team_fotmob_id": takim_id,
            })

    return oyuncular


# ---------------- oyuncu ----------------

def _bilgi(veri, baslik):
    for satir in veri.get("playerInformation") or []:
        if satir.get("title") == baslik:
            return (satir.get("value") or {})
    return {}


def _istatistik_kalemleri(bolum):
    for kalem in (bolum or {}).get("items") or []:
        if kalem.get("display") == "stats-group" or "items" in kalem:
            yield from _istatistik_kalemleri(kalem)
        elif "localizedTitleId" in kalem:
            yield kalem


def parse_player(html):
    """Oyuncu sayfası → {"profile", "season_stats", "matches", "shots", "positions"}."""

    veri = page_props(html).get("data")

    if not veri:
        raise ParseError("oyuncu verisi bulunamadı")

    oyuncu_id = int(veri["id"])
    takim = veri.get("primaryTeam") or {}
    ana_lig = veri.get("mainLeague") or {}

    profil = {
        "fotmob_id": oyuncu_id,
        "name": veri.get("name"),
        "date_of_birth": _utc_tarih(veri.get("birthDate")),
        "contract_until": _utc_tarih(veri.get("contractEnd")),
        "team_fotmob_id": takim.get("teamId"),
        "team_name": takim.get("teamName"),
        "on_loan": takim.get("onLoan"),
        "height_cm": _bilgi(veri, "Height").get("numberValue"),
        "foot": (_bilgi(veri, "Preferred foot").get("fallback") or None),
        "country": _bilgi(veri, "Country").get("fallback"),
        "injury": json.dumps(veri["injuryInformation"], ensure_ascii=False)
        if veri.get("injuryInformation") else None,
    }

    # Ana ligdeki güncel sezon istatistikleri (per-90 ve yüzdelik dilimlerle)
    sezon = veri.get("firstSeasonStats") or {}
    istatistikler = {}

    for bolum in (sezon.get("topStatCard"), sezon.get("statsSection")):
        for kalem in _istatistik_kalemleri(bolum):
            istatistikler[kalem["localizedTitleId"]] = {
                "value": _sayi(kalem.get("statValue")),
                "per90": _sayi(kalem.get("per90")),
                "pct": _sayi(kalem.get("percentileRank")),
                "pct90": _sayi(kalem.get("percentileRankPer90")),
            }

    dakika = next(
        (s.get("value") for s in ana_lig.get("stats") or []
         if s.get("localizedTitleId") == "minutes_played"),
        None,
    )

    sezon_istatistikleri = {
        "fotmob_id": oyuncu_id,
        "league_fotmob_id": ana_lig.get("leagueId"),
        "season": ana_lig.get("season"),
        "minutes": dakika,
        "stats": istatistikler,
    }

    maclar = []

    for mac in veri.get("recentMatches") or []:
        reyting = _sayi((mac.get("ratingProps") or {}).get("rating"))

        maclar.append({
            "fotmob_id": oyuncu_id,
            "match_id": mac.get("id"),
            "date": _utc_tarih(mac.get("matchDate")),
            "league_fotmob_id": mac.get("leagueId"),
            "league_name": mac.get("leagueName"),
            "team_fotmob_id": mac.get("teamId"),
            "opponent_fotmob_id": mac.get("opponentTeamId"),
            "is_home": mac.get("isHomeTeam"),
            "minutes": mac.get("minutesPlayed"),
            "goals": mac.get("goals"),
            "assists": mac.get("assists"),
            "yellow_cards": mac.get("yellowCards"),
            "red_cards": mac.get("redCards"),
            # FotMob detaylı veri olmayan liglerde reytingi 0 gösteriyor → None
            "rating": reyting if reyting else None,
            "on_bench": mac.get("onBench"),
        })

    sutlar = []
    sut_haritasi = sezon.get("shotmap")

    for sut in sut_haritasi if isinstance(sut_haritasi, list) else []:
        sutlar.append({
            "fotmob_id": oyuncu_id,
            "shot_id": sut.get("id"),
            "minute": sut.get("min"),
            "x": sut.get("x"),
            "y": sut.get("y"),
            "xg": sut.get("expectedGoals"),
            "xgot": sut.get("expectedGoalsOnTarget"),
            "result": sut.get("eventType"),
            "shot_type": sut.get("shotType"),
            "situation": sut.get("situation"),
        })

    pozisyonlar = []

    for poz in (veri.get("positionDescription") or {}).get("positions") or []:
        saha = poz.get("pitchPositionData") or {}

        pozisyonlar.append({
            "fotmob_id": oyuncu_id,
            "position": (poz.get("strPos") or {}).get("key"),
            "label": (poz.get("strPos") or {}).get("label"),
            "matches": poz.get("occurences"),
            "is_main": poz.get("isMainPosition"),
            "pitch_x": saha.get("right"),
            "pitch_y": saha.get("top"),
        })

    return {
        "profile": profil,
        "season_stats": sezon_istatistikleri,
        "matches": maclar,
        "shots": sutlar,
        "positions": pozisyonlar,
    }


# ---------------- lig fikstürü / sonuçlar ----------------

_SKOR_RE = re.compile(r"(\d+)\s*-\s*(\d+)")


def sezon_kimligi(sezon):
    """FotMob sezonu → Transfermarkt sezon kimliği (başlangıç yılı).

    '2026/2027' → 2026. Takvim yılı sezonu '2026' → 2025 (Transfermarkt, ör. Brezilya
    2026 sezonunu saison_id=2025 ile tutar; Kaggle verisiyle aynı sayılsın diye).
    """

    sezon = str(sezon or "")
    eslesme = re.match(r"(\d{4})(?:/(\d{4}))?", sezon)

    if not eslesme:
        return None

    yil = int(eslesme.group(1))
    return yil if eslesme.group(2) else yil - 1


def parse_league_fixtures(html):
    """Lig sayfası → (sezon, [maç]). Sadece biten, iptal/hükmen olmayan maçlarda skor doludur."""

    props = page_props(html)
    sezon = (props.get("details") or {}).get("selectedSeason")
    lig_id = (props.get("details") or {}).get("id")
    maclar = []

    for m in ((props.get("fixtures") or {}).get("allMatches") or []):
        durum = m.get("status") or {}
        skor = _SKOR_RE.search(durum.get("scoreStr") or "")
        gecerli = durum.get("finished") and not durum.get("cancelled") and not durum.get("awarded") and skor

        maclar.append({
            "match_id": int(m["id"]),
            "league_fotmob_id": lig_id,
            "season": sezon,
            "date": _utc_tarih(durum.get("utcTime")),
            "round": str(m.get("round")) if m.get("round") is not None else None,
            "home_fotmob_id": int(m["home"]["id"]),
            "home_name": m["home"].get("name"),
            "away_fotmob_id": int(m["away"]["id"]),
            "away_name": m["away"].get("name"),
            "home_goals": int(skor.group(1)) if gecerli else None,
            "away_goals": int(skor.group(2)) if gecerli else None,
            "finished": bool(gecerli),
        })

    return sezon, maclar


def available_seasons(html):
    return list(page_props(html).get("allAvailableSeasons") or [])
