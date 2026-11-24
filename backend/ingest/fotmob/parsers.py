"""FotMob sayfalarından veri çıkaran saf fonksiyonlar (ağ erişimi yok).

FotMob'un robots.txt kuralı gereği /api uçları kullanılmaz; normal sayfaların
içine gömülü __NEXT_DATA__ JSON'u okunur.
"""

import json
import re
from datetime import date

from ingest.fotmob.oyuncu_mac import oyuncu_istatistikleri


_NEXT_DATA_RE = re.compile(
    # Etikette ek özellikler olabilir (2026-11-24: crossorigin="anonymous" eklendi).
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S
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

def _takim(html):
    props = page_props(html)
    takim = next(
        (v for k, v in (props.get("fallback") or {}).items() if k.startswith("team-")), None
    )

    if takim is None:
        raise ParseError("takım verisi bulunamadı")

    return takim


def team_offers_squad(html):
    """Takım sayfası → FotMob bu takımın kadrosunu yayınlıyor mu ('squad' sekmesi var mı)."""

    return "squad" in (_takim(html).get("tabs") or [])


def parse_team_squad(html):
    """Takım kadro sayfası → oyuncu listesi (teknik ekip hariç)."""

    takim = _takim(html)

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


# ---------------- maç detayı (rakip analizi) ----------------

# Takım istatistiklerinden alınanlar: FotMob anahtarı → bizim sütun
_TAKIM_ISTATISTIKLERI = {
    "BallPossesion": "possession",
    "expected_goals": "xg",
    "total_shots": "shots",
    "ShotsOnTarget": "shots_on_target",
    "big_chance": "big_chances",
    "corners": "corners",
}


def _takim_istatistikleri(content):
    """[ev, deplasman] istatistik sözlükleri. Detaylı veri olmayan liglerde boş kalır."""

    sonuc = [{}, {}]
    gruplar = ((((content.get("stats") or {}).get("Periods") or {}).get("All") or {}).get("stats")) or []

    for grup in gruplar:
        for kalem in grup.get("stats") or []:
            sutun = _TAKIM_ISTATISTIKLERI.get(kalem.get("key"))
            degerler = kalem.get("stats") or []

            if not sutun or len(degerler) != 2 or kalem.get("type") == "title":
                continue

            for i in (0, 1):
                if sutun not in sonuc[i] and degerler[i] is not None:
                    # "219 (76%)" gibi metinlerde ilk sayı
                    sonuc[i][sutun] = _sayi(str(degerler[i]).split(" ")[0])

    return sonuc


def _degisiklik_dakikasi(performans, tur):
    for olay in (performans or {}).get("substitutionEvents") or []:
        if olay.get("type") == tur:
            return olay.get("time")

    return None


def parse_match(html):
    """Bitmiş maç sayfası → {"match", "teams", "lineups", "events", "shots", "unavailable", "player_stats"}.

    Kapsam lige göre değişir: üst liglerde hepsi, orta seviyede şut haritası yok, en
    alt seviyede çoğu zaman sadece goller ve kartlar vardır (kadro listeleri boş döner).
    Saha konumu (x: 0 kale → 1 rakip kale, y: 0-1 genişlik) FotMob'un yatay dizilişinden.
    Şut koordinatları oyuncu şut haritasıyla aynı: x 0-105 (rakip kaleye doğru), y 0-68.
    """

    props = page_props(html)
    genel = props.get("general") or {}
    takimlar = (props.get("header") or {}).get("teams") or []
    content = props.get("content") or {}

    if len(takimlar) != 2 or not genel.get("matchId"):
        raise ParseError("maç başlığı bulunamadı")

    mac_id = int(genel["matchId"])
    ev_id, dep_id = int(takimlar[0]["id"]), int(takimlar[1]["id"])
    mac = {
        "match_id": mac_id,
        "league_fotmob_id": genel.get("leagueId"),
        "parent_league_fotmob_id": genel.get("parentLeagueId"),
        "date": _utc_tarih(genel.get("matchTimeUTCDate")),
        "round": str(genel.get("matchRound")) if genel.get("matchRound") is not None else None,
        "coverage": genel.get("coverageLevel"),
        "home_fotmob_id": ev_id,
        "home_name": takimlar[0].get("name"),
        "away_fotmob_id": dep_id,
        "away_name": takimlar[1].get("name"),
        "home_goals": takimlar[0].get("score"),
        "away_goals": takimlar[1].get("score"),
        "finished": bool(genel.get("finished")),
        "heatmap_path": content.get("heatmapUrl"),
    }

    dizilis = content.get("lineup") or {}
    # "lastStarting11" vb. maç öncesi tahmindir; sadece gerçek kadro alınır
    gercek = dizilis.get("lineupType") == "standard"
    istatistik = _takim_istatistikleri(content)
    takim_satirlari, kadrolar, eksikler = [], [], []

    for i, (anahtar, takim_id) in enumerate((("homeTeam", ev_id), ("awayTeam", dep_id))):
        t = dizilis.get(anahtar) or {}

        takim_satirlari.append({
            "match_id": mac_id,
            "team_fotmob_id": takim_id,
            "is_home": i == 0,
            "formation": t.get("formation") if gercek else None,
            "coach": (t.get("coach") or {}).get("name"),
            "team_rating": _sayi(t.get("rating")),
            **{s: istatistik[i].get(s) for s in _TAKIM_ISTATISTIKLERI.values()},
        })

        for ilk11, liste in ((True, t.get("starters")), (False, t.get("subs"))):
            for o in (liste or []) if gercek else []:
                performans = o.get("performance") or {}
                yerlesim = o.get("horizontalLayout") or {}
                girdi = _degisiklik_dakikasi(performans, "subIn")

                if not ilk11 and girdi is None:
                    continue  # oyuna girmeyen yedek

                kadrolar.append({
                    "match_id": mac_id,
                    "team_fotmob_id": takim_id,
                    "player_fotmob_id": int(o["id"]),
                    "name": o.get("name"),
                    "starter": ilk11,
                    "position_id": o.get("positionId"),
                    "usual_position_id": o.get("usualPlayingPositionId"),
                    "x": _sayi(yerlesim.get("x")) if ilk11 else None,
                    "y": _sayi(yerlesim.get("y")) if ilk11 else None,
                    "shirt": o.get("shirtNumber"),
                    "rating": _sayi(performans.get("rating")),
                    "minute_in": 0 if ilk11 else girdi,
                    "minute_out": _degisiklik_dakikasi(performans, "subOut"),
                })

        for o in t.get("unavailable") or []:
            durum = o.get("unavailability") or {}
            eksikler.append({
                "match_id": mac_id,
                "team_fotmob_id": takim_id,
                "player_fotmob_id": int(o["id"]),
                "name": o.get("name"),
                "type": durum.get("type"),                    # injury, suspension ...
                "expected_return": durum.get("expectedReturn"),
            })

    sutlar = []

    for s in (content.get("shotmap") or {}).get("shots") or []:
        sutlar.append({
            "match_id": mac_id,
            "team_fotmob_id": s.get("teamId"),
            "shot_id": s.get("id"),
            "player_fotmob_id": s.get("playerId"),
            "minute": s.get("min"),
            "x": _sayi(s.get("x")),
            "y": _sayi(s.get("y")),
            "xg": _sayi(s.get("expectedGoals")),
            "xgot": _sayi(s.get("expectedGoalsOnTarget")),
            "result": s.get("eventType"),
            "situation": s.get("situation"),
            "shot_type": s.get("shotType"),
            "own_goal": bool(s.get("isOwnGoal")),
        })

    olaylar = []

    for e in (((content.get("matchFacts") or {}).get("events") or {}).get("events")) or []:
        tur = e.get("type")

        if e.get("isPenaltyShootoutEvent") or tur not in ("Goal", "Card"):
            continue

        if tur == "Goal":
            durum = (e.get("shotmapEvent") or {}).get("situation")
            penalti = durum == "Penalty" or "penalty" in str(e.get("goalDescriptionKey") or "").lower()
            tur_adi = "own_goal" if e.get("ownGoal") else "goal"
        else:
            kart = str(e.get("card") or "").lower()
            tur_adi = {"yellow": "yellow", "red": "red", "yellowred": "second_yellow"}.get(kart, kart or "card")
            durum, penalti = None, False

        olaylar.append({
            "match_id": mac_id,
            # Gollerde isHome golün yazıldığı taraf (kendi kalesine golde de skoru artan taraf)
            "team_fotmob_id": ev_id if e.get("isHome") else dep_id,
            "type": tur_adi,
            "minute": e.get("time"),
            "added": e.get("overloadTime") or 0,
            "player_fotmob_id": e.get("playerId") or (e.get("player") or {}).get("id"),
            "assist_fotmob_id": e.get("assistPlayerId"),
            "situation": durum,
            "penalty": penalti,
        })

    return {
        "match": mac,
        "teams": takim_satirlari,
        "lineups": kadrolar,
        "events": olaylar,
        "shots": sutlar,
        "unavailable": eksikler,
        "player_stats": oyuncu_istatistikleri(content, mac_id),
    }
