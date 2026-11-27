"""Asistanın araçları: mevcut servislerin sade, dil bağımsız sarmalayıcıları.

Her araç bir girdi modeli (pydantic) alır ve sözlük döndürür:
  {"ok": True, ...veri, "assumed": [...]}                 başarılı
  {"ok": False, "reason": "not_found" | "ambiguous" | "no_data", "query": ..., "candidates": [...]}

Oyuncu/kulüp adla ya da veritabanı kimliğiyle verilebilir; adlar cozumle.py ile çözülür.
Sayılar her zaman servislerden gelir; araçlar hesap yapmaz, sadece seçip sadeleştirir
(istisna: gol dökümü ve artı/eksi, kendi saf modüllerinde test edilir).
"""

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable, Literal

import pandas as pd
from fastapi import HTTPException
from pydantic import BaseModel, Field

from assistant.cozumle import kulup_bul, oyuncu_bul
from db import get_connection


log = logging.getLogger(__name__)

Pozisyon = Literal["Goalkeeper", "Defender", "Midfield", "Attack"]

# Soruyu soran kullanıcının id'si (asistan ucu ayarlar); kişiye özel araçlar (izleme listesi) bunu okur
KULLANICI: ContextVar[int | None] = ContextVar("asistan_kullanici", default=None)


@dataclass
class Arac:
    ad: str
    aciklama: str
    girdi: type
    fonksiyon: Callable


ARACLAR: dict[str, Arac] = {}


def arac(ad, girdi):
    def kaydet(fonksiyon):
        ARACLAR[ad] = Arac(ad, (fonksiyon.__doc__ or "").strip(), girdi, fonksiyon)
        return fonksiyon
    return kaydet


def calistir(ad, parametreler):
    """Aracı adıyla çalıştırır; sonuç JSON'a uygun sözlüktür."""

    from opponent_routes import _temiz

    a = ARACLAR[ad]
    girdi = a.girdi.model_validate(parametreler or {})

    try:
        sonuc = a.fonksiyon(girdi)
    except HTTPException as hata:
        sonuc = {"ok": False, "reason": "not_found" if hata.status_code == 404 else "error", "detail": hata.detail}

    return _temiz({"tool": ad, **sonuc})


# ---------------- çözümleme ----------------

class _Cozulemedi(Exception):
    def __init__(self, sonuc):
        self.sonuc = sonuc


def _hata(tur, sorgu, sonuc):
    return {"ok": False, "reason": sonuc.status, "entity": tur, "query": sorgu,
            "candidates": [{"id": a.id, "name": a.name, "club": a.club} for a in sonuc.candidates or []]}


def kulup_coz(deger, varsayimlar):
    if isinstance(deger, int):
        return deger
    s = kulup_bul(deger)
    if s.status != "ok":
        raise _Cozulemedi(_hata("club", deger, s))
    if s.assumed:
        varsayimlar.append({"entity": "club", "query": deger, "name": s.match.name})
    return s.match.id


def oyuncu_coz(deger, kulup, varsayimlar):
    if isinstance(deger, int):
        return deger
    kulup_id = None
    if kulup:
        try:
            kulup_id = kulup_coz(kulup, varsayimlar)
        except _Cozulemedi:
            kulup_id = None        # kulüp bulunamazsa sadece adla dene
    s = oyuncu_bul(deger, kulup_id)
    if s.status != "ok":
        raise _Cozulemedi(_hata("player", deger, s))
    if s.assumed:
        varsayimlar.append({"entity": "player", "query": deger, "name": s.match.name, "club": s.match.club})
    return s.match.id


def _cozumlu(fonksiyon):
    """Çözümleme hatasını aracın cevabına çevirir, varsayımları ekler."""

    def sarmal(girdi):
        varsayimlar = []
        try:
            sonuc = fonksiyon(girdi, varsayimlar)
        except _Cozulemedi as c:
            return c.sonuc
        return {**sonuc, "assumed": varsayimlar}

    sarmal.__doc__ = fonksiyon.__doc__
    return sarmal


# ---------------- oyuncu ----------------

class OyuncuGirdi(BaseModel):
    player: int | str = Field(..., description="Oyuncu adı ya da kimliği")
    club: int | str | None = Field(None, description="Belirsizliği gidermek için kulüp (ör. 'fenerde oynayan')")


def _profil(pid):
    from players_v2_routes import get_player

    return get_player(pid)["player"]


def _kimlik(p):
    return {k: p.get(k) for k in ("id", "name", "age", "club", "club_id", "competition", "competition_key",
                                  "data_level", "position", "sub_position", "foot", "height_cm", "nationality",
                                  "contract_until", "market_value_eur", "is_active")}


@arac("player_profile", OyuncuGirdi)
@_cozumlu
def oyuncu_profili(g, v):
    """Oyuncunun kimliği, kulübü, pozisyonları, rolü, değeri, adil değeri, potansiyeli, sakatlık riski."""

    p = _profil(oyuncu_coz(g.player, g.club, v))
    return {"ok": True, "player": _kimlik(p), "positions": p["positions"], "role": p["role"],
            "current_injury": p["current_injury"], "valuation": p["valuation"], "potential": p["potential"],
            "injury_risk": p["injury_risk"] and {k: p["injury_risk"][k] for k in ("p_injury_180", "p_injury_365", "percentile")}}


@arac("player_stats", OyuncuGirdi)
@_cozumlu
def oyuncu_istatistik(g, v):
    """Bu sezonun istatistikleri (90 dk başına ve yüzdelik dilim), son 1 yılın maç/dakika toplamı, sezon geçmişi."""

    from players_v2_routes import get_player_history, get_player_matches

    pid = oyuncu_coz(g.player, g.club, v)
    p = _profil(pid)
    maclar = get_player_matches(pid, limit=200)["matches"]
    yil_once = (date.today() - timedelta(days=365)).isoformat()
    son_yil = [m for m in maclar if m["date"] and m["date"] >= yil_once]
    oynadi = [m for m in son_yil if (m["minutes"] or 0) > 0]

    # Sezon istatistiği sayfası son maçların gerisinde kalabiliyor: lig maçlarının toplamı da verilir
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT sum(minutes), sum(goals), sum(assists) FROM core.match_player_stats WHERE player_id = %s AND season = "
                        "(SELECT max(season) FROM core.match_player_stats WHERE player_id = %s);", (pid, pid))
            dk, gol, asist = cur.fetchone()
    finally:
        conn.close()
    lig_sezonu = {"minutes": int(dk), "goals": int(gol or 0), "assists": int(asist or 0)} if dk else None

    return {
        "ok": True, "player": _kimlik(p), "current_season": p["current_season"], "league_season": lig_sezonu,
        "last_365": {"matches": len(oynadi), "minutes": sum(m["minutes"] or 0 for m in oynadi),
                     "goals": sum(m["goals"] or 0 for m in oynadi), "assists": sum(m["assists"] or 0 for m in oynadi),
                     "squad_without_playing": len(son_yil) - len(oynadi), "source": "fotmob"},
        "seasons": get_player_history(pid)["seasons"][:8],
    }


@arac("player_injuries", OyuncuGirdi)
@_cozumlu
def oyuncu_sakatlik(g, v):
    """Sakatlık geçmişi (tür, tarih, kaçırılan gün ve maç), şu anki sakatlık ve 6/12 aylık risk."""

    from players_v2_routes import get_player_history

    pid = oyuncu_coz(g.player, g.club, v)
    p = _profil(pid)
    return {"ok": True, "player": _kimlik(p), "current_injury": p["current_injury"], "injury_risk": p["injury_risk"],
            "injuries": get_player_history(pid)["injuries"]}


class GolGirdi(OyuncuGirdi):
    days: int = Field(365, ge=30, le=1500, description="Son kaç gün")
    current_season: bool = Field(False, description="Son N gün yerine oyuncunun son sezonu")


@arac("player_goals", GolGirdi)
@_cozumlu
def oyuncu_golleri(g, v):
    """Gollerin dökümü: penaltılı/penaltısız, takımın kaçıncı golü, eşitleyen, öne geçiren, galibiyet golü."""

    from opponent_routes import _df
    from player_goals import gol_dokumu

    pid = oyuncu_coz(g.player, g.club, v)
    baslangic = date.today() - timedelta(days=g.days)
    conn = get_connection()

    try:
        cur = conn.cursor()
        if g.current_season:
            cur.execute("SELECT min(date) FROM core.match_player_stats WHERE player_id = %s AND season = "
                        "(SELECT max(season) FROM core.match_player_stats WHERE player_id = %s);", (pid, pid))
            baslangic = cur.fetchone()[0] or baslangic
        maclar = _df(
            cur,
            """
            SELECT DISTINCT tm.source, tm.match_id, tm.team_ref, tm.date, tm.opponent_name, tm.goals_for, tm.goals_against
            FROM core.match_events e
            JOIN core.team_matches tm ON tm.source = e.source AND tm.match_id = e.match_id AND tm.team_ref = e.team_ref
            WHERE e.player_id = %(p)s AND e.type = 'goal' AND tm.date >= %(d)s
            ORDER BY tm.date DESC;
            """,
            {"p": pid, "d": baslangic},
        )
        olaylar = _df(
            cur,
            "SELECT e.source, e.match_id, e.id, e.team_ref, e.type, e.minute, e.added, e.player_id, e.penalty "
            "FROM core.match_events e JOIN unnest(%(s)s::text[], %(m)s::bigint[]) AS k(source, match_id) "
            "USING (source, match_id) WHERE e.type IN ('goal', 'own_goal');",
            {"s": list(maclar.source), "m": [int(x) for x in maclar.match_id]},
        ) if not maclar.empty else pd.DataFrame()
    finally:
        conn.close()

    return {"ok": True, "player": _kimlik(_profil(pid)), "since": baslangic, "current_season": g.current_season,
            **gol_dokumu(olaylar, maclar, pid)}


def _sezon_istatistigi(p):
    return (p["current_season"] or {}).get("stats")


class KarsilastirGirdi(BaseModel):
    players: list[int | str] = Field(..., min_length=2, max_length=4)


@arac("compare_players", KarsilastirGirdi)
@_cozumlu
def oyuncu_karsilastir(g, v):
    """2-4 oyuncunun profili; ilk iki oyuncu için birbirine göre artılar ve eksiler."""

    from player_compare import artilar_eksiler
    from recommend import POZISYON_ISTATISTIKLERI

    profiller = [_profil(oyuncu_coz(o, None, v)) for o in g.players]
    a, b = profiller[0], profiller[1]
    ayni = a["position"] == b["position"]
    anahtarlar = list(dict.fromkeys(POZISYON_ISTATISTIKLERI.get(a["position"] or "Attack", [])
                                    + POZISYON_ISTATISTIKLERI.get(b["position"] or "Attack", [])))
    return {
        "ok": True,
        "players": [{**_kimlik(p), "valuation": p["valuation"], "injury_risk": p["injury_risk"],
                     "role": p["role"], "season": p["current_season"]} for p in profiller],
        "pros_cons": artilar_eksiler(_sezon_istatistigi(a), _sezon_istatistigi(b), anahtarlar, ayni_pozisyon=ayni),
        "same_league": a["competition_key"] == b["competition_key"],
    }


class BulGirdi(BaseModel):
    position: Pozisyon | None = None
    sub_positions: list[str] | None = None
    sort_stat: str | None = None
    sort_per90: bool = False
    min_stat: float | None = None
    age_min: int | None = Field(None, ge=14, le=45)
    age_max: int | None = Field(None, ge=14, le=45)
    max_value: int | None = Field(None, ge=0)
    competitions: list[str] | None = Field(None, description="Lig anahtarları, ör. ['FRA2']")
    regions: list[str] | None = None
    foot: Literal["right", "left", "both"] | None = None
    contract_until_max: date | None = None
    min_height_cm: int | None = Field(None, ge=150, le=210)
    exclude_injured: bool = True
    min_minutes: int = 450
    limit: int = Field(10, ge=1, le=30)


def _oneri(istek):
    from recommend_routes import OneriIstegi, recommend

    sonuc = recommend(OneriIstegi(**istek))
    return {"ok": True, "total": sonuc["total"], "players": sonuc["players"]}


@arac("find_players", BulGirdi)
def oyuncu_bul_filtre(g):
    """Profile uyan oyuncuları performans, fiyat/performans, potansiyel ve sakatlık riskine göre sıralar."""

    return {**_oneri(g.model_dump()), "filters": g.model_dump(exclude_none=True)}


class BenzerGirdi(OyuncuGirdi):
    max_value: int | None = Field(None, ge=0, description="En yüksek piyasa değeri (bütçe)")
    cheaper: bool = Field(False, description="Oyuncunun kendi değerinden ucuz olanlar")
    limit: int = Field(10, ge=1, le=30)


@arac("similar_players", BenzerGirdi)
@_cozumlu
def benzer_oyuncular(g, v):
    """Oyun profiline göre en benzer oyuncular; bütçe verilirse ya da 'daha ucuz' istenirse filtrelenir."""

    pid = oyuncu_coz(g.player, g.club, v)
    p = _profil(pid)
    butce = g.max_value
    if g.cheaper and p["market_value_eur"]:
        butce = min(butce or p["market_value_eur"], p["market_value_eur"])

    try:
        sonuc = _oneri({"similar_to": pid, "position": p["position"], "max_value": butce, "limit": g.limit,
                        "min_minutes": 0})
    except HTTPException:
        return {"ok": False, "reason": "no_data", "detail": "similarity_profile_missing", "player": _kimlik(p)}

    return {**sonuc, "player": _kimlik(p), "max_value": butce}


class ProfilGirdi(OyuncuGirdi):
    topic: str | None = Field(None, description="form | yuzdelik | saha | kosu (cevap yalnız o konuyu anlatır)")


@arac("player_match_profile", ProfilGirdi)
@_cozumlu
def oyuncu_mac_profili(g, v):
    """Maç başı istatistik özeti (90 dk + ligindeki aynı mevkide yüzdelik), son 5 maç ve ısı haritası özeti."""

    from db import get_connection
    from opponent_play import izgara_ozeti
    from players_v2_routes import fiziksel_maclar, get_player_match_profile, get_player_profile_12m, son_maclar

    pid = oyuncu_coz(g.player, g.club, v)
    p = _profil(pid)
    profil = get_player_match_profile(pid)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            son = son_maclar(cur, pid)
            fiziksel = fiziksel_maclar(cur, pid, 5) if g.topic == "kosu" else None
            guncel_lig = None
            if g.topic == "kosu":
                cur.execute("SELECT c.competition_key FROM core.players p LEFT JOIN core.clubs c ON c.id = p.current_club_id "
                            "WHERE p.id = %s;", (pid,))
                satir = cur.fetchone()
                guncel_lig = satir[0] if satir else None
    finally:
        conn.close()

    ek = {}
    if g.topic == "kosu":            # son maçlar (km, sprint, hız) + son 12 ayın 90 dk koşusu ve en yüksek hızı
        ist = (get_player_profile_12m(pid).get("stats") or {})
        fiz = {k: ist[k] for k in ("distance", "sprints", "top_speed") if k in ist}
        from takim_kosu import KOSU_LIGLERI

        # Şu an koşu verisi olan ligde değilse (ör. Premier Lig'den ayrıldı) eski maçlar "son maç" diye sunulmaz
        ek = {"physical": fiziksel, "physical_profile": fiz or None, "physical_current": guncel_lig in KOSU_LIGLERI}

    pencere, ozet = None, None
    for ad in ("season", "last5"):
        izgara = ((profil.get("heatmap") or {}).get(ad) or {}).get("grid")
        if (ozet := izgara_ozeti(izgara)) is not None:
            pencere = ad
            break
    return {"ok": True, "player": _kimlik(p), "profile": profil, "recent": son, "heat_summary": ozet,
            "heat_window": pencere, **ek}


# ---------------- takım ----------------

class KulupGirdi(BaseModel):
    club: int | str


class TakimGirdi(KulupGirdi):
    last: int = Field(10, ge=3, le=60)


@arac("player_clean_sheets", OyuncuGirdi)
@_cozumlu
def kaleci_gol_yememe(g, v):
    """Kalecinin sezon sezon gol yemeden tamamladığı maçlar (en az 45 dakika oynadığı maçlar sayılır)."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT season, count(*), count(*) FILTER (WHERE goals_conceded = 0)
                FROM core.match_player_stats
                WHERE player_id = %s AND is_goalkeeper AND minutes >= 45
                GROUP BY season ORDER BY season DESC;
                """,
                (pid,),
            )
            satirlar = cur.fetchall()
    finally:
        conn.close()
    if not satirlar:
        return {"ok": False, "reason": "no_data", "detail": "no_keeper_matches"}
    return {"ok": True, "player": _kimlik(_profil(pid)),
            "seasons": [{"season": s, "matches": n, "clean_sheets": t} for s, n, t in satirlar]}


class YedekGirdi(OyuncuGirdi):
    son_dakika: int | None = Field(None, ge=1, le=90, description="Yalnız maçın son N dakikasında girdiği maçlar da ayrıca sayılır")


def yedek_ozeti(satirlar, son_dakika=None):
    """satirlar: [(girdiği dakika, oynadığı dakika, gol, asist)]."""

    def topla(s):
        return {"matches": len(s), "minutes": int(sum(r[1] or 0 for r in s)),
                "goals": int(sum(r[2] or 0 for r in s)), "assists": int(sum(r[3] or 0 for r in s))}

    return {**topla(satirlar), "son_dakika": son_dakika,
            "filtered": topla([r for r in satirlar if r[0] >= 90 - son_dakika]) if son_dakika else None}


@arac("player_bench", YedekGirdi)
@_cozumlu
def oyuncu_yedek_katkisi(g, v):
    """Bu sezon yedekten girdiği maçlar: maç, dakika, gol, asist (istenirse son N dakikada girdikleri ayrıca)."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT max(season) FROM core.match_player_stats WHERE player_id = %s;", (pid,))
            sezon = cur.fetchone()[0]
            cur.execute(
                """
                SELECT mp.minute_in, s.minutes, s.goals, s.assists
                FROM core.match_players mp
                JOIN core.match_player_stats s ON s.source = mp.source AND s.match_id = mp.match_id
                                              AND s.player_ref = mp.player_ref
                WHERE mp.player_id = %s AND NOT mp.starter AND mp.minute_in IS NOT NULL AND s.season = %s;
                """,
                (pid, sezon),
            )
            satirlar = cur.fetchall()
    finally:
        conn.close()
    return {"ok": True, "player": _kimlik(_profil(pid)), "season": sezon, **yedek_ozeti(satirlar, g.son_dakika)}


@arac("player_cards", OyuncuGirdi)
@_cozumlu
def oyuncu_kartlari(g, v):
    """Takip edilen maçlardaki sarı ve kırmızı kartlar, kapsadığı maç sayısı ve tarih aralığı."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT coalesce(sum(red_cards), 0), coalesce(sum(yellow_cards), 0), count(*), min(date), max(date)
                FROM core.player_matches WHERE player_id = %s AND minutes > 0;
                """,
                (pid,),
            )
            kirmizi, sari, maclar, ilk, son = cur.fetchone()
    finally:
        conn.close()
    return {"ok": True, "player": _kimlik(_profil(pid)), "red": int(kirmizi), "yellow": int(sari), "matches": maclar,
            "since": ilk.isoformat() if ilk else None, "until": son.isoformat() if son else None}


def deger_ozeti(satirlar):
    """satirlar: [(tarih, değer)] eskiden yeniye. En yüksek değer ve yalnız değerin değiştiği kayıtlar (yeniden eskiye, en çok 8)."""

    satirlar = [(t, d) for t, d in satirlar if d is not None]
    if not satirlar:
        return {"peak": None, "changes": []}
    tepe = max(satirlar, key=lambda s: s[1])
    degisen = [s for i, s in enumerate(satirlar) if i == 0 or s[1] != satirlar[i - 1][1]]
    return {"peak": {"date": tepe[0].isoformat(), "value": tepe[1]},
            "changes": [{"date": t.isoformat(), "value": d} for t, d in reversed(degisen)][:8]}


@arac("player_value_history", OyuncuGirdi)
@_cozumlu
def oyuncu_deger_gecmisi(g, v):
    """Piyasa değerinin zaman içindeki değişimi: şu anki değer, en yüksek değer, değişim kayıtları."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT date, value_eur FROM core.player_market_values WHERE player_id = %s ORDER BY date;", (pid,))
            satirlar = cur.fetchall()
    finally:
        conn.close()
    return {"ok": True, "player": _kimlik(_profil(pid)), **deger_ozeti(satirlar)}


@arac("player_positions", OyuncuGirdi)
@_cozumlu
def oyuncu_mevkileri(g, v):
    """Oynadığı mevkiler ve her birinde kaç maç (kaynak sezona ayırmıyor)."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT label, matches FROM core.player_positions WHERE player_id = %s AND matches > 0 ORDER BY matches DESC;",
                        (pid,))
            satirlar = cur.fetchall()
    finally:
        conn.close()
    return {"ok": True, "player": _kimlik(_profil(pid)), "positions": [{"label": a, "matches": n} for a, n in satirlar]}


@arac("player_transfers", OyuncuGirdi)
@_cozumlu
def oyuncu_transferleri(g, v):
    """Son transferler (yeniden eskiye): tarih, kulüpler, bedel. Bedel 0 = bedelsiz ya da kiralık; yok = bilinmiyor."""

    pid = oyuncu_coz(g.player, g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT date, from_club_name, to_club_name, fee_eur FROM core.player_transfers
                WHERE player_id = %s AND date IS NOT NULL ORDER BY date DESC, id DESC LIMIT 8;
                """,
                (pid,),
            )
            satirlar = cur.fetchall()
    finally:
        conn.close()
    return {"ok": True, "player": _kimlik(_profil(pid)),
            "transfers": [{"date": t.isoformat(), "from": a, "to": b, "fee_eur": f} for t, a, b, f in satirlar]}


class TakimOlcumGirdi(KulupGirdi):
    metrics: list[Literal["record", "rank", "shots", "fouls", "cards", "comebacks", "possession", "xg", "results", "defense", "attack",
                          "running"]] = Field(default_factory=list)
    last: int | None = Field(None, ge=1, le=60, description="Son N maç; verilmezse ve sezon da yoksa 10")
    season: Literal["current", "previous"] | None = None
    venue: Literal["home", "away", "both"] | None = None


_MAC_ALANLARI = ("source", "match_id", "team_ref", "opponent_ref", "opponent_name", "date", "season", "competition_ref", "is_home",
                 "goals_for", "goals_against", "xg_for", "xg_against", "shots_for", "shots_against", "possession")


@arac("team_metrics", TakimOlcumGirdi)
@_cozumlu
def takim_olcumu(g, v):
    """Takımın seçilen dönem ve sahadaki sayıları: galibiyet, sıra, şut, faul, kart, geriden gelme, topa sahip olma, xG."""

    from assistant.olcum import lig_sirasi, olcum_ozeti, sec_donem
    from opponent_routes import gorunen_ad
    from players_v2_routes import sezon_etiketi

    kid = kulup_coz(g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT {gorunen_ad('cl.id', 'cl.name')} FROM core.clubs cl WHERE cl.id = %s;", (kid,))
            satir = cur.fetchone()
            ad = satir[0] if satir else None
            cur.execute(f"SELECT {', '.join(_MAC_ALANLARI)} FROM core.team_matches "
                        "WHERE club_id = %s AND goals_for IS NOT NULL AND goals_against IS NOT NULL ORDER BY date DESC;", (kid,))
            maclar = [dict(zip(_MAC_ALANLARI, r)) for r in cur.fetchall()]

            sezon, lig = None, None
            if g.season and not g.last:
                sezon, lig, maclar = sec_donem(maclar, g.season)
            if g.venue in ("home", "away"):
                maclar = [m for m in maclar if m["is_home"] == (g.venue == "home")]
            if sezon is None:                       # "evinde son 5 maç": saha süzüldükten sonra son N
                maclar = maclar[:g.last or 10]
            if not maclar:
                return {"ok": False, "reason": "no_data", "detail": "no_team_matches"}

            ciftler = tuple({(m["source"], m["match_id"]) for m in maclar})
            cur.execute("SELECT source, match_id, team_ref, sum(fouls) FROM core.match_player_stats "
                        "WHERE (source, match_id) IN %s AND fouls IS NOT NULL GROUP BY 1, 2, 3;", (ciftler,))
            faul = {(k, mid, t): int(n) for k, mid, t, n in cur.fetchall()}
            cur.execute("SELECT source, match_id, team_ref, type, minute, added FROM core.match_events "
                        "WHERE (source, match_id) IN %s AND type IN ('goal', 'own_goal', 'yellow', 'red', 'second_yellow');", (ciftler,))
            olaylar = cur.fetchall()

            sira = None
            if sezon is not None and g.venue is None:
                kaynak = maclar[0]["source"]
                cur.execute("SELECT team_ref, goals_for, goals_against FROM core.team_matches WHERE source = %s AND season = %s "
                            "AND competition_ref = %s AND goals_for IS NOT NULL AND goals_against IS NOT NULL;", (kaynak, sezon, lig))
                sira = lig_sirasi(cur.fetchall(), maclar[0]["team_ref"])
    finally:
        conn.close()

    kart = [(k, mid, t, tur) for k, mid, t, tur, _, _ in olaylar if tur in ("yellow", "red", "second_yellow")]
    gol = {}
    for k, mid, t, tur, dakika, uzatma in olaylar:
        if tur in ("goal", "own_goal") and dakika is not None:
            gol.setdefault((k, mid), []).append((t, tur, dakika, uzatma))

    def ozet(alt):
        return olcum_ozeti(alt, faul=faul, kart=kart, gol=gol)

    sonuc = {"ok": True, "club": {"id": kid, "name": ad}, "metrics": g.metrics, "totals": ozet(maclar), "rank": sira,
             "scope": {"last": None if sezon is not None else len(maclar), "season": sezon,
                       "season_label": sezon_etiketi(sezon, lig) if sezon is not None else None, "venue": g.venue}}
    if g.venue == "both":
        sonuc["home"], sonuc["away"] = ozet([m for m in maclar if m["is_home"]]), ozet([m for m in maclar if not m["is_home"]])
    if "running" in g.metrics:      # koşu: dönem/saha süzmesi yok, takımın en yeni verili sezonu (yalnız Premier Lig)
        from takim_kosu import takim_kosu

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                sonuc["totals"]["running"] = takim_kosu(cur, kid)
        finally:
            conn.close()
    if "results" in g.metrics:
        sonuc["matches"] = [{"date": m["date"].isoformat(), "opponent": m["opponent_name"], "is_home": bool(m["is_home"]),
                             "gf": int(m["goals_for"]), "ga": int(m["goals_against"])} for m in maclar[:15]]
    return sonuc


class KosuGirdi(BaseModel):
    league: str | None = Field(None, description="Lig anahtarı (ör. ENG1); verilmezse koşu verisi olan lig (Premier Lig)")


KOSU_LIGI = "ENG1"


@arac("team_running", KosuGirdi)
def takim_kosu_siralamasi(g):
    """Ligde maç başı en çok koşan takımlar (ilk 10). Koşu verisi şimdilik yalnız Premier Lig maçlarında var."""

    from players_v2_routes import competition_name, sezon_etiketi
    from takim_kosu import lig_siralamasi, lig_sezonu

    lig = g.league or KOSU_LIGI
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sezon = lig_sezonu(cur, lig)          # sezon başında (her takım <5 verili maç) geçen sezon
            takimlar = lig_siralamasi(cur, lig, sezon) if sezon is not None else []
    finally:
        conn.close()
    if not takimlar:
        return {"ok": False, "reason": "no_data", "detail": "no_running_data"}
    sonuc = {"ok": True, "league": lig, "league_name": competition_name(lig), "season_label": sezon_etiketi(sezon, lig),
             "teams": [{k: t[k] for k in ("club_id", "name", "matches", "km_per_match", "sprints_per_match")} for t in takimlar[:10]]}
    if g.league is None:
        sonuc["note"] = "only_premier_league"
    return sonuc


class IkiTakimGirdi(BaseModel):
    club_a: int | str
    club_b: int | str
    last: int = Field(5, ge=1, le=20)


def _kulup_adi(cur, kid):
    from opponent_routes import gorunen_ad

    cur.execute(f"SELECT {gorunen_ad('cl.id', 'cl.name')} FROM core.clubs cl WHERE cl.id = %s;", (kid,))
    satir = cur.fetchone()
    return satir[0] if satir else None


@arac("team_h2h", IkiTakimGirdi)
@_cozumlu
def takimlar_arasi(g, v):
    """İki takımın aralarında oynadığı son maçlar: sonuçlar ve galibiyet dağılımı."""

    a, b = kulup_coz(g.club_a, v), kulup_coz(g.club_b, v)
    if a == b:
        return {"ok": False, "reason": "same_team"}
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            ad_a, ad_b = _kulup_adi(cur, a), _kulup_adi(cur, b)
            cur.execute("SELECT date, is_home, goals_for, goals_against, competition_ref FROM core.team_matches "
                        "WHERE club_id = %s AND opponent_club_id = %s AND goals_for IS NOT NULL AND goals_against IS NOT NULL "
                        "ORDER BY date DESC LIMIT %s;", (a, b, g.last))
            satirlar = cur.fetchall()
    finally:
        conn.close()
    maclar = [{"date": t.isoformat(), "home": ad_a if ev else ad_b, "away": ad_b if ev else ad_a,
               "home_goals": int(ag if ev else yg), "away_goals": int(yg if ev else ag), "competition": lig}
              for t, ev, ag, yg, lig in satirlar]
    return {"ok": True, "club_a": {"id": a, "name": ad_a}, "club_b": {"id": b, "name": ad_b}, "matches": maclar,
            "wins_a": sum(s[2] > s[3] for s in satirlar), "draws": sum(s[2] == s[3] for s in satirlar),
            "wins_b": sum(s[2] < s[3] for s in satirlar)}


class IkiTakimKiyasGirdi(BaseModel):
    club_a: int | str
    club_b: int | str


@arac("team_compare", IkiTakimKiyasGirdi)
@_cozumlu
def takimlari_karsilastir(g, v):
    """İki takımın bu sezonki lig sayıları yan yana: puan, gol, xG, şut, topa sahip olma."""

    a, b = kulup_coz(g.club_a, v), kulup_coz(g.club_b, v)
    if a == b:
        return {"ok": False, "reason": "same_team"}
    oa = takim_olcumu(TakimOlcumGirdi(club=a, metrics=["record"], season="current"))
    ob = takim_olcumu(TakimOlcumGirdi(club=b, metrics=["record"], season="current"))
    if not (oa.get("ok") and ob.get("ok")):
        return {"ok": False, "reason": "no_data", "detail": "no_team_matches"}
    return {"ok": True, "season_label": oa["scope"]["season_label"], "a": oa, "b": ob}


LIDER_SUTUNLARI = {"goals", "assists", "total_shots", "fouls", "minutes", "chances_created", "tackles", "xg", "xa", "recoveries", "touches_opp_box",
                   "distance", "sprints", "top_speed"}
LIDER_EN_BUYUK = {"top_speed"}      # toplanmaz: sezonun en yüksek hızı


def lider_ifadesi(metric):
    """Liderlik sorgusundaki SQL ifadesi (sütun adı LIDER_SUTUNLARI'ndan, kullanıcı girdisi değil)."""
    return f"max({metric})" if metric in LIDER_EN_BUYUK else f"sum({metric})"
ORTALAMA_EN_AZ_DAKIKA = 180


def lider_satirlari(satirlar, metric, adet=5):
    """satirlar: [(ad, maç, dakika, değer)]. Ortalama ölçütte (reyting) çok az oynayan öne geçmesin; toplamda 0 liste dışı."""

    if metric == "rating":
        secilen = [s for s in satirlar if s[3] is not None and (s[2] or 0) >= ORTALAMA_EN_AZ_DAKIKA]
    else:
        secilen = [s for s in satirlar if s[3]]
    secilen = sorted(secilen, key=lambda s: s[3], reverse=True)[:adet]
    return [{"name": a, "matches": int(n), "minutes": int(d or 0), "value": round(float(x), 2)} for a, n, d, x in secilen]


class LiderGirdi(KulupGirdi):
    metric: str


@arac("team_leaders", LiderGirdi)
@_cozumlu
def takim_liderleri(g, v):
    """Takımın bu sezon lig maçlarında bir ölçütte en önde olan oyuncuları (gol, asist, şut, faul, dakika, kart, sakatlık...)."""

    from players_v2_routes import sezon_etiketi

    kid = kulup_coz(g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            ad = _kulup_adi(cur, kid)
            cur.execute("SELECT season, competition_ref FROM core.match_player_stats WHERE club_id = %s "
                        "ORDER BY season DESC, date DESC LIMIT 1;", (kid,))
            satir = cur.fetchone()
            sezon, lig = satir if satir else (None, None)
            if g.metric == "injuries":              # son 3 yıl, şu anki kadro
                cur.execute("SELECT p.name, count(*), coalesce(sum(i.days_out), 0), count(*) FROM core.player_injuries i "
                            "JOIN core.players p ON p.id = i.player_id WHERE p.current_club_id = %s AND p.is_active "
                            "AND i.date_from >= current_date - 1095 AND i.category <> 'illness' GROUP BY p.name;", (kid,))
                satirlar = cur.fetchall()
            elif sezon is None:
                satirlar = []
            elif g.metric == "cards":
                # player_matches takım kodu 'fotmob:<id>', team_matches 'fm:<id>': eşleşme kulübün FotMob kimliğiyle
                cur.execute("SELECT p.name, count(*), sum(pm.minutes), sum(pm.yellow_cards) + sum(pm.red_cards) FROM core.player_matches pm "
                            "JOIN core.clubs cl ON pm.team_ref = 'fotmob:' || cl.fotmob_id "
                            "JOIN core.team_matches t ON t.source = pm.source AND t.match_id = pm.match_id AND t.club_id = cl.id "
                            "JOIN core.players p ON p.id = pm.player_id WHERE cl.id = %s AND t.season = %s AND pm.minutes > 0 GROUP BY p.name;",
                            (kid, sezon))
                satirlar = cur.fetchall()
            elif g.metric == "rating":
                cur.execute("SELECT name, count(*), sum(minutes), avg(rating) FROM core.match_player_stats "
                            "WHERE club_id = %s AND season = %s AND minutes > 0 GROUP BY name;", (kid, sezon))
                satirlar = cur.fetchall()
            elif g.metric in LIDER_SUTUNLARI:       # sütun adı sabit kümeden, kullanıcı girdisi değil
                cur.execute(f"SELECT name, count(*), sum(minutes), {lider_ifadesi(g.metric)} FROM core.match_player_stats "
                            "WHERE club_id = %s AND season = %s AND minutes > 0 GROUP BY name;", (kid, sezon))
                satirlar = cur.fetchall()
            else:
                satirlar = []
    finally:
        conn.close()
    return {"ok": True, "club": {"id": kid, "name": ad}, "metric": g.metric, "leaders": lider_satirlari(satirlar, g.metric),
            "season_label": sezon_etiketi(sezon, lig) if sezon is not None and g.metric != "injuries" else None}


@arac("team_box_touches", TakimGirdi)
@_cozumlu
def takim_ceza_sahasi(g, v):
    """Son maçlarda maç başına rakip ceza sahasında topla buluşma: takımın kendisi ve rakipleri."""

    kid = kulup_coz(g.club, v)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH son AS (
                    SELECT source, match_id, team_ref FROM core.team_matches
                    WHERE club_id = %s AND goals_for IS NOT NULL ORDER BY date DESC LIMIT %s
                )
                SELECT sum(m.touches_opp_box) FILTER (WHERE m.team_ref = s.team_ref),
                       sum(m.touches_opp_box) FILTER (WHERE m.team_ref <> s.team_ref)
                FROM son s JOIN core.match_player_stats m ON m.source = s.source AND m.match_id = s.match_id
                GROUP BY s.source, s.match_id;
                """,
                (kid, g.last),
            )
            maclar = [(float(a), float(b)) for a, b in cur.fetchall() if a is not None and b is not None]
    finally:
        conn.close()
    if not maclar:
        return {"ok": False, "reason": "no_data", "detail": "no_box_touches"}
    return {"ok": True, "matches": len(maclar), "own_avg": round(sum(a for a, _ in maclar) / len(maclar), 1),
            "against_avg": round(sum(b for _, b in maclar) / len(maclar), 1)}


class OyunGirdi(TakimGirdi):
    topic: str | None = Field(None, description="kanat | blok | oyun_kurucu | zayif_halka (cevap yalnız o konuyu anlatır)")


@arac("opponent_play", OyunGirdi)
@_cozumlu
def rakip_oyunu(g, v):
    """Takımın son maçlardaki gerçek oyunu: ortalama diziliş, kanat ve saha bölgesi payları, kilit pasörler, zayıf halkalar."""

    import opponent_play_veri
    from db import get_connection

    kid = kulup_coz(g.club, v)
    conn = get_connection()
    try:
        try:
            govde = opponent_play_veri.oyun_verisi(conn, kid, g.last)
        except HTTPException:
            raise
        except Exception:
            log.exception("oyun yapısı hesaplanamadı (kulüp %s)", kid)
            return {"ok": False, "reason": "no_data", "detail": "play_failed"}
        with conn.cursor() as cur:
            cur.execute("SELECT name FROM core.clubs WHERE id = %s;", (kid,))
            satir = cur.fetchone()
    finally:
        conn.close()
    return {"ok": True, "club": {"id": kid, "name": satir[0] if satir else None}, **govde}


@arac("team_analysis", TakimGirdi)
@_cozumlu
def takim_analizi(g, v):
    """Takımın son maçları: form, diziliş sıklığı, muhtemel 11, kilit oyuncular, gol dakikaları ve türleri, şutlar, eksikler."""

    from opponent_routes import get_opponent

    return get_opponent(kulup_coz(g.club, v), last=g.last)


@arac("next_match", KulupGirdi)
@_cozumlu
def sonraki_mac(g, v):
    """Takımın oynanmamış ilk maçı (FotMob fikstürü): tarih, rakip, iç saha/deplasman, turnuva."""

    from ingest.fotmob.fixtures import hedefler
    from ingest.parquet_store import latest_snapshot
    from opponent import sonraki_mac as bul
    from opponent_routes import kulup_bilgisi

    kid = kulup_coz(g.club, v)
    conn = get_connection()
    try:
        from psycopg2.extras import RealDictCursor

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            kulup = kulup_bilgisi(cur, kid)
            cur.execute("SELECT id, fotmob_id FROM core.clubs WHERE fotmob_id IS NOT NULL;")
            fm_kulup = {r["fotmob_id"]: r["id"] for r in cur.fetchall()}
    finally:
        conn.close()

    if not kulup["fotmob_id"]:
        return {"ok": False, "reason": "no_data", "detail": "club_not_on_fotmob", "club": kulup}

    parcalar = [pd.read_parquet(y) for k in hedefler() if (y := latest_snapshot("fotmob", "fixtures", k))]
    if not parcalar:
        return {"ok": False, "reason": "no_data", "detail": "fixtures_not_collected", "club": kulup}

    mac = bul(pd.concat(parcalar, ignore_index=True), kulup["fotmob_id"], date.today())
    if mac is None:
        return {"ok": False, "reason": "no_data", "detail": "no_upcoming_match", "club": kulup}

    return {"ok": True, "club": kulup, "match": {**mac, "opponent_club_id": fm_kulup.get(mac["opponent_fotmob_id"])}}


class TahminGirdi(BaseModel):
    home: int | str
    away: int | str


@arac("predict_match", TahminGirdi)
@_cozumlu
def mac_tahmini(g, v):
    """İki takım arasındaki maç için galibiyet/beraberlik/mağlubiyet olasılığı, gol beklentisi, olası skorlar."""

    from opponent_routes import predict_match

    ev, dep = kulup_coz(g.home, v), kulup_coz(g.away, v)
    if ev == dep:
        return {"ok": False, "reason": "same_team"}
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            adlar = {"home_name": _kulup_adi(cur, ev), "away_name": _kulup_adi(cur, dep)}
    finally:
        conn.close()
    return {**predict_match(home=ev, away=dep), **adlar}


# ---------------- izleme listesi ----------------

class BosGirdi(BaseModel):
    pass


def _sahip():
    sahip = KULLANICI.get()
    if sahip is None:                      # oturumsuz çağrı (betik/sınav): kimsenin listesine dokunmaz
        raise HTTPException(status_code=401, detail="Kullanıcı yok")
    return sahip


@arac("watchlist", BosGirdi)
def izleme_listesi(g):
    """İzleme listesindeki oyuncular ve uyarıları (sakatlık, sözleşme bitişi, değer değişimi)."""

    from watchlist_routes import liste

    return liste(_sahip())


class IzlemeGirdi(OyuncuGirdi):
    note: str | None = Field(None, max_length=500)


@arac("watchlist_add", IzlemeGirdi)
@_cozumlu
def izlemeye_ekle(g, v):
    """Oyuncuyu izleme listesine ekler (zaten varsa notu günceller)."""

    from watchlist_routes import ekle

    pid = oyuncu_coz(g.player, g.club, v)
    ekle(_sahip(), pid, g.note)
    return {"ok": True, "player": _kimlik(_profil(pid))}


@arac("watchlist_remove", OyuncuGirdi)
@_cozumlu
def izlemeden_cikar(g, v):
    """Oyuncuyu izleme listesinden çıkarır."""

    from watchlist_routes import cikar

    pid = oyuncu_coz(g.player, g.club, v)
    cikar(_sahip(), pid)
    return {"ok": True, "player": _kimlik(_profil(pid))}


# ---------------- taktik (8.4) ----------------

class TaktikGirdi(BaseModel):
    mode: Literal["opponent", "lineup", "card"]
    club: int | str | None = Field(None, description="Rakip; 'next' = kendi takımın sıradaki rakibi")
    own: int | None = Field(None, description="Kendi takımın (core kimliği)")
    topic: str | None = Field(None, description="Kategori: duran_top, baski, savunma, hucum, son_dakikalar")
    yon: Literal["savunma", "hucum"] | None = Field(None, description="Yalnız bu yöndeki kurallar (duran top)")
    formation: str | None = None
    query: str | None = Field(None, description="Normalleştirilmiş soru (bilgi kartı eşleştirmesi)")
    lang: Literal["tr", "en"] = "tr"


def _kart_konusu(kart, dil):
    return kart.anahtar["en"][0] if dil == "en" else kart.konu


def _kart_bul(formation, query, dil="tr"):
    from assistant.cozumle import normalize
    from taktik.kitap import kitap

    kartlar = [k for k in kitap().kartlar if formation in k.dizilis]
    soru = f" {normalize(query or '')} "
    puan = [(sum(f" {normalize(a)}" in soru for d in ("tr", "en") for a in k.anahtar[d]), k) for k in kartlar]
    en_iyi = max(puan, key=lambda p: p[0], default=(0, None))
    kart = en_iyi[1] if en_iyi[0] > 0 else None
    return ({"id": kart.id, "dizilis": kart.dizilis, "konu": kart.konu, "metin": kart.metin, "durum": kart.durum}
            if kart else None), [f"{formation}: {_kart_konusu(k, dil)}" for k in kartlar[:3]]


@arac("tactics", TaktikGirdi)
@_cozumlu
def taktik(g, v):
    """Taktik öneri: rakibe göre hazırlık (kural kitabı), kadroya göre diziliş ya da genel bilgi kartı."""

    from taktik import motor
    from taktik_routes import dizilis_onerisi

    if g.mode == "card":
        kart, digerleri = _kart_bul(g.formation, g.query, g.lang)
        return {"ok": True, "mode": "card", "kart": kart, "oneriler_kart": digerleri}

    rakip = None
    if g.club == "next":
        s = sonraki_mac(KulupGirdi(club=g.own))
        if not s.get("ok"):
            return s
        rakip = s["match"].get("opponent_club_id")
        if rakip is None:
            return {"ok": False, "reason": "no_data", "detail": "club_not_on_fotmob"}
    elif g.club is not None:
        rakip = kulup_coz(g.club, v)
    if rakip is not None and rakip == g.own:
        return {"ok": False, "reason": "same_team"}

    if g.mode == "lineup":
        r = dizilis_onerisi(g.own, rakip, g.lang)
        return {"ok": True, "mode": "lineup", "club": {"id": g.own}, "rakip": {"id": rakip} if rakip else None,
                "oneriler": r["oneriler"], "mevcut": r["mevcut"], "not": r["not"], "kurallar": r["kurallar"]}

    r = motor.oneriler(rakip, g.own, dil=g.lang, kategori=g.topic, yon=g.yon)
    return {"ok": True, "mode": "opponent", "yon": g.yon, "club": r["rakip"], "kisa_liste": r["kisa_liste"],
            "toplam": len(r["oneriler"]), "calismayan": len(r["calismayanlar"]), "neden": r.get("neden")}
