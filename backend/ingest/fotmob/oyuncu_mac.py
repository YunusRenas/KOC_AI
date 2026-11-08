"""FotMob maç sayfasındaki oyuncu başına istatistikler (content.playerStats) ve ısı haritası."""

import json
import re


# FotMob stat anahtarı → temel sütun adı
FOTMOB_ISTATISTIK = {
    "minutes_played": "minutes",
    "rating_title": "rating",
    "goals": "goals",
    "assists": "assists",
    "total_shots": "total_shots",
    "expected_goals": "xg",
    "expected_assists": "xa",
    "accurate_passes": "passes",
    "passes_into_final_third": "passes_final_third",
    "chances_created": "chances_created",
    "long_balls_accurate": "long_balls",
    "accurate_crosses": "crosses",
    "touches": "touches",
    "touches_opp_box": "touches_opp_box",
    "dribbles_succeeded": "dribbles",
    "dispossessed": "dispossessed",
    "matchstats.headers.tackles": "tackles",
    "interceptions": "interceptions",
    "clearances": "clearances",
    "shot_blocks": "blocks",
    "recoveries": "recoveries",
    "dribbled_past": "dribbled_past",
    "defensive_actions": "defensive_actions",
    "ground_duels_won": "ground_duels",
    "aerials_won": "aerial_duels",
    "duel_won": "duels_won",
    "duel_lost": "duels_lost",
    "fouls": "fouls",
    "was_fouled": "was_fouled",
    "saves": "saves",
    "saves_inside_box": "saves_inside_box",
    "goals_conceded": "goals_conceded",
    "goals_prevented": "goals_prevented",
    "expected_goals_on_target_faced": "xgot_faced",
    "keeper_diving_save": "diving_saves",
    "keeper_high_claim": "high_claims",
    "keeper_sweeper": "sweeper_actions",
    "punches": "punches",
    "player_throws": "throws",
}

# Başarılı/toplam şeklinde gelenler: <ad>_ok ve <ad>_total sütunlarına açılır
KESIRLI = frozenset({"passes", "long_balls", "crosses", "dribbles", "ground_duels", "aerial_duels"})

# Koşu verisi (yalnız bazı liglerde; ör. Premier Lig). Yalnız "value" okunur; sıfır kuralı ayrı (bkz. _fiziksel)
FIZIKSEL_ISTATISTIK = {
    "physical_metrics_distance_covered": "distance",
    "physical_metrics_running": "running_distance",
    "physical_metrics_sprinting": "sprint_distance",
    "physical_metrics_number_of_sprints": "sprints",
    "physical_metrics_topspeed": "top_speed",
}
FIZIKSEL = frozenset(FIZIKSEL_ISTATISTIK.values())
_FIZIKSEL_SIFIRLI = frozenset({"running_distance", "sprint_distance", "sprints"})

ISTATISTIK_SUTUNLARI = [
    s for ad in FOTMOB_ISTATISTIK.values()
    for s in ((f"{ad}_ok", f"{ad}_total") if ad in KESIRLI else (ad,))
] + list(FIZIKSEL_ISTATISTIK.values())

# Sıfır kuralı yalnız kalecilerin kendi arasında işler; saha oyuncusunda null kalır
_KALECILIK = frozenset({
    "saves", "saves_inside_box", "goals_conceded", "goals_prevented", "xgot_faced",
    "diving_saves", "high_claims", "sweeper_actions", "punches", "throws",
})

# Sıfır kuralının dışında: yoksa null kalır (puan/dakika için 0 yazmak yanıltıcı olur)
_SIFIRSIZ = frozenset({"rating", "minutes"})

_NOKTA = re.compile(r'<circle\s+cx="([-\d.]+)"\s+cy="([-\d.]+)"')


def _sayi(deger):
    try:
        return float(deger)
    except (TypeError, ValueError):
        return None


def _oyuncu_degerleri(oyuncu):
    """Oyuncunun FotMob stat gruplarından {temel ad: (değer, toplam)}; bilinmeyen anahtarlar atlanır."""

    degerler = {}

    for grup in oyuncu.get("stats") or []:
        for kalem in (grup.get("stats") or {}).values():
            anahtar = kalem.get("key")
            ad = FOTMOB_ISTATISTIK.get(anahtar) or FIZIKSEL_ISTATISTIK.get(anahtar)
            stat = kalem.get("stat") or {}

            if ad is not None:
                degerler[ad] = (_sayi(stat.get("value")), _sayi(stat.get("total")))

    return degerler


def _fiziksel(degerler):
    """Mesafe varsa FotMob'un yazmadığı sprint/koşu alanları 0, hız null; mesafe yoksa hepsi null.
    Genel "maçta görünen anahtar = 0" kuralı burada işlemez: oynamayan yedeğe 0 km yazılmasın."""

    mesafe_var = degerler.get("distance", (None, None))[0] is not None

    return {
        ad: degerler[ad][0] if ad in degerler else (0 if mesafe_var and ad in _FIZIKSEL_SIFIRLI else None)
        for ad in FIZIKSEL_ISTATISTIK.values()
    } if mesafe_var else dict.fromkeys(FIZIKSEL_ISTATISTIK.values())


def oyuncu_istatistikleri(content, match_id):
    """content.playerStats → oyuncu başına bir satır (istatistiksiz oyuncu atlanır).

    FotMob denemesi olmayan oyuncunun istatistiğini tümden gizler (ortası, şutu, xG'si
    yok). Bu yüzden maçta bir anahtar herhangi bir oyuncuda varsa eksik oyuncuya 0
    yazılır; hiçbirinde yoksa (xG'siz lig gibi) null kalır. Kalecilik sütunlarında kural
    yalnız kaleciler arasında işler. Puan ve dakika kuralın dışındadır.
    """

    oyuncular = [
        (o, _oyuncu_degerleri(o))
        for o in (content.get("playerStats") or {}).values()
        if o.get("stats")
    ]
    mactaki = {ad for _, d in oyuncular for ad in d}
    kaleci_mactaki = {ad for o, d in oyuncular if o.get("isGoalkeeper") for ad in d}
    satirlar = []

    for o, degerler in oyuncular:
        satir = {
            "match_id": match_id,
            "team_fotmob_id": o.get("teamId"),
            "player_fotmob_id": int(o["id"]),
            "opta_id": str(o["optaId"]) if o.get("optaId") else None,
            "name": o.get("name"),
            "is_goalkeeper": bool(o.get("isGoalkeeper")),
        }

        for ad in FOTMOB_ISTATISTIK.values():
            if ad in degerler:
                deger, toplam = degerler[ad]
            elif ad in _SIFIRSIZ:
                deger, toplam = None, None
            elif ad in _KALECILIK:
                sifir = satir["is_goalkeeper"] and ad in kaleci_mactaki
                deger, toplam = (0, 0) if sifir else (None, None)
            elif ad in mactaki:
                deger, toplam = 0, 0
            else:
                deger, toplam = None, None

            if ad in KESIRLI:
                satir[f"{ad}_ok"], satir[f"{ad}_total"] = deger, toplam
            else:
                satir[ad] = deger

        satir.update(_fiziksel(degerler))
        satirlar.append(satir)

    return satirlar


def parse_heatmap(metin, opta_esleme, match_id):
    """Isı haritası yanıtı → ([{match_id, player_fotmob_id, xs, ys}], eşleşmeyen Opta anahtarı sayısı).

    Yanıttaki oyuncu anahtarı "p<optaId>"; noktalar 105x68 saha koordinatında <circle cx cy>.
    """

    from ingest.fotmob.parsers import ParseError  # parsers bu modülü içe aktarır: yerel içe aktarma döngüyü kırar

    try:
        oyuncular = json.loads(metin)["players"]
        satirlar, eslesmeyen = [], 0

        for anahtar, svg in oyuncular.items():
            oyuncu_id = opta_esleme.get(anahtar[1:])

            if oyuncu_id is None:
                eslesmeyen += 1
                continue

            noktalar = _NOKTA.findall(svg)
            satirlar.append({
                "match_id": match_id,
                "player_fotmob_id": oyuncu_id,
                "xs": [float(x) for x, _ in noktalar],
                "ys": [float(y) for _, y in noktalar],
            })
    except (ValueError, KeyError, TypeError, AttributeError) as hata:
        raise ParseError(f"ısı haritası okunamadı: {hata}") from hata

    return satirlar, eslesmeyen
