"""Asistanın beyni: soru → varlıklar → niyet → araç → sonuç (+ sohbet bağlamı).

Sohbet bağlamı (istemci her soruda geri gönderir):
  {"player_id", "club_id", "my_club_id"}
  - "peki onun sakatlıkları?" → son konuşulan oyuncu
  - "rakip takım 75. dakikadan sonra kaç gol attı?" → son konuşulan kulüp (ya da sıradaki rakip)
  - "biz X'i yener miyiz?" → koçun kendi takımı (my_club_id)
Cevap metni bu modülde değil (cevap.py); burada sadece ne yapılacağına karar verilir.
"""

import re
import threading
from dataclasses import asdict, dataclass, field

from rapidfuzz import fuzz, process

from assistant.araclar import calistir
from assistant.cozumle import normalize
from assistant.cevap import ISTENEN_STAT, istenenler, sezona_dus
from assistant.konu import (donem_secimi, iki_takim_sorusu, kadro_ici_soru, kosu_sorusu, kosu_takim_sirasi, lider_olcutu, liste_limiti, liste_olcutu, oyuncu_konusu, oyuncu_olcum_konusu, saha_secimi, takim_konusu, takim_olcutleri,
                           takimda_oyuncu_soruluyor, xg_soruluyor)
from assistant.veri_uret import bilinen_kelimeler
from assistant.varliklar import _EKLER, KULUP_ETIKETI, OYUNCU_ETIKETI, SOZLUK, cikar, ek_soy, sozlukte


OYUNCU_NIYETLERI = {"player_profile", "player_stats", "player_injuries", "player_goals",
                    "similar_players", "watchlist_add", "watchlist_remove"}
KULUP_NIYETLERI = {"team_analysis", "next_match"}
# Niyet modeli sayısal soruyu bunlara da gönderebiliyor; ölçüm kelimesi ve varlık varsa kuralla düzeltilir.
# Karşılaştırma, oyuncu bulma, tahmin, taktik gibi başka iş soran niyetlere dokunulmaz.
OLCUME_DONEN_NIYETLER = {"out_of_scope", "player_stats", "player_profile", "player_goals", "player_injuries", "team_analysis"}
OYUNCU_OLCUM_ARACI = {"kart": "player_cards", "mevki": "player_positions", "transfer": "player_transfers",
                      "sakatlik": "player_injuries", "gol_baglam": "player_goals", "deger": "player_value_history"}
KENDI_TAKIM = re.compile(r"\bkadro(?:m|muz)\w*|\btakimim\w*|\bbizim\b|\bour (?:team|squad)\b|\bmy (?:team|squad)\b")
TAHMIN_ISTEGI = re.compile(r"\bihtimal\w*|\bolasilik\w*|\bkazan\w*|\btahmin\w*|\bchance\w*|\bprobab\w*|\bpredict\w*|\bwho will\b")
RAKIP_ANILDI = re.compile(r"\brakip\w*|\brakib\w*|\bopponent\w*|\bsiradaki\b|\bkarsi(?:miz|sin)\w*|\bnext (?:match|game)\b")
TAKIPSIZ_LIG_NIYETLERI = {"find_players", "team_analysis", "out_of_scope"}
# Bu parametreler listeyi anlamlı daraltır; yalnız mevki binlerce oyuncu döker
MEVKI_FILTRELERI = {"position", "sub_positions", "limit"}
# Koşu sıralama ölçütleri (oyuncu listesinde); koşu verisi olan ligler takim_kosu.KOSU_LIGLERI
KOSU_OLCUTLERI = {"physical_metrics_distance_covered", "physical_metrics_number_of_sprints", "physical_metrics_topspeed"}


def kosu_listesi(parametre):
    """Koşuya göre listede havuz yalnız koşu verisi olan ligler (bugün ENG1): oyuncu şu an orada oynamalı.
    Lig ya da bölge süzmesi bu ligleri dışlıyorsa None (liste verilmez). 12 aylık profile düşüş, ligi değiştiren
    oyuncunun eski Premier Lig koşusunu yeni liginin koşusu gibi gösterirdi."""
    from ingest.leagues import BY_KEY
    from takim_kosu import KOSU_LIGLERI

    if parametre.get("sort_stat") not in KOSU_OLCUTLERI:
        return parametre
    ligler, bolgeler = parametre.get("competitions"), parametre.get("regions")
    uygun = set(KOSU_LIGLERI)
    if ligler:
        uygun &= set(ligler)
    if bolgeler:
        uygun = {l for l in uygun if BY_KEY[l].region in bolgeler}
    if not uygun:
        return None
    return {**{k: v for k, v in parametre.items() if k != "regions"}, "competitions": sorted(uygun)}

_UCUZ = re.compile(r"\b(ucuz\w*|cheap\w*|daha az|uygun fiyat\w*|butce\w*|budget)\b")
_BIZ = re.compile(r"\b(biz|bizim|takimim\w*|takimimiz\w*|we|us|our)\b")

# Ad olmaya aday sayılmayan sık çekim kökleri (edilgen ve yeterlilik): "atılan", "yapılan", "alınabilecek"
SIK_KOKLER = {"atil", "yapil", "alin", "alinabil", "yapilabil", "saglayabil", "bulus", "sayi", "nokta", "uret", "gir",
              "faul", "foul", "kart", "card", "yarat", "rank", "by", "total", "aerial", "duel", "duels", "per", "minutes", "won",
              "gor", "sahib", "sahip", "record", "home", "away", "uzer", "uzeri", "ust", "ustu", "kartli"}
YAZIM_ESIK = 88             # "fizisel" → fiziksel (93); "kademe", "efor" sözlükteki hiçbir kelimeye bu kadar yakın değil

_tahminci, _kilit = None, threading.Lock()


def _bilinen(kelime):
    return (kelime in (OYUNCU_ETIKETI, KULUP_ETIKETI) or kelime in _EKLER or sozlukte(kelime)
            or any(k in bilinen_kelimeler() for k in ek_soy(kelime)))


def bilinmeyen_kelimeler(maske):
    """Ne soru sözlüğünde ne eğitim şablonlarında geçen kelimeler: bulunamayan ad adayı ("icardi")."""

    return [k for k in maske.split() if not _bilinen(k)]


def kapsanmayan_kelimeler(metin):
    """Dürüstlük notu için anlaşılmayan istek kelimeleri: sık çekimler ve yazım hataları ("fizisel") sayılmaz."""

    bilinen = bilinen_kelimeler() | SOZLUK
    return [k for k in bilinmeyen_kelimeler(metin)
            if not any(kok in SIK_KOKLER for kok in ek_soy(k))
            and not process.extractOne(k, bilinen, scorer=fuzz.ratio, score_cutoff=YAZIM_ESIK)]


def anlamsiz(v):
    """Ad, kulüp, filtre yok ve hiçbir kelime bilinmiyor ("asdfgh"). Niyet modeli her yazıya
    bir niyet uydurur; bu sorular "anlaşılmadı" sayılır."""

    if v.players or v.clubs or v.problems or v.filters:
        return False
    return len(bilinmeyen_kelimeler(v.masked)) == len(v.masked.split())


def tahminci():
    """Niyet modeli bir kez yüklenir (DL modeli birkaç saniye sürer)."""

    global _tahminci
    with _kilit:
        if _tahminci is None:
            from assistant.niyet import NiyetTahmincisi

            _tahminci = NiyetTahmincisi()
    return _tahminci


@dataclass
class Cevap:
    intent: str | None
    confidence: float
    status: str                      # ok, unclear, need_entity, ambiguous, no_data, tool_error
    tool: str | None = None
    params: dict = field(default_factory=dict)
    result: dict | None = None
    alternatives: list = field(default_factory=list)       # [(niyet, olasılık)]
    entities: dict = field(default_factory=dict)
    missing: str | None = None       # need_entity: "player" | "club" | "two_players" | "two_clubs"
    context: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


def _belirsiz_oyuncu(v):
    return any(p.get("entity") == "player" and p.get("reason") == "ambiguous" for p in v.problems)


def _oyuncu_listesi(v, baglam):
    ids = [p["id"] for p in v.players]
    if _belirsiz_oyuncu(v):                           # soruda ad var ama belirsiz: bağlama düşme, seçenek sorulsun
        return ids
    if not ids and baglam.get("player_ids"):          # Karşılaştırma sayfasının etiketi: iki oyuncu
        ids = list(baglam["player_ids"])
    elif not ids and baglam.get("player_id"):
        ids = [baglam["player_id"]]
    return ids


def _kulup_listesi(v, baglam):
    ids = [c["id"] for c in v.clubs]
    if not ids and baglam.get("club_id"):
        ids = [baglam["club_id"]]
    return ids


def _taktik_karari(v, norm, baglam):
    """Taktik sorusu: bilgi kartı (diziliş + konu, kulüp yok), kadroya göre diziliş ya da rakibe göre hazırlık."""

    benim = baglam.get("my_club_id")
    rakip = v.clubs[0]["id"] if v.clubs else baglam.get("club_id")
    if rakip == benim:                            # bağlamdaki kulüp kendi takımımız: rakip değil
        rakip = None
    if v.lineup_request:                          # "elimdeki kadroyla 4-3-3 mü?" kart değil, kadroya göre diziliş
        if not benim:
            return None, "own_team"
        return "tactics", {"mode": "lineup", "own": benim, "club": rakip}
    if v.formation_text and not v.clubs:          # "4-2-3-1'de stoper ikilisi": bağlamdaki kulüp kullanılmaz
        return "tactics", {"mode": "card", "formation": v.formation_text, "topic": v.tactic_topic, "query": norm}

    if rakip is None:
        if not benim:
            return None, "club"
        rakip = "next"                            # sıradaki rakip (fikstürden)
    parametre = {"mode": "opponent", "club": rakip, "own": benim, "topic": v.tactic_topic}
    if v.duran_top_savunma:
        parametre["yon"] = "savunma"
    return "tactics", parametre


def _takim_olcumu(v, norm, kulup):
    """Sayısal takım sorusu → ("team_metrics", parametreler); ölçüm sorusu değilse None."""

    if takimda_oyuncu_soruluyor(norm):              # "en çok şut atan oyuncusu": takım toplamı cevap değil
        return None
    olcutler = takim_olcutleri(norm)
    # "hangi kanattan hücum ediyor": asıl soru kanat; hücum/savunma kelimesi tek başına ölçüm değil
    if takim_konusu(norm) and set(olcutler) <= {"attack", "defense"}:
        olcutler = []
    donem, saha = donem_secimi(norm), saha_secimi(norm)
    if xg_soruluyor(norm) and (donem or saha):      # dönem ya da saha yoksa genel takım cevabı xG'yi zaten veriyor
        olcutler = olcutler + ["xg"]
    if not olcutler:
        # "geçen sezon nasıldı", "deplasmanda kaç gol attı": varsayılan ölçüt kayıt. Başka bir konu sorulduysa dokunma.
        if (donem is None and saha not in ("home", "away")) or v.minute_from is not None \
                or set(v.aspects) - {"home_away", "form"} or takim_konusu(norm):
            return None
        olcutler = ["record"]

    p = {"club": kulup, "metrics": olcutler}
    if v.last_n:
        p["last"] = v.last_n
    elif donem:
        p["season"] = donem
    elif "rank" in olcutler:                        # sıra sezona göre anlamlı
        p["season"] = "current"
    if saha:
        p["venue"] = saha
    return "team_metrics", p


def karar(niyet, v, norm, baglam):
    """Niyet + varlıklar → (araç, parametreler) ya da (None, eksik varlık)."""

    oyuncular, kulupler = _oyuncu_listesi(v, baglam), _kulup_listesi(v, baglam)

    # İki takım: geçmiş maçlar ya da karşılaştırma tahmin değildir
    if len(v.clubs) >= 2 and niyet in {"predict_match", "team_analysis", "out_of_scope", "compare_players"}:
        tur = iki_takim_sorusu(norm)
        a, b = v.clubs[0]["id"], v.clubs[1]["id"]
        if tur == "h2h":
            return "team_h2h", {"club_a": a, "club_b": b, "last": v.last_n or 5}
        if tur == "compare":
            return "team_compare", {"club_a": a, "club_b": b}

    # "Sıradaki maçı kazanma ihtimalimiz": kendi maçımız; next_match cevabı tahmini de ekler
    if niyet == "predict_match" and len(v.clubs) < 2 and baglam.get("my_club_id") and re.search(r"\bsonraki\b|\bsiradaki\b|\bnext\b", norm):
        return "next_match", {"club": baglam["my_club_id"]}

    # "En çok koşan takım": takım adı yok, lig sıralaması (koşu verisi yalnız Premier Lig'de)
    if niyet in {"team_analysis", "out_of_scope", "find_players"} and not v.clubs and not v.players and kosu_takim_sirasi(norm):
        return "team_running", {"league": (v.filters.get("competitions") or [None])[0]}

    # "Fenerbahçe'nin en çok gol atan oyuncusu"
    if niyet in OLCUME_DONEN_NIYETLER | {"find_players"} and not v.players and takimda_oyuncu_soruluyor(norm) and (m := lider_olcutu(norm)):
        kulup = (v.clubs[0]["id"] if v.clubs else baglam.get("my_club_id") if KENDI_TAKIM.search(norm)
                 else baglam.get("club_id") if niyet == "team_analysis" else None)
        if kulup:
            return "team_leaders", {"club": kulup, "metric": m}

    if niyet in OLCUME_DONEN_NIYETLER:
        # Soruda yalnız takım varsa önceki sohbetteki oyuncuya gidilmez
        if (konu := oyuncu_olcum_konusu(norm)) and oyuncular and not (v.clubs and not v.players):
            p = {"player": oyuncular[0]}
            if konu == "gol_baglam" and donem_secimi(norm) == "current":
                p["current_season"] = True
            return OYUNCU_OLCUM_ARACI[konu], p
        # Kullanıcı adını yazdıysa: niyet oyuncu ya da kapsam dışı olsa da takım sayısı soruluyor
        if niyet != "team_analysis" and v.clubs and not v.players and takim_olcutleri(norm):
            if olcum := _takim_olcumu(v, norm, v.clubs[0]["id"]):
                return olcum

    if niyet in OYUNCU_NIYETLERI:
        if not oyuncular:
            return None, "player"
        p = {"player": oyuncular[0]}
        if niyet == "similar_players":
            p |= {"max_value": v.filters.get("max_value"), "cheaper": bool(_UCUZ.search(norm))}
        if niyet == "player_goals" and v.last_n:
            p["days"] = max(30, v.last_n * 7)
        if niyet in ("player_stats", "player_profile") and kosu_sorusu(norm):     # km, sprint, en yüksek hız
            return "player_match_profile", {**p, "topic": "kosu"}
        if niyet == "player_stats" and (konu := oyuncu_konusu(norm)):
            if konu == "gol_yememe":
                return "player_clean_sheets", p
            if konu == "yedek":
                if m := re.search(r"\b(?:son|last) (\d{1,2}) (?:dakika|dk|minute)", norm):
                    p["son_dakika"] = int(m.group(1))
                return "player_bench", p
            return "player_match_profile", {**p, "topic": konu}      # son maçlar / yüzdelik / sahada nerede
        return niyet, p                  # bu niyetlerde araç adı niyetle aynı

    if niyet == "compare_players":
        ids = [p["id"] for p in v.players]
        if not ids and baglam.get("player_ids") and not _belirsiz_oyuncu(v):
            ids = list(baglam["player_ids"])
        if len(ids) == 1 and baglam.get("player_id") and not _belirsiz_oyuncu(v) and baglam["player_id"] != ids[0]:
            ids = [baglam["player_id"], ids[0]]
        if len(ids) < 2:
            return None, "two_players"
        return "compare_players", {"players": ids[:4]}

    if niyet == "find_players" and kadro_ici_soru(norm):      # dünyadan oyuncu değil, kendi kadromuzdan seçim
        benim = baglam.get("my_club_id")
        return ("tactics", {"mode": "lineup", "own": benim, "club": None}) if benim else (None, "own_team")

    if niyet == "find_players":
        izinli = {"position", "sub_positions", "age_min", "age_max", "max_value", "competitions", "regions",
                  "foot", "contract_until_max", "min_height_cm"}
        p = {k: v.filters[k] for k in izinli if k in v.filters}
        if olcut := liste_olcutu(norm):
            p |= olcut
        if limit := liste_limiti(norm):
            p["limit"] = limit
        return "find_players", p

    if niyet in KULUP_NIYETLERI:
        if not kulupler:
            # "sıradaki rakibimiz kim" → koçun kendi takımı
            if niyet == "next_match" and baglam.get("my_club_id"):
                return "next_match", {"club": baglam["my_club_id"]}
            return None, "club"
        if niyet == "next_match":
            return "next_match", {"club": kulupler[0]}
        if olcum := _takim_olcumu(v, norm, kulupler[0]):
            return olcum
        if konu := takim_konusu(norm):                              # kanat / blok / oyun kurucu / zayıf halka
            return "opponent_play", {"club": kulupler[0], "last": v.last_n or 10, "topic": konu}
        return "team_analysis", {"club": kulupler[0], "last": v.last_n or 10}

    if niyet == "predict_match":
        ids = [c["id"] for c in v.clubs]
        if len(ids) == 1 and baglam.get("my_club_id") and _BIZ.search(norm):
            ids = [baglam["my_club_id"], ids[0]]
        if len(ids) < 2:
            return None, "two_clubs"
        return "predict_match", {"home": ids[0], "away": ids[1]}

    if niyet == "watchlist_show":
        return "watchlist", {}

    if niyet == "tactical_advice":
        # Yalnız oyuncu soruluyorsa ("Uğurcan'ın zayıf noktaları") sıradaki rakibin önerilerine gidilmez:
        # oyuncuya özel kural yok, liginde kaçıncı olduğu gösterilir
        if v.players and not (v.clubs or v.formation_text or v.lineup_request):
            return "player_match_profile", {"player": v.players[0]["id"], "topic": "yuzdelik"}
        return _taktik_karari(v, norm, baglam)

    return None, None                 # greeting_help, out_of_scope: araç yok


def _secimi_uygula(v, secimler):
    """Kullanıcı belirsiz bir ad için adaylardan birini seçtiyse ({"irfancan": 3986}) onu kullan."""

    for sorun in list(v.problems):
        pid = secimler.get(sorun["query"])
        aday = next((a for a in sorun.get("candidates", []) if a["id"] == pid), None)
        if aday:
            v.problems.remove(sorun)
            v.players.append({**aday, "query": sorun["query"], "assumed": False})


def sor(metin, baglam=None):
    baglam = dict(baglam or {})
    v = cikar(metin)
    _secimi_uygula(v, baglam.pop("resolve", None) or {})
    model = tahminci()
    tahmin = model.tahmin(v.masked, k=3)
    niyet, guven = tahmin[0]

    varliklar = {"players": v.players, "clubs": v.clubs, "problems": v.problems, "filters": v.filters,
                 "aspects": v.aspects, "last_n": v.last_n, "minute_from": v.minute_from,
                 "unknown_words": bilinmeyen_kelimeler(v.masked), "coaches": v.coaches,
                 "uncovered_words": kapsanmayan_kelimeler(v.kalan), "untracked_league": v.takipsiz_lig}
    # Kullanıcıya özgün yazımıyla gösterilir ("dusuk" değil "düşük")
    yazim = {normalize(t): t for t in re.findall(r"[^\W\d_]+", metin or "")}
    varliklar["uncovered_display"] = [yazim.get(k, k) for k in varliklar["uncovered_words"]]
    cevap = Cevap(niyet, round(guven, 3), "ok", alternatives=[(n, round(p, 3)) for n, p in tahmin[1:]],
                  entities=varliklar, context=baglam)

    if v.coaches and not (v.players or v.clubs):        # hoca analizi aracı yok; takımı da söylenmemiş
        cevap.intent, cevap.confidence = "out_of_scope", 1.0
        return cevap

    # Takip etmediğimiz lig soruluyor: başka liglerden liste vermek yanıltır
    if (v.takipsiz_lig and niyet in TAKIPSIZ_LIG_NIYETLERI and not (v.players or v.clubs)
            and not (v.filters.get("competitions") or v.filters.get("regions"))):
        cevap.status = "untracked_league"
        return cevap

    if guven < model.esik or anlamsiz(v):
        cevap.status = "unclear"
        return cevap

    # Hiç filtre yok ve anlaşılmayan istek var: rastgele oyuncu listesi cevap değil
    if niyet == "find_players" and not v.filters and varliklar["uncovered_words"]:
        cevap.intent = "out_of_scope"
        return cevap

    norm = v.masked.lower()
    # "Rakip takım ..." ve açık kulüp yok: rakip, kendi takımımızın sıradaki rakibidir
    if (niyet == "team_analysis" and not v.clubs and not baglam.get("club_id") and baglam.get("my_club_id")
            and RAKIP_ANILDI.search(norm)):
        sonraki = calistir("next_match", {"club": baglam["my_club_id"]})
        if sonraki.get("ok") and (sonraki.get("match") or {}).get("opponent_club_id"):
            baglam = {**baglam, "club_id": sonraki["match"]["opponent_club_id"]}

    arac, parametre = karar(niyet, v, norm, baglam)

    # Kapsam dışı sanılan oyuncu sorusu ("Icardi'nin kaç faulü var"): sorun, ad bulunamaması
    if (arac is None and parametre is None and niyet == "out_of_scope" and not v.clubs and not v.players and not KENDI_TAKIM.search(norm)
            and 0 < len(varliklar["uncovered_words"]) <= 2 and (istenenler(norm, ISTENEN_STAT) or oyuncu_olcum_konusu(norm))):
        cevap.intent, cevap.status, cevap.missing = "player_stats", "need_entity", "player"
        return cevap

    if arac is None:
        if parametre:                                        # eksik varlık
            belirsiz = [p for p in v.problems if p["reason"] == "ambiguous"]
            cevap.status = "ambiguous" if belirsiz and parametre in ("player", "two_players") else "need_entity"
            cevap.missing = parametre
        return cevap

    if niyet == "out_of_scope":                          # model yanılmış: kural ölçüm aracı buldu
        cevap.intent = "team_analysis" if arac == "team_metrics" else "player_stats"
    if niyet == "find_players" and arac == "tactics":
        cevap.intent = "tactical_advice"
    # Rakip sorulmadı, konu da belli değil, soruda karşılanamayan senaryo var: sıradaki rakibin önerileri ilgisiz kalır
    if (arac == "tactics" and parametre.get("club") == "next" and not v.tactic_topic and varliklar["uncovered_words"]
            and not RAKIP_ANILDI.search(v.masked.lower())):
        cevap.status = "no_rule"
        return cevap
    # Yalnız mevkiye göre binlerce oyuncu, karşılanamayan isteğin cevabı değil
    if arac == "find_players" and not set(parametre) - MEVKI_FILTRELERI \
            and (varliklar["uncovered_words"] or istenenler(v.masked.lower(), ISTENEN_STAT)):
        cevap.status = "list_refused"
        return cevap
    if arac == "find_players":
        if (yeni := kosu_listesi(parametre)) is None:
            cevap.tool, cevap.params = arac, parametre
            cevap.result = {"ok": False, "reason": "no_data", "detail": "no_running_data"}
            cevap.status = "no_data"
            return cevap
        parametre = yeni
    if arac == "tactics":
        parametre = {**parametre, "lang": baglam.get("lang", "tr")}      # öneri metinleri motorda doldurulur
    cevap.tool, cevap.params = arac, parametre
    cevap.result = calistir(arac, parametre)
    if (arac == "player_match_profile" and parametre.get("topic") == "yuzdelik" and cevap.result.get("ok")
            and sezona_dus(cevap.result, v.masked.lower())):
        arac, parametre = "player_stats", {"player": parametre["player"]}
        cevap.tool, cevap.params = arac, parametre
        cevap.result = calistir(arac, parametre)

    if not cevap.result.get("ok", False):
        cevap.status = cevap.result.get("reason", "tool_error")
    else:
        # Bağlamı güncelle: takip soruları için son oyuncu / kulüp
        if "player" in parametre and isinstance(parametre["player"], int):
            cevap.context["player_id"] = parametre["player"]
        elif arac == "compare_players":
            cevap.context["player_id"] = parametre["players"][-1]
        if "club" in parametre and isinstance(parametre["club"], int):
            cevap.context["club_id"] = parametre["club"]
        if arac == "tactics" and parametre.get("mode") == "opponent" and (k := cevap.result.get("club")):
            cevap.context["club_id"] = k["id"]                        # "sıradaki rakip" çözüldüyse o kulüp
        if arac == "team_analysis":
            # Genel takım sorusu: kısa oyun yapısı özeti de (diziliş, kanat, blok, oyun kurucu)
            cevap.result["play"] = calistir("opponent_play", {"club": parametre["club"], "last": parametre["last"]})
            if "box_touches" in v.aspects:
                cevap.result["box_touches"] = calistir("team_box_touches", {"club": parametre["club"], "last": parametre["last"]})
        if arac == "next_match" and (m := cevap.result.get("match")) and m.get("opponent_club_id"):
            cevap.context["club_id"] = m["opponent_club_id"]       # "rakip takım" artık sıradaki rakip
            if TAHMIN_ISTEGI.search(norm):                          # "kazanma ihtimalimiz"
                biz, rakip = parametre["club"], m["opponent_club_id"]
                ev, dep = (biz, rakip) if m.get("is_home") else (rakip, biz)
                cevap.result["prediction"] = calistir("predict_match", {"home": ev, "away": dep})
            # "sıradaki rakibin dizilişi, hocası, kilit oyuncuları": rakibin analizi de eklenir
            cevap.result["opponent_analysis"] = calistir("team_analysis", {"club": m["opponent_club_id"], "last": 10})
    return cevap
