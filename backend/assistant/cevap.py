"""Araç sonuçlarını iki dilli (TR/EN) cevaplara çevirir. Sayılar yalnızca araç sonucundan gelir.

Dönen yapı (arayüz paneli bunu çizer):
  {"text": "...", "items": [{"label", "detail", "link"}], "link": "/sayfa", "choices": [...],
   "suggestions": ["örnek soru", ...]}
"""

import re
from datetime import date, timedelta

from assistant.konu import HIZ, KOSU, SPRINT, takim_olcutleri, takimda_oyuncu_soruluyor
from ingest.leagues import BY_KEY


# ---------------- Türkçe ekler ----------------
# Özel adlara kesme işaretiyle eklenen ekler ünlü uyumuna göre: Fenerbahçe'de, Galatasaray'da,
# Ajax'ta, Salah'ın, Asensio'nun, Icardi'ye. Sayılar okunuşlarına göre: %40'ı, %50'si.

_KALIN, _INCE = set("aıouâû"), set("eiöüéèêîô")
_SERT = set("fstkçşhpx")                                # x = "ks": Ajax'ta
_IKILI = {"a": "a", "ı": "a", "o": "a", "u": "a", "â": "a", "û": "a"}       # kalın → a, ince → e
_DORTLU = {"a": "ı", "ı": "ı", "â": "ı", "o": "u", "u": "u", "û": "u", "ö": "ü", "ü": "ü",
           "e": "i", "i": "i", "é": "i", "è": "i", "ê": "i", "î": "i", "ô": "u"}

_BIRLER = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ONLAR = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def _okunus(ad):
    """Ekin uyacağı son kelime: sayılar okunuşuna çevrilir ("40" → "kırk")."""

    ad = str(ad).strip().rstrip(".")
    if ad.isdigit():
        n = int(ad)
        if n == 0:
            return "sıfır"
        if n % 10:
            return _BIRLER[n % 10]
        if n % 100:
            return _ONLAR[n % 100 // 10]
        return "yüz" if n % 1000 else "bin"
    return ad.replace("I", "ı").replace("İ", "i").lower()


def _say(n, tekil, cogul=None):
    """İngilizce adet: "1 game", "3 games", "2 penalties"."""

    return f"{'?' if n is None else n} {tekil if n == 1 else cogul or tekil + 's'}"


def ek(ad, tur):
    """tur: "de" (bulunma), "den" (ayrılma), "in" (ilgi), "e" (yönelme), "si" (iyelik: golün %40'ı)."""

    soz = _okunus(ad)
    unluler = [h for h in soz if h in _KALIN | _INCE]
    son_unlu = unluler[-1] if unluler else "e"              # "PSV" gibi kısaltmalar: ince say
    son_harf = next((h for h in reversed(soz) if h.isalpha()), "e")
    unluyle_biter = son_harf in _KALIN | _INCE
    iki, dort = _IKILI.get(son_unlu, "e"), _DORTLU.get(son_unlu, "i")

    if tur == "de":
        govde = ("t" if son_harf in _SERT else "d") + iki
    elif tur == "den":
        govde = ("t" if son_harf in _SERT else "d") + iki + "n"
    elif tur == "in":
        govde = ("n" if unluyle_biter else "") + dort + "n"
    elif tur == "e":
        govde = ("y" if unluyle_biter else "") + iki
    elif tur == "si":
        govde = ("s" if unluyle_biter else "") + dort
    else:
        raise ValueError(tur)
    return f"{ad}'{govde}"


# ---------------- biçimlendirme ----------------

AYLAR = {"tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"],
         "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}


def euro(deger, dil):
    if deger is None:
        return "—"
    deger = float(deger)
    if dil == "en":
        return f"€{deger / 1e6:.1f}m" if deger >= 1e6 else f"€{deger / 1e3:.0f}k" if deger >= 1e3 else f"€{deger:.0f}"
    if deger >= 1e6:
        return f"{deger / 1e6:.1f}".replace(".", ",") + " mn €"
    return f"{deger / 1e3:.0f} bin €" if deger >= 1e3 else f"{deger:.0f} €"


def yuzde(oran, dil):
    if oran is None:
        return "—"
    p = round(float(oran) * 100)
    return f"{p}%" if dil == "en" else f"%{p}"


def olasilik(oran, dil):
    """Model olasılığı: %99 ve üstü "%99+" (model hiçbir zaman kesin değildir)."""
    if oran is not None and float(oran) >= 0.99:
        return "99%+" if dil == "en" else "%99+"
    return yuzde(oran, dil)


def tarih(iso, dil):
    if not iso:
        return "—"
    d = date.fromisoformat(str(iso)[:10])
    return f"{d.day} {AYLAR[dil][d.month - 1]} {d.year}"


def ondalik(x, dil, basamak=2):
    if x is None:
        return "—"
    metin = f"{float(x):.{basamak}f}"
    return metin.replace(".", ",") if dil == "tr" else metin


# ---------------- sözlükler ----------------

POZISYON = {
    "tr": {"Goalkeeper": "kaleci", "Defender": "defans", "Midfield": "orta saha", "Attack": "hücum",
           "Centre-Back": "stoper", "Left-Back": "sol bek", "Right-Back": "sağ bek", "Defensive Midfield": "ön libero",
           "Central Midfield": "merkez orta saha", "Attacking Midfield": "on numara", "Left Midfield": "sol orta saha",
           "Right Midfield": "sağ orta saha", "Left Winger": "sol kanat", "Right Winger": "sağ kanat",
           "Centre-Forward": "santrfor", "Second Striker": "ikinci forvet"},
    "en": {"Goalkeeper": "goalkeeper", "Defender": "defender", "Midfield": "midfielder", "Attack": "forward",
           "Centre-Back": "centre-back", "Left-Back": "left-back", "Right-Back": "right-back",
           "Defensive Midfield": "defensive midfielder", "Central Midfield": "central midfielder",
           "Attacking Midfield": "attacking midfielder", "Left Midfield": "left midfielder",
           "Right Midfield": "right midfielder", "Left Winger": "left winger", "Right Winger": "right winger",
           "Centre-Forward": "centre-forward", "Second Striker": "second striker"},
}

STAT = {
    "tr": {"goals": "gol", "assists": "asist", "expected_goals": "beklenen gol (xG)", "non_penalty_xg": "penaltısız xG",
           "expected_assists": "beklenen asist (xA)", "shots": "şut", "chances_created": "gol şansı yaratma",
           "dribbles_succeeded": "başarılı çalım", "touches_opp_box": "rakip ceza sahasında topla buluşma",
           "successful_passes": "isabetli pas", "successful_passes_accuracy": "pas isabeti",
           "line_breaking_passes": "hatlar arası (hat kıran) pas", "long_balls_accurate": "isabetli uzun top",
           "recoveries": "top kazanma", "interceptions": "pas arası", "matchstats.headers.tackles": "top çalma",
           "clearances": "uzaklaştırma", "blocked_shots": "engellenen şut", "duel_won_percent": "ikili mücadele başarısı",
           "aerials_won_percent": "hava topu başarısı", "dribbled_past": "çalımla geçilme", "saves": "kurtarış",
           "save_percentage": "kurtarış yüzdesi", "goals_prevented": "önlenen gol", "rating": "reyting",
           "poss_won_att_3rd_team_title": "hücum bölgesinde top kazanma", "crosses_succeeeded": "isabetli orta", "fouls": "faul",
           "physical_metrics_distance_covered": "koşu mesafesi", "physical_metrics_number_of_sprints": "sprint sayısı",
           "physical_metrics_topspeed": "en yüksek hız"},
    "en": {"goals": "goals", "assists": "assists", "expected_goals": "expected goals (xG)", "non_penalty_xg": "non-penalty xG",
           "expected_assists": "expected assists (xA)", "shots": "shots", "chances_created": "chances created",
           "dribbles_succeeded": "successful dribbles", "touches_opp_box": "touches in the box",
           "successful_passes": "accurate passes", "successful_passes_accuracy": "pass accuracy",
           "line_breaking_passes": "line-breaking passes", "long_balls_accurate": "accurate long balls",
           "recoveries": "recoveries", "interceptions": "interceptions", "matchstats.headers.tackles": "tackles",
           "clearances": "clearances", "blocked_shots": "blocked shots", "duel_won_percent": "duels won",
           "aerials_won_percent": "aerials won", "dribbled_past": "dribbled past", "saves": "saves",
           "save_percentage": "save percentage", "goals_prevented": "goals prevented", "rating": "rating",
           "poss_won_att_3rd_team_title": "possession won in final third", "crosses_succeeeded": "accurate crosses", "fouls": "fouls",
           "physical_metrics_distance_covered": "distance covered", "physical_metrics_number_of_sprints": "sprints",
           "physical_metrics_topspeed": "top speed"},
}

KOSU_YOK = {"tr": "Koşu verisi yalnız Premier Lig maçlarında var.",
            "en": "Running data is only available for Premier League matches."}
_MESAFE = {"physical_metrics_distance_covered", "distance", "running_distance", "sprint_distance"}
_HIZ_ANAHTARI = {"physical_metrics_topspeed", "top_speed"}
_SPRINT_ANAHTARI = {"physical_metrics_number_of_sprints", "sprints"}


def fiziksel_metin(k, deger, dil):
    """Koşu istatistiğinin metni (metre → km, hız km/sa); koşu istatistiği değilse None."""
    if deger is None or k not in _MESAFE | _HIZ_ANAHTARI | _SPRINT_ANAHTARI:
        return None
    if k in _HIZ_ANAHTARI:
        return f"{ondalik(deger, dil, 1)} {'km/sa' if dil == 'tr' else 'km/h'}"
    if k in _SPRINT_ANAHTARI:
        return ondalik(deger, dil, 1)
    return f"{ondalik(deger / 1000, dil, 1)} km"


# Soruda geçen kelime → gösterilecek istatistikler ("hatlar arası pas", "pas analizi", "dikine")
# Özel kalıplar genelden önce: "hatlar arası pas"ın "pas"ı ayrıca 6 satırlık pas analizini getirmesin (istenenler)
ISTENEN_STAT = [
    (HIZ, ["physical_metrics_topspeed"]), (SPRINT, ["physical_metrics_number_of_sprints"]),
    (KOSU, ["physical_metrics_distance_covered"]),
    (r"hatlar ar\w*( pas\w*)?|hat kiran( pas\w*)?|line break\w*( pass\w*)?|delici( pas\w*)?", ["line_breaking_passes"]),
    (r"pas isabet\w*|pass acc\w*", ["successful_passes_accuracy"]),
    (r"kilit pas\w*|(?:gol )?sansi? yarat\w*|chance\w*", ["chances_created"]),
    (r"\bxa\b|\bxga\b|beklenen asist\w*|expected assist\w*", ["expected_assists"]),
    (r"ceza saha\w*(?: \w+){0,2} (?:bulus|dokun)\w*|touch\w* in the (?:opposition )?box|box touch\w*", ["touches_opp_box"]),
    (r"dikine|verimli", ["line_breaking_passes", "chances_created", "successful_passes_accuracy"]),
    (r"\bpas aras\w*|\bintercept\w*", ["interceptions"]),
    (r"pas analiz|pas\w* |passing", ["successful_passes", "successful_passes_accuracy", "line_breaking_passes",
                                   "long_balls_accurate", "chances_created", "expected_assists"]),
    (r"\bxg\b|beklenen gol", ["expected_goals", "non_penalty_xg"]),
    (r"uzun (?:top|pas|degaj)\w*|\bdegaj\w*|long ball\w*", ["long_balls_accurate"]),
    (r"\bsut|shot", ["shots", "expected_goals"]),
    (r"\btop (?:cal|kap)\w*|\btackle\w*", ["matchstats.headers.tackles"]),
    (r"\bfaul\w*|\bfouls?\b", ["fouls"]),
    (r"\bkurtaris\w*|\bsaves?\b", ["saves", "save_percentage"]),
    (r"\buzaklastirma\w*|\bclearance\w*", ["clearances"]),
    (r"\borta (?:yap|at)\w*|\bcross\w*", ["crosses_succeeeded"]),
    (r"\breyting\w*|\brating\w*", ["rating"]),
    (r"hava topu|aerial(?: duel\w*)?", ["aerials_won_percent"]),
    (r"ikili|duel", ["duel_won_percent"]),
    (r"top kazan|recover", ["recoveries"]),
    (r"calim|dribbl", ["dribbles_succeeded"]),
    (r"\basist\w*|\bassists?\b", ["assists"]),
    (r"\bgol\w*|\bgoals?\b", ["goals"]),
]

NIYET_ADI = {
    "tr": {"player_profile": "oyuncu bilgisi", "player_stats": "oyuncu istatistikleri", "player_injuries": "sakatlık geçmişi",
           "player_goals": "gol dökümü", "compare_players": "oyuncu karşılaştırma", "find_players": "oyuncu bulma",
           "similar_players": "benzer oyuncu", "team_analysis": "takım analizi", "next_match": "sıradaki maç",
           "predict_match": "maç tahmini", "watchlist_show": "izleme listesi", "watchlist_add": "izleme listesine ekleme",
           "watchlist_remove": "izleme listesinden çıkarma", "tactical_advice": "taktik öneri",
           "greeting_help": "yardım", "out_of_scope": "kapsam dışı"},
    "en": {"player_profile": "player info", "player_stats": "player stats", "player_injuries": "injury history",
           "player_goals": "goal breakdown", "compare_players": "player comparison", "find_players": "player search",
           "similar_players": "similar players", "team_analysis": "team analysis", "next_match": "next match",
           "predict_match": "match prediction", "watchlist_show": "watchlist", "watchlist_add": "add to watchlist",
           "watchlist_remove": "remove from watchlist", "tactical_advice": "tactical advice",
           "greeting_help": "help", "out_of_scope": "out of scope"},
}

ORNEKLER = {
    "tr": ["Osimhen kaç yaşında?", "Trabzonspor nasıl oynuyor?", "Salah'ın gollerinin kaçı penaltısız?",
           "23 yaş altı 5 milyona kadar sol bek bul", "Fenerbahçe Trabzonspor maçını kim kazanır?",
           "Kerem Aktürkoğlu ile Asensio'yu karşılaştır", "İzleme listemi göster"],
    "en": ["How old is Osimhen?", "How does Trabzonspor play?", "How many of Salah's goals were penalties?",
           "Find an under-23 left back up to €5m", "Who will win Fenerbahçe vs Trabzonspor?",
           "Compare Kerem Aktürkoğlu and Asensio", "Show my watchlist"],
}


# Sakatlık bölgesi / türü: arayüzdeki çevirilerle aynı (frontend/src/i18n/{tr,en}.js)
BOLGE = {
    "tr": {"achilles": "Aşil tendonu", "hamstring": "Arka adale", "groin": "Kasık", "knee": "Diz",
           "ankle": "Ayak bileği", "calf": "Baldır", "thigh": "Uyluk", "foot": "Ayak", "hip": "Kalça",
           "back": "Sırt", "shoulder": "Omuz", "head": "Baş", "arm": "Kol / el", "abdomen": "Karın",
           "chest": "Göğüs", "leg": "Bacak"},
    "en": {"achilles": "Achilles", "hamstring": "Hamstring", "groin": "Groin", "knee": "Knee", "ankle": "Ankle",
           "calf": "Calf", "thigh": "Thigh", "foot": "Foot", "hip": "Hip", "back": "Back", "shoulder": "Shoulder",
           "head": "Head", "arm": "Arm / hand", "abdomen": "Abdomen", "chest": "Chest", "leg": "Leg"},
}
SAKATLIK_TURU = {
    "tr": {"muscle": "kas", "ligament": "bağ / eklem", "bone": "kemik", "tendon": "tendon", "impact": "darbe",
           "surgery": "ameliyat", "load": "yorgunluk / yük"},
    "en": {"muscle": "muscle", "ligament": "ligament / joint", "bone": "bone", "tendon": "tendon",
           "impact": "impact", "surgery": "surgery", "load": "fatigue / load"},
}


def sakatlik_adi(i, dil):
    """Sınıflandırılmış sakatlık → okunur ad; sınıflandırılamadıysa Transfermarkt metni."""

    if i.get("category") == "illness":
        return "Hastalık" if dil == "tr" else "Illness"
    ham = i.get("injury_raw") or "—"
    if not i.get("body_part") or (i.get("body_part") == "general" and i.get("category") == "unknown"):
        if ham == "unknown injury":
            return "Bilinmeyen sakatlık" if dil == "tr" else "Unknown injury"
    bolge = BOLGE[dil].get(i.get("body_part"))
    tekrar = i.get("body_part") == "achilles" and i.get("category") == "tendon"
    tur = None if tekrar else SAKATLIK_TURU[dil].get(i.get("category"))
    if bolge and tur:
        return f"{bolge} ({tur})"
    return bolge or (tur[0].upper() + tur[1:] if tur else ham)


def _oyuncu_link(p):
    return f"/oyuncular/{p['id']}" if p.get("id") else None


def _poz(p, dil):
    return POZISYON[dil].get(p.get("sub_position") or "", POZISYON[dil].get(p.get("position") or "", "—"))


def _varsayim(r, dil):
    v = [a for a in r.get("assumed") or [] if a.get("entity") == "player"]
    if not v:
        return ""
    a = v[0]
    return (f"(\"{a['query']}\" ile {a['name']} ({a.get('club') or '—'}) kastedildiğini varsaydım.) " if dil == "tr"
            else f"(I assumed \"{a['query']}\" means {a['name']} ({a.get('club') or '—'}).) ")


# ---------------- araç başına cevaplar ----------------

AYAK_TR = {"left": "sol ayak", "right": "sağ ayak", "both": "iki ayak"}


def _profil(r, e, dil):
    p = r["player"]
    konu = set(e.get("aspects") or [])
    kulup = p.get("club")
    sozlesme = str(p.get("contract_until") or "")[:4] or "—"

    if dil == "tr":
        yer = f"{ek(kulup, 'de')} {_poz(p, dil)} olarak oynuyor" if kulup else f"şu an kulüpsüz ({_poz(p, dil)})"
        cumleler = [f"{p['name']} {p.get('age') or '—'} yaşında, {yer}."]
        if "height" in konu:
            cumleler.append(f"Boyu {p['height_cm']} cm." if p.get("height_cm") else "Boy bilgisi yok.")
        if "foot" in konu:
            cumleler.append(f"Tercih ettiği ayak: {AYAK_TR.get(str(p.get('foot') or '').lower(), 'bilinmiyor')}.")
        if "value" in konu or not konu & {"age", "position", "contract", "height", "foot"}:
            cumleler.append(f"Piyasa değeri {euro(p.get('market_value_eur'), dil)}.")
            if (val := r.get("valuation")) and val.get("confidence") != "low":
                cumleler.append(f"Modelimizin adil değer tahmini {euro(val['fair_value_eur'], dil)}.")
        if "contract" in konu or not konu:
            cumleler.append(f"Sözleşmesi {sozlesme} yılında bitiyor.")
        if "position" in konu and r.get("positions"):
            cumleler.append("Oynadığı mevkiler: " + ", ".join(f"{x['label']} ({x['matches']} maç)" for x in r["positions"][:4]) + ".")
        if r.get("current_injury"):
            cumleler.append(f"Şu an sakat: {sakatlik_adi(r['current_injury'], dil)}.")
    else:
        yer = f"plays as a {_poz(p, dil)} for {kulup}" if kulup else f"is currently without a club ({_poz(p, dil)})"
        cumleler = [f"{p['name']} is {p.get('age') or '—'} and {yer}."]
        if "height" in konu:
            cumleler.append(f"Height: {p['height_cm']} cm." if p.get("height_cm") else "Height unknown.")
        if "foot" in konu:
            cumleler.append(f"Preferred foot: {str(p.get('foot') or 'unknown').lower()}.")
        if "value" in konu or not konu & {"age", "position", "contract", "height", "foot"}:
            cumleler.append(f"Market value {euro(p.get('market_value_eur'), dil)}.")
            if (val := r.get("valuation")) and val.get("confidence") != "low":
                cumleler.append(f"Our model's fair value estimate is {euro(val['fair_value_eur'], dil)}.")
        if "contract" in konu or not konu:
            cumleler.append(f"Contract until {sozlesme}.")
        if "position" in konu and r.get("positions"):
            cumleler.append("Positions: " + ", ".join(f"{x['label']} ({_say(x['matches'], 'game')})" for x in r["positions"][:4]) + ".")
        if r.get("current_injury"):
            cumleler.append(f"Currently injured: {sakatlik_adi(r['current_injury'], dil)}.")
    return {"text": " ".join(cumleler), "link": _oyuncu_link(p)}


def _kisa_sayi(x, dil):
    """8.0 → "8"; 2.5 → "2,5"."""
    return str(int(x)) if float(x).is_integer() else ondalik(x, dil, 1)


def _istatistik(r, e, dil, soru):
    p, son = r["player"], r["last_365"]
    sezon = r.get("current_season") or {}
    ist = sezon.get("stats") or {}
    # Sezon sayfası son maçların gerisinde kalabilir: lig maçları daha yeniyse cümle ve satırlar onları kullanır (cevap çelişmesin)
    lig = r.get("league_season")
    lig_yeni = bool(sezon and lig and lig["minutes"] > (sezon.get("minutes") or 0))
    if lig_yeni:
        ist = {**ist, **{k: {**ist[k], "value": lig[k], "per90": lig[k] * 90 / lig["minutes"]} for k in ("goals", "assists") if ist.get(k)}}

    istenen = []
    for anahtarlar in istenenler(soru, ISTENEN_STAT):
        istenen += [k for k in anahtarlar if k not in istenen]
    if not istenen:   # en güçlü yönleri: yüzdelik dilimi en yüksek 4 istatistik
        istenen = [k for k, _ in sorted(((k, (x or {}).get("pct90") or (x or {}).get("pct") or 0) for k, x in ist.items()
                                        if k in STAT[dil]), key=lambda t: -t[1])[:4]]

    satirlar = []
    for k in istenen:
        x = ist.get(k)
        if not x:
            continue
        deger = x.get("per90") if x.get("per90") is not None else x.get("value")
        dilim = x.get("pct90") if x.get("pct90") is not None else x.get("pct")
        yuzdeli = "accuracy" in k or "percent" in k or k == "save_percentage"
        deger_metni = (f"%{ondalik(x.get('value'), dil, 0)}" if dil == "tr" else f"{ondalik(x.get('value'), dil, 0)}%") if yuzdeli \
            else fiziksel_metin(k, x.get("value"), dil) if k in _HIZ_ANAHTARI \
            else (fiziksel_metin(k, deger, dil) or ondalik(deger, dil)) + (" / 90 dk" if dil == "tr" else " per 90")
        if not yuzdeli and x.get("per90") is not None and x.get("value") is not None and re.search(r"\bkac\b|how many|\btoplam\b|\btotal\b", soru or ""):
            deger_metni += f", toplam {_kisa_sayi(x['value'], dil)}" if dil == "tr" else f", {_kisa_sayi(x['value'], dil)} in total"
        dilim_metni = f" ({round(dilim)}. dilim)" if dil == "tr" and dilim is not None else \
            f" ({round(dilim)}th percentile)" if dilim is not None else ""
        satirlar.append({"label": STAT[dil].get(k, k), "detail": deger_metni + dilim_metni})

    # Sezon toplamı (FotMob): soru "bu sezon kaç gol" olabilir, dakika tek başına cevap değil
    gol = int((ist.get("goals") or {}).get("value") or 0) if ist.get("goals") else None
    asist = int((ist.get("assists") or {}).get("value") or 0)
    if lig_yeni:
        sezon = {**sezon, "minutes": lig["minutes"]}
        gol, asist = lig["goals"], lig["assists"]

    if dil == "tr":
        metin = (f"{p['name']} son 1 yılda {son['matches']} maça çıktı, {son['minutes']} dakika oynadı, "
                 f"{son['goals']} gol ve {son['assists']} asist yaptı.")
        if sezon and gol is not None:
            metin += f" Bu sezon ({sezon.get('season')}) {sezon.get('minutes') or 0} dakikada {gol} gol, {asist} asist."
        elif sezon:
            metin += f" Bu sezon ({sezon.get('season')}) {sezon.get('minutes') or 0} dakika."
        if not ist:
            metin += " Bu ligde ayrıntılı istatistik (pas, şut vb.) yok."
        elif istenen and not satirlar:
            metin += " İstediğin istatistik bu ligde kaydedilmiyor."
    else:
        metin = (f"{p['name']} played {_say(son['matches'], 'match', 'matches')} in the last year ({son['minutes']} minutes), "
                 f"with {_say(son['goals'], 'goal')} and {_say(son['assists'], 'assist')}.")
        if sezon and gol is not None:
            metin += (f" This season ({sezon.get('season')}): {_say(gol, 'goal')} and {_say(asist, 'assist')} "
                      f"in {sezon.get('minutes') or 0} minutes.")
        elif sezon:
            metin += f" This season ({sezon.get('season')}): {sezon.get('minutes') or 0} minutes."
        if not ist:
            metin += " No detailed stats (passes, shots…) are recorded in this league."
        elif istenen and not satirlar:
            metin += " The stat you asked for isn't recorded in this league."
    return {"text": metin, "items": satirlar, "link": _oyuncu_link(p)}


def _sakatlik(r, e, dil):
    p = r["player"]
    ucyil = (date.today() - timedelta(days=3 * 365 + 1)).isoformat()      # replace(year=…) 29 Şubat'ta çöker
    son = [i for i in r["injuries"] if str(i.get("date_from") or "") >= ucyil]
    gun = sum(i.get("days_out") or 0 for i in son)
    mac = sum(i.get("games_missed") or 0 for i in son)
    risk = r.get("injury_risk")
    satirlar = [{"label": f"{tarih(i['date_from'], dil)}: {sakatlik_adi(i, dil)}",
                 "detail": (f"{i.get('days_out') or '?'} gün, {i.get('games_missed') or 0} maç" if dil == "tr"
                            else f"{_say(i.get('days_out'), 'day')}, {_say(i.get('games_missed') or 0, 'game')}")}
                for i in r["injuries"][:6]]

    if dil == "tr":
        if son:
            metin = f"{p['name']} son 3 yılda {len(son)} kez sakatlandı; toplam {gun} gün ve {mac} maç kaçırdı."
        elif r["injuries"]:
            metin = f"{p['name']} son 3 yılda sakatlanmadı; daha eski sakatlıkları aşağıda."
        else:
            metin = f"{p['name']} için kayıtlı sakatlık yok."
        if r.get("current_injury"):
            metin += f" Şu an sakat ({sakatlik_adi(r['current_injury'], dil)})."
        if risk:
            metin += f" Önümüzdeki 12 ayda en az 4 gün kaçırtan bir sakatlık olasılığı {olasilik(risk['p_injury_365'], dil)}"
            metin += f" (aynı pozisyondakilerin {round(risk['percentile'])}. diliminde)." if risk.get("percentile") is not None else "."
    else:
        if son:
            metin = (f"{p['name']} has had {_say(len(son), 'injury', 'injuries')} in the last 3 years, "
                     f"missing {_say(gun, 'day')} and {_say(mac, 'game')}.")
        elif r["injuries"]:
            metin = f"{p['name']} has had no injuries in the last 3 years; older ones are listed below."
        else:
            metin = f"No injuries on record for {p['name']}."
        if r.get("current_injury"):
            metin += f" Currently injured ({sakatlik_adi(r['current_injury'], dil)})."
        if risk:
            metin += f" Probability of an injury costing at least 4 days in the next 12 months: {olasilik(risk['p_injury_365'], dil)}"
            metin += f" ({round(risk['percentile'])}th percentile for the position)." if risk.get("percentile") is not None else "."
    return {"text": metin, "items": satirlar, "link": _oyuncu_link(p)}


def _goller(r, e, dil):
    p, s = r["player"], r["summary"]
    gun = (date.today() - date.fromisoformat(str(r["since"])[:10])).days
    # Maç olayları yalnız lig maçlarından: kupa ve milli maç golleri dahil değil
    donem_tr = "bu sezon ligde" if r.get("current_season") else f"son {gun} günde"
    donem_en = "in the league this season" if r.get("current_season") else f"over the last {gun} days"
    if s["goals"] == 0:
        return {"text": (f"{p['name']} {donem_tr} kayıtlı maçlarda gol atmamış." if dil == "tr"
                         else f"{p['name']} has no goals in recorded matches {donem_en}."),
                "link": _oyuncu_link(p)}
    if dil == "tr":
        metin = (f"{p['name']} {donem_tr} {s['goals']} gol attı: {s['non_penalty']} penaltısız, {s['penalty']} penaltı. "
                 f"{s['first_team_goal']} kez takımının ilk, {s['second_team_goal']} kez ikinci golünü attı. "
                 f"Skoru değiştiren gol: {s['score_changing']} ({s['equalizers']} eşitleyen, {s['go_ahead']} öne geçiren); "
                 f"{s['winners']} tanesi galibiyet golü.")
        if s["unordered"]:
            metin += f" {s['unordered']} golün dakikası bilinmediği için sırası hesaplanamadı."
    else:
        metin = (f"{p['name']} scored {_say(s['goals'], 'goal')} {donem_en}: {s['non_penalty']} non-penalty, "
                 f"{_say(s['penalty'], 'penalty', 'penalties')}. {s['first_team_goal']} were the team's first goal, {s['second_team_goal']} the second. "
                 f"Score-changing goals: {s['score_changing']} ({s['equalizers']} equalisers, {s['go_ahead']} go-ahead); "
                 f"{s['winners']} winners.")
    satirlar = [{"label": f"{tarih(g['date'], dil)} – {g['opponent']}",
                 "detail": f"{g['minute']}'{'+' + str(g['added']) if g['added'] else ''} → {g['score_after']}"
                           + (" (P)" if g["penalty"] else "")} for g in r["goals"][:8]]
    return {"text": metin, "items": satirlar, "link": _oyuncu_link(p)}


def _stat_degeri(x, k, dil):
    if k in _MESAFE | _HIZ_ANAHTARI | _SPRINT_ANAHTARI:
        deger = x.get("value") if k in _HIZ_ANAHTARI else (x.get("per90") if x.get("per90") is not None else x.get("value"))
        return fiziksel_metin(k, deger, dil), k not in _HIZ_ANAHTARI
    yuzdeli = "accuracy" in k or "percent" in k or k == "save_percentage"
    if yuzdeli:
        return f"%{ondalik(x.get('value'), dil, 0)}" if dil == "tr" else f"{ondalik(x.get('value'), dil, 0)}%", False
    return ondalik(x.get("per90") if x.get("per90") is not None else x.get("value"), dil), True


def _istenen_kiyas(oyuncular, soru):
    """Soruda istenen ve iki oyuncuda da olan istatistikler: [(anahtar, [o1 değeri, o2 değeri])]."""

    sonuc = []
    for grup in istenenler(soru, ISTENEN_STAT):
        for k in grup:
            degerler = [((o.get("season") or {}).get("stats") or {}).get(k) for o in oyuncular[:2]]
            if all(degerler) and k not in [s[0] for s in sonuc]:
                sonuc.append((k, degerler))
    return sonuc


def _karsilastir(r, e, dil, soru=""):
    a, b = r["players"][0], r["players"][1]
    pc = r["pros_cons"]
    arti = ", ".join(STAT[dil].get(x["key"], x["key"]) for x in pc["pros"]) or "—"
    eksi = ", ".join(STAT[dil].get(x["key"], x["key"]) for x in pc["cons"]) or "—"
    if dil == "tr":
        metin = f"{ek(a['name'], 'in')} {ek(b['name'], 'e')} göre artıları: {arti}. Eksileri: {eksi}."
        if pc["basis"] == "per90":
            metin += " Pozisyonları farklı olduğu için 90 dakika başına ham değerler kıyaslandı."
        if not r["same_league"]:
            metin += " Farklı liglerde oynuyorlar; lig gücü farkını hesaba kat."
    else:
        metin = f"{a['name']} vs {b['name']} – strengths: {arti}. Weaknesses: {eksi}."
        if pc["basis"] == "per90":
            metin += " Different positions, so raw per-90 values were compared."
        if not r["same_league"]:
            metin += " They play in different leagues; account for league strength."
    satirlar = [{"label": o["name"], "detail": f"{o.get('age')}, {o.get('club') or '—'}, {euro(o.get('market_value_eur'), dil)}",
                 "link": _oyuncu_link(o)} for o in r["players"]]
    istenen = []
    for k, degerler in _istenen_kiyas(r["players"], soru):
        metinler = [_stat_degeri(x, k, dil) for x in degerler]
        ek_birim = (" / 90 dk" if dil == "tr" else " per 90") if metinler[0][1] else ""
        istenen.append({"label": STAT[dil].get(k, k),
                        "detail": f"{a['name']} {metinler[0][0]}, {b['name']} {metinler[1][0]}{ek_birim}"})
    satirlar = istenen + satirlar
    return {"text": metin, "items": satirlar,
            "link": "/karsilastir?ids=" + ",".join(str(o["id"]) for o in r["players"])}


def _oyuncu_listesi(r, dil, baslik):
    satirlar = [{"label": o["name"], "detail": f"{'—' if o.get('age') is None else int(o['age'])}, {_poz(o, dil)}, {o.get('club') or '—'}, "
                                               f"{euro(o.get('market_value_eur'), dil)}",
                 "link": f"/oyuncular/{o['player_id']}"} for o in r["players"]]
    if not satirlar:
        return {"text": "Bu ölçütlere uyan aktif oyuncu bulamadım." if dil == "tr" else "No active players match these criteria."}
    return {"text": baslik, "items": satirlar}


BOLGE_ADI = {"tr": {"balkans": "Balkan ligleri", "south_america": "Güney Amerika", "europe2": "Avrupa 2. ligleri", "top5": "büyük 5 lig"},
             "en": {"balkans": "Balkan leagues", "south_america": "South America", "europe2": "European second tiers", "top5": "big five leagues"}}


def _uygulanan_filtreler(p, dil):
    tr, sonuc = dil == "tr", []
    # Kayıtlı ad ülkesiz olabilir ("1. Lig"): koçun anlayacağı ad
    sonuc += [{"TUR2": "TFF 1. Lig"}.get(k) or (BY_KEY[k].name if k in BY_KEY else k) for k in p.get("competitions") or []]
    sonuc += [BOLGE_ADI[dil].get(b, b) for b in p.get("regions") or []]
    if p.get("sub_positions"):
        sonuc += [POZISYON[dil].get(a, a) for a in p["sub_positions"]]
    elif p.get("position"):
        sonuc.append(POZISYON[dil].get(p["position"], p["position"]))
    if p.get("age_min") is not None:
        sonuc.append(f"{p['age_min']} yaş ve üstü" if tr else f"aged {p['age_min']} or over")
    if p.get("age_max") is not None:
        sonuc.append(f"{p['age_max']} yaş ve altı" if tr else f"aged {p['age_max']} or under")
    if p.get("max_value") is not None:
        sonuc.append(f"en çok {euro(p['max_value'], dil)}" if tr else f"up to {euro(p['max_value'], dil)}")
    if p.get("foot"):
        sonuc.append({"left": "sol ayaklı", "right": "sağ ayaklı"}.get(p["foot"], p["foot"]) if tr else f"{p['foot']}-footed")
    if p.get("contract_until_max"):
        sonuc.append(f"sözleşmesi en geç {str(p['contract_until_max'])[:7]}" if tr else f"contract ending by {str(p['contract_until_max'])[:7]}")
    if p.get("min_height_cm"):
        sonuc.append(f"en az {p['min_height_cm']} cm" if tr else f"at least {p['min_height_cm']} cm")
    if p.get("min_stat") is not None and p.get("sort_stat"):
        ad, yuzde_mi = STAT[dil].get(p["sort_stat"], p["sort_stat"]), _yuzdeli(p["sort_stat"])
        deger = _kisa_sayi(p["min_stat"], dil)
        sonuc.append(f"{ad} en az {'%' if yuzde_mi else ''}{deger}" if tr else f"{ad} at least {deger}{'%' if yuzde_mi else ''}")
    return sonuc


def _yuzdeli(k):
    return "accuracy" in k or "percent" in k or k == "save_percentage"


def _stat_etiketi(deger, p, dil):
    """Listede oyuncunun sıralama değeri: "asist: 8", "hava topu başarısı: %70", "şut: 3,20 / 90 dk"."""
    k = p["sort_stat"]
    if (fm := fiziksel_metin(k, deger, dil)) is not None:
        ek_90 = p.get("sort_per90") and k not in _HIZ_ANAHTARI
        return f"{STAT[dil].get(k, k)}: {fm}" + ((" / 90 dk" if dil == "tr" else " per 90") if ek_90 else "")
    if _yuzdeli(k):
        metin = f"%{_kisa_sayi(deger, dil)}" if dil == "tr" else f"{_kisa_sayi(deger, dil)}%"
    elif p.get("sort_per90"):
        metin = ondalik(deger, dil) + (" / 90 dk" if dil == "tr" else " per 90")
    else:
        metin = _kisa_sayi(deger, dil)
    return f"{STAT[dil].get(k, k)}: {metin}"


def _uygulanamayan_istekler(e, soru, dil, params=None):
    """Listede karşılanmayan istekler: istatistik ölçütleri, sözleşme ve fiyat, anlaşılmayan kelimeler, takip etmediğimiz lig.

    Sözleşme ve fiyat kelimeleri sözlükte: "anlaşılmayan" sayılmaz, ama filtreye dönüşmediyse söylenmeli
    ("bonservisi elinde" diye sorup sözleşmeli oyuncu görmek yanıltır)."""

    p = (e.get("filters") or {}) if params is None else params
    sonuc = [STAT[dil].get(grup[0], grup[0]) for grup in istenenler(soru, ISTENEN_STAT) if p.get("sort_stat") not in grup]
    if not p.get("contract_until_max") and re.search(r"\bbonservis\w*\b(?! ma+liyet| bedel| ucret)|\bsozlesme\w*|\bcontract\w*|\bfree agent", soru or ""):
        sonuc.append("sözleşme durumu" if dil == "tr" else "contract status")
    if p.get("max_value") is None and re.search(r"\bucuz\w*|\bma+liyet\w*|\bfiyat\w*|\bbutce\w*|\bbedel\w*|\bcheap\w*|\bbudget\b", soru or ""):
        sonuc.append("fiyat" if dil == "tr" else "price")
    sonuc += e.get("uncovered_display") or e.get("uncovered_words") or []
    if e.get("untracked_league"):
        sonuc.append(e["untracked_league"])
    return list(dict.fromkeys(sonuc))


def _bul(r, e, dil, params=None, soru=""):
    uygulanan, eksik = _uygulanan_filtreler(params or {}, dil), _uygulanamayan_istekler(e, soru, dil, params or {})
    on = ""
    if uygulanan:
        on += f"Uyguladığım filtreler: {', '.join(uygulanan)}. " if dil == "tr" else f"Filters applied: {', '.join(uygulanan)}. "
    if eksik:
        on += f"Uygulayamadığım: {', '.join(eksik)}. " if dil == "tr" else f"Not applied: {', '.join(eksik)}. "
    n = r["total"]
    baslik = (f"{n} uygun oyuncu buldum; performans, fiyat/performans, potansiyel ve sakatlık riskine göre ilk "
              f"{len(r['players'])}:" if dil == "tr" else
              f"Found {n} matching players; top {len(r['players'])} by performance, value, potential and injury risk:")
    p = params or {}
    if p.get("sort_stat"):
        ad = STAT[dil].get(p["sort_stat"], p["sort_stat"])
        baslik = (f"{n} uygun oyuncu buldum; {ad} sırasına göre sıraladım, ilk {len(r['players'])}:" if dil == "tr"
                  else f"Found {n} matching players, sorted by {ad}; top {len(r['players'])}:")
        kosu_notu = (" " + KOSU_YOK[dil]) if p["sort_stat"] in _MESAFE | _HIZ_ANAHTARI | _SPRINT_ANAHTARI else ""
        if not r["players"]:
            return {"text": on + (f"Bu ölçütlerde {ad} verisi olan oyuncu bulamadım." if dil == "tr"
                                  else f"No players with {ad} data match these criteria.") + kosu_notu}
    cevap = _oyuncu_listesi(r, dil, baslik)
    if p.get("sort_stat"):
        for satir, oyuncu in zip(cevap.get("items") or [], r["players"]):
            if oyuncu.get("stat_value") is not None:
                satir["detail"] += ", " + _stat_etiketi(oyuncu["stat_value"], p, dil)
        if kosu_notu:                                    # not başlıktan önce: "ilk 3:" listeyi açar
            cevap["text"] = kosu_notu.strip() + " " + cevap["text"]
    cevap["text"] = on + cevap["text"]
    return cevap


def _benzer(r, e, dil):
    p = r["player"]
    butce = f" ({euro(r['max_value'], dil)} ve altı)" if dil == "tr" and r.get("max_value") else \
        f" (up to {euro(r['max_value'], dil)})" if r.get("max_value") else ""
    baslik = (f"{ek(p['name'], 'e')} oyun profili en çok benzeyen oyuncular{butce}:" if dil == "tr"
              else f"Players most similar to {p['name']}{butce}:")
    return _oyuncu_listesi(r, dil, baslik)


def _dilim_adi(b):
    a, s = b
    return f"{a}-{s}+" if s in (45, 90) else f"{a}-{s}"


def _ev_deplasman(ev, dep, dil):
    def parca(d):
        xg = f"{ondalik(d['xg_for_avg'], dil)} xG, " if d.get("xg_for_avg") is not None else ""
        return (f"{d['matches']} maçta maç başına {xg}{ondalik(d['gf_avg'], dil)} gol attı, {ondalik(d['ga_avg'], dil)} yedi"
                if dil == "tr" else
                f"{_say(d['matches'], 'match', 'matches')}: {xg}{ondalik(d['gf_avg'], dil)} scored and {ondalik(d['ga_avg'], dil)} conceded per match")

    if not (ev.get("matches") and dep.get("matches")):
        return ("Ev-deplasman karşılaştırması için iki tarafta da maç gerekiyor." if dil == "tr"
                else "A home-away comparison needs matches on both sides.")
    fark = ""
    if ev.get("xg_for_avg") is not None and dep.get("xg_for_avg") is not None:
        deger = ondalik(abs(ev["xg_for_avg"] - dep["xg_for_avg"]), dil)
        fark = f" Maç başına xG farkı {deger}." if dil == "tr" else f" The xG gap per match is {deger}."
    return (f"Evde {parca(ev)}; deplasmanda {parca(dep)}.{fark}" if dil == "tr"
            else f"At home, {parca(ev)}; away, {parca(dep)}.{fark}")


def _takim(r, e, dil, baslik_onek=""):
    k, a = r["club"], r.get("analysis")
    link = f"/rakip?rakip={k['id']}"
    if not a:
        return {"text": (f"{k['name']} için maç verisi yok." if dil == "tr" else f"No match data for {k['name']}."), "link": link}

    s = a["summary"]
    konu = set(e.get("aspects") or [])
    cumleler = []
    en_cok = a["formations"][0] if a["formations"] else None
    xi = a.get("probable_xi")
    kilit = ", ".join(o["name"] for o in a["key_players"][:3])

    if dil == "tr":
        cumleler.append(f"{baslik_onek}{k['name']} son {s['matches']} maçta {s['w']}G-{s['d']}B-{s['l']}M, "
                        f"{s['goals_for']} attı {s['goals_against']} yedi.")
        if s.get("coach") and ("coach" in konu or not konu or baslik_onek):
            cumleler.append(f"Teknik direktör: {s['coach']}.")
        if en_cok and ("formation" in konu or not konu or baslik_onek):
            cumleler.append(f"En çok {en_cok['formation']} dizilişini kullandı ({en_cok['matches']} maç).")
        if xi and ("probable_xi" in konu or "formation" in konu):
            cumleler.append(f"Muhtemel 11 ({xi['formation']}): " + ", ".join(o["name"] for o in xi["players"]) + ".")
        if kilit and ("key_players" in konu or not konu or baslik_onek):
            cumleler.append(f"Öne çıkanlar: {kilit}.")
    else:
        cumleler.append(f"{baslik_onek}{k['name']}: {s['w']}W-{s['d']}D-{s['l']}L in the last {_say(s['matches'], 'match', 'matches')}, "
                        f"{s['goals_for']} scored, {s['goals_against']} conceded.")
        if s.get("coach") and ("coach" in konu or not konu or baslik_onek):
            cumleler.append(f"Coach: {s['coach']}.")
        if en_cok and ("formation" in konu or not konu or baslik_onek):
            cumleler.append(f"Most used formation: {en_cok['formation']} ({_say(en_cok['matches'], 'match', 'matches')}).")
        if xi and ("probable_xi" in konu or "formation" in konu):
            cumleler.append(f"Probable XI ({xi['formation']}): " + ", ".join(o["name"] for o in xi["players"]) + ".")
        if kilit and ("key_players" in konu or not konu or baslik_onek):
            cumleler.append(f"Key players: {kilit}.")

    # Gol dakikaları: "75. dakikadan sonra", "hangi periyotta"
    z = a["goal_timing"]
    if e.get("minute_from") is not None or "goal_timing" in konu:
        dk = e.get("minute_from")
        dilimler = [i for i, b in enumerate(z["bins"]) if dk is None or b[0] > dk - 1]
        attigi, yedigi = sum(z["scored"][i] for i in dilimler), sum(z["conceded"][i] for i in dilimler)
        if dk is not None:
            aralik = f"{z['bins'][dilimler[0]][0]}-90+" if dilimler else "—"
            cumleler.append(f"{aralik}. dakikalarda {attigi} gol attı (toplam {s['goals_for']} golün %{ek(round(100 * attigi / max(1, s['goals_for'])), 'si')}), {yedigi} gol yedi."
                            if dil == "tr" else
                            f"Minutes {aralik}: {attigi} scored ({round(100 * attigi / max(1, s['goals_for']))}% of {s['goals_for']}), {yedigi} conceded.")
        else:
            en_atan = max(range(len(z["bins"])), key=lambda i: z["scored"][i])
            en_yiyen = max(range(len(z["bins"])), key=lambda i: z["conceded"][i])
            cumleler.append(f"En çok {_dilim_adi(z['bins'][en_atan])}. dakikalarda gol attı ({z['scored'][en_atan]}), "
                            f"en çok {_dilim_adi(z['bins'][en_yiyen])}. dakikalarda gol yedi ({z['conceded'][en_yiyen]})."
                            if dil == "tr" else
                            f"Scores most in minutes {_dilim_adi(z['bins'][en_atan])} ({z['scored'][en_atan]}), "
                            f"concedes most in {_dilim_adi(z['bins'][en_yiyen])} ({z['conceded'][en_yiyen]}).")

    if "goal_types" in konu:
        t = a["goal_types"]

        def tur(d):
            toplam = max(1, sum(d.values()))
            return ", ".join(f"{GOL_TURU[dil].get(x, x)} {n} (%{round(100 * n / toplam)})"
                             for x, n in sorted(d.items(), key=lambda kv: -kv[1])) or "—"

        cumleler.append(f"Attığı goller: {tur(t['scored'])}. Yediği goller: {tur(t['conceded'])}." if dil == "tr"
                        else f"Goals scored: {tur(t['scored'])}. Conceded: {tur(t['conceded'])}.")
        for ad in ("scored", "conceded"):
            toplam, bilinen = t.get(f"{ad}_total", 0), t.get(f"{ad}_classified", 0)
            if bilinen < toplam:              # tür bilgisi yalnız ayrıntılı maçlarda: yüzdeler bu gollere göre
                ne = {"tr": {"scored": "atılan", "conceded": "yenen"}, "en": {"scored": "scored", "conceded": "conceded"}}[dil][ad]
                cumleler.append(f"Not: {ne} {toplam} golün yalnız {ek(bilinen, 'si')}nin türü biliniyor." if dil == "tr"
                                else f"Note: the type is known for only {bilinen} of {toplam} goals {ne}.")

    if "xg" in konu:
        if s.get("xg_for_avg") is None:
            cumleler.append("Bu maçlar için xG verisi yok." if dil == "tr" else "No xG data for these matches.")
        elif dil == "tr":
            cumleler.append(f"xG verisi olan son {s['xg_matches']} maçta maç başına xG {ondalik(s['xg_for_avg'], dil)}, "
                            f"rakipleri {ondalik(s['xg_against_avg'], dil)}.")
        else:
            cumleler.append(f"xG {ondalik(s['xg_for_avg'], dil)} per match, opponents {ondalik(s['xg_against_avg'], dil)} "
                            f"(last {_say(s['xg_matches'], 'match', 'matches')} with xG data).")

    if "home_away" in konu:
        cumleler.append(_ev_deplasman(s["home"], s["away"], dil))

    if "box_touches" in konu:
        b = r.get("box_touches") or {}
        if not b.get("ok"):
            cumleler.append("Bu takım için ceza sahası dokunuş verisi yok." if dil == "tr" else "No box-touch data for this team.")
        elif dil == "tr":
            cumleler.append(f"Ceza sahasında topla buluşma (verisi olan son {b['matches']} maç): rakipleri maç başına "
                            f"{ondalik(b['against_avg'], dil, 1)} kez, {k['name']} {ondalik(b['own_avg'], dil, 1)} kez.")
        else:
            cumleler.append(f"Touches in the opposition box (last {_say(b['matches'], 'match', 'matches')} with data): opponents "
                            f"{ondalik(b['against_avg'], dil, 1)} per match, {k['name']} {ondalik(b['own_avg'], dil, 1)}.")

    eksik = r.get("unavailable") or []
    if eksik and ("unavailable" in konu or not konu or baslik_onek):
        adlar = ", ".join(u["name"] for u in eksik[:5])
        cumleler.append(f"Eksikler: {adlar}." if dil == "tr" else f"Absentees: {adlar}.")

    if ozet := _oyun_ozeti(r.get("play"), dil):
        cumleler.append(ozet)

    return {"text": " ".join(cumleler), "link": link}


def _yedek(r, dil):
    p = r["player"]
    if not r["matches"]:
        return {"text": (f"{ek(p['name'], 'in')} bu sezon yedekten oyuna girdiği maç yok (takip ettiğimiz maçlar)." if dil == "tr"
                         else f"{p['name']} has no substitute appearances this season (matches we track)."), "link": _oyuncu_link(p)}
    f = r.get("filtered")
    if dil == "tr":
        metin = (f"{p['name']} bu sezon yedekten {r['matches']} maça girdi, {r['minutes']} dakikada "
                 f"{r['goals']} gol, {r['assists']} asist yaptı.")
        if f is not None:
            metin += f" Bunlardan son {r['son_dakika']} dakikada girdiği {f['matches']} maçta {f['goals']} gol, {f['assists']} asist."
    else:
        metin = (f"{p['name']} came off the bench in {_say(r['matches'], 'match', 'matches')} this season: "
                 f"{r['goals']} goals and {r['assists']} assists in {r['minutes']} minutes.")
        if f is not None:
            metin += (f" Entering in the last {r['son_dakika']} minutes ({_say(f['matches'], 'match', 'matches')}): "
                      f"{f['goals']} goals, {f['assists']} assists.")
    return {"text": metin, "link": _oyuncu_link(p)}


def _gol_yememe(r, dil):
    p = r["player"]
    if dil == "tr":
        sezonlar = "; ".join(f"{s['season']} sezonu: {s['matches']} maçta {s['clean_sheets']}" for s in r["seasons"])
        return {"text": f"{ek(p['name'], 'in')} gol yemediği maçlar (en az 45 dk oynadığı, takip ettiğimiz maçlar): {sezonlar}.",
                "link": _oyuncu_link(p)}
    sezonlar = "; ".join(f"{s['season']} season: {s['clean_sheets']} in {_say(s['matches'], 'match', 'matches')}" for s in r["seasons"])
    return {"text": f"{p['name']}'s clean sheets (matches we track, at least 45 minutes played): {sezonlar}.", "link": _oyuncu_link(p)}


GOL_TURU = {"tr": {"open_play": "akan oyun", "counter": "kontra", "corner": "korner", "set_piece": "duran top",
                   "penalty": "penaltı", "own_goal": "kendi kalesine", "other": "diğer"},
            "en": {"open_play": "open play", "counter": "counter", "corner": "corner", "set_piece": "set piece",
                   "penalty": "penalty", "own_goal": "own goal", "other": "other"}}


def _sonraki(r, e, dil):
    k, m = r["club"], r["match"]
    yer = ("evinde" if m["is_home"] else "deplasmanda") if dil == "tr" else ("at home" if m["is_home"] else "away")
    metin = (f"{k['name']} sıradaki maçında {tarih(m['date'], dil)} tarihinde {yer} {m['opponent_name']} ile oynayacak."
             if dil == "tr" else f"{k['name']} play {m['opponent_name']} {yer} on {tarih(m['date'], dil)}.")
    tahmin = r.get("prediction")
    if tahmin and tahmin.get("ok"):                 # "kazanma ihtimalimiz": sorulan sayı önce
        return {"text": metin + " " + _tahmin(tahmin, e, dil)["text"]}
    rakip = r.get("opponent_analysis")
    if rakip and rakip.get("ok"):
        ek = _takim(rakip, {"aspects": e.get("aspects")}, dil, baslik_onek="Rakip " if dil == "tr" else "Opponent ")
        return {"text": metin + " " + ek["text"], "link": ek["link"]}
    return {"text": metin}


def _tahmin(r, e, dil):
    p = r["prediction"]
    if not p:
        return {"text": "Bu iki takım için güç puanı olmadığından tahmin yapamadım." if dil == "tr"
                else "I can't predict this match: one of the teams has no strength rating."}
    from assistant.cozumle import DIZIN

    ad = {k[0]: k[1] for k in DIZIN.yukle().kulupler}
    ev = r.get("home_name") or ad.get(r["home"].get("id"), "Ev sahibi")
    dep = r.get("away_name") or ad.get(r["away"].get("id"), "Deplasman")
    skor = ", ".join(f"{s['home']}-{s['away']}" for s in p["scores"][:3])
    if dil == "tr":
        metin = (f"{ev} – {dep}: {ev} kazanır {yuzde(p['home_win'], dil)}, beraberlik {yuzde(p['draw'], dil)}, "
                 f"{dep} kazanır {yuzde(p['away_win'], dil)}. Beklenen gol {ondalik(p['home_xg'], dil, 1)} – "
                 f"{ondalik(p['away_xg'], dil, 1)}; en olası skorlar {skor}.")
        metin += " (Aynı ligdeki takımlar: lig içi güçler + Elo.)" if p["method"] == "blend" else " (Farklı ligler: sadece Elo.)"
    else:
        metin = (f"{ev} – {dep}: {ev} win {yuzde(p['home_win'], dil)}, draw {yuzde(p['draw'], dil)}, "
                 f"{dep} win {yuzde(p['away_win'], dil)}. Expected goals {ondalik(p['home_xg'], dil, 1)} – "
                 f"{ondalik(p['away_xg'], dil, 1)}; most likely scores {skor}.")
    return {"text": metin}


UYARI = {"tr": {"injured": "sakat", "contract_ending": "sözleşmesi bitiyor", "inactive": "kadroda görünmüyor",
                "value_up": "değeri arttı", "value_down": "değeri düştü"},
         "en": {"injured": "injured", "contract_ending": "contract ending", "inactive": "not in a squad",
                "value_up": "value up", "value_down": "value down"}}


# İzleme listesindeki oyuncu core.players'ta artık yoksa (izleme sayfasındaki satırla aynı söz); bağlantı yok
VERIDE_YOK = {"tr": "Bu oyuncu artık veride yok", "en": "This player is no longer in the data"}


def _izleme(r, e, dil):
    oyuncular = r["players"]
    if not oyuncular:
        return {"text": "İzleme listen boş." if dil == "tr" else "Your watchlist is empty.", "link": "/izleme"}
    satirlar = [{"label": VERIDE_YOK[dil], "detail": None} if o.get("missing") else
                {"label": o["name"], "detail": ", ".join(UYARI[dil][u["key"]] for u in o["alerts"]) or
                 euro(o.get("market_value_eur"), dil), "link": f"/oyuncular/{o['id']}"} for o in oyuncular]
    uyarili = sum(1 for o in oyuncular if o["alerts"])
    metin = (f"İzleme listende {len(oyuncular)} oyuncu var; {uyarili} tanesinde dikkat gerektiren durum var."
             if dil == "tr" else f"{_say(len(oyuncular), 'player')} on your watchlist; {uyarili} need attention.")
    return {"text": metin, "items": satirlar, "link": "/izleme"}


def _taslak(o, dil):
    return (" (taslak)" if dil == "tr" else " (draft)") if o.get("durum") == "taslak" else ""


def _taktik_rakip(r, dil):
    ad, liste = r["club"]["name"], r.get("kisa_liste") or []
    link = f"/rakip?rakip={r['club']['id']}#taktik"
    if r.get("neden") == "mac_verisi_yok":
        return {"text": (f"{ad} için maç verisi yok; taktik öneri üretemiyorum." if dil == "tr"
                         else f"No match data for {ad}, so I can't suggest tactics."), "link": link}
    if not liste and r.get("yon") == "savunma" and not r.get("calismayan"):
        return {"text": (f"{ek(ad, 'in')} kornerlerinden belirgin bir gol tehdidi görmüyorum, bu yüzden özel bir savunma önerim yok."
                         if dil == "tr" else
                         f"I don't see a clear goal threat from {ad}'s corners, so I have no specific defensive recommendation."),
                "link": link}
    if not liste and not r.get("calismayan"):
        return {"text": (f"{ad} için bu konuda belirgin bir örüntü bulamadım." if dil == "tr"
                         else f"I found no clear pattern for {ad} on this."), "link": link}
    if not liste:
        return {"text": (f"Belirgin bir örüntü bulamadım; {r.get('calismayan', 0)} kural veri yokluğundan çalışmadı."
                         if dil == "tr" else
                         f"I found no clear pattern; {r.get('calismayan', 0)} rules couldn't run for lack of data."),
                "link": link}
    neden = "Neden" if dil == "tr" else "Why"
    satirlar = [{"label": o["baslik"] + _taslak(o, dil),
                 "detail": f"{o['oneri']} {neden}: {o['neden']} ({o['guven']['metin']})"} for o in liste]
    baslik = (f"{ek(ad, 'e')} karşı öne çıkan {len(liste)} öneri" if dil == "tr"
              else f"{len(liste)} key recommendations against {ad}")
    if r.get("toplam", 0) > len(liste):
        baslik += f" (toplam {r['toplam']}; hepsi rakip sayfasında):" if dil == "tr" else f" (of {r['toplam']}; all on the opponent page):"
    else:
        baslik += ":"
    return {"text": baslik, "items": satirlar, "link": link}


def _yuva_kodu(s, dil):
    return (s.get("kod_en") or s["kod"]) if dil == "en" else s["kod"]


def _taktik_dizilis(r, dil):
    ilk, digerleri = r["oneriler"][0], r["oneriler"][1:]
    yuzde_ = lambda p: yuzde(p, dil)                                    # noqa: E731
    zayif = [f"{_yuva_kodu(s, dil)} ({s['oyuncu']['name'] if s['oyuncu'] else ('oyuncu yok' if dil == 'tr' else 'no player')})"
             for s in ilk["yuvalar"] if s["zayif"]]
    if dil == "tr":
        metin = f"Kadrona en uygun diziliş {ilk['dizilis']} (uyum {yuzde_(ilk['puan'])})"
        metin += ("; ardından " + ", ".join(f"{d['dizilis']} ({yuzde_(d['puan'])})" for d in digerleri) + ".") if digerleri else "."
        if (m := r.get("mevcut")) and m["dizilis"] != ilk["dizilis"]:
            metin += f" Şu an en çok kullandığın {m['dizilis']} (uyum {yuzde_(m['puan'])})."
        if zayif:
            metin += f" {ilk['dizilis']} için zayıf yuva{'lar' if len(zayif) > 1 else ''}: {', '.join(zayif)}."
    else:
        metin = f"Best formation for your squad: {ilk['dizilis']} (fit {yuzde_(ilk['puan'])})"
        metin += ("; then " + ", ".join(f"{d['dizilis']} ({yuzde_(d['puan'])})" for d in digerleri) + ".") if digerleri else "."
        if (m := r.get("mevcut")) and m["dizilis"] != ilk["dizilis"]:
            metin += f" Your most used formation is {m['dizilis']} (fit {yuzde_(m['puan'])})."
        if zayif:
            metin += f" Weak slot{'s' if len(zayif) > 1 else ''} in {ilk['dizilis']}: {', '.join(zayif)}."
    metin += " " + r["not"][dil]
    satirlar = [{"label": d["dizilis"], "detail": ", ".join(f"{_yuva_kodu(s, dil)} {s['oyuncu']['name']}" for s in d["yuvalar"] if s["oyuncu"])}
                for d in r["oneriler"]]
    rakip = r.get("rakip")
    return {"text": metin, "items": satirlar, "link": f"/rakip?rakip={rakip['id']}#taktik" if rakip else "/rakip#taktik"}


def _taktik_kart(r, dil):
    if r.get("kart"):
        return {"text": r["kart"]["metin"][dil] + _taslak(r["kart"], dil)}
    konular = r.get("oneriler_kart") or []
    if not konular:
        return {"text": ("Bu diziliş için bilgi kartım yok." if dil == "tr" else "I don't have a card for this formation."), "suggestions": []}
    return {"text": (f"Bu konuda bilgi kartım yok. Bu diziliş için şu konularda var: {', '.join(konular)}." if dil == "tr"
                     else f"I don't have a card on that. For this formation I have: {', '.join(konular)}."),
            "suggestions": konular}


def _taktik(r, e, dil):
    return {"opponent": _taktik_rakip, "lineup": _taktik_dizilis, "card": _taktik_kart}[r["mode"]](r, dil)


# ---------------- ana fonksiyon ----------------

YARDIM = {"tr": "Futbol ve scout sorularında yardımcı olurum: oyuncu bilgisi, istatistik, sakatlık, gol dökümü, "
                "karşılaştırma, oyuncu bulma, benzer oyuncu, rakip analizi, sıradaki maç, maç tahmini ve izleme listesi.",
          "en": "I can help with football and scouting: player info, stats, injuries, goal breakdowns, comparisons, "
                "player search, similar players, opponent analysis, next match, predictions and your watchlist."}

EKSIK = {"tr": {"player": "Hangi oyuncuyu kastettiğini anlayamadım; adını yazar mısın?",
                "two_players": "Karşılaştırmak için iki oyuncu adı gerekiyor.",
                "club": "Hangi takımı kastettiğini anlayamadım; adını yazar mısın?",
                "two_clubs": "Maç tahmini için iki takım gerekiyor (ya da önce kendi takımını seç).",
                "own_team": "Diziliş önerisi için önce kendi takımını seç."},
         "en": {"player": "I couldn't tell which player you mean; could you type the name?",
                "two_players": "I need two player names to compare.",
                "club": "I couldn't tell which team you mean; could you type the name?",
                "two_clubs": "I need two teams for a prediction (or set your own team first).",
                "own_team": "Pick your own team first for a lineup suggestion."}}

VERI_YOK = {"tr": {"fixtures_not_collected": "Fikstür verisi henüz toplanmadı; sıradaki maçı bilemiyorum.",
                   "no_upcoming_match": "Bu takımın planlanmış bir sonraki maçı fikstürde yok.",
                   "club_not_on_fotmob": "Bu kulübün fikstürü kaynağımızda yok.",
                   "similarity_profile_missing": "Bu oyuncunun benzerlik profili yok (yetersiz veri).",
                   "no_keeper_matches": "Bu oyuncu için kaleci maç verisi yok; kaleci olmayabilir ya da ligi maç ayrıntısı yayınlamıyor olabilir.",
                   "play_failed": "Oyun yapısı şu an hesaplanamadı.",
                   "no_running_data": KOSU_YOK["tr"]},
            "en": {"fixtures_not_collected": "Fixtures haven't been collected yet, so I don't know the next match.",
                   "no_upcoming_match": "No upcoming match for this team in the fixtures.",
                   "club_not_on_fotmob": "This club's fixtures aren't in our source.",
                   "similarity_profile_missing": "This player has no similarity profile (not enough data).",
                   "no_keeper_matches": "No goalkeeper match data for this player; they may not be a keeper, or their league doesn't publish match details.",
                   "play_failed": "Playing style could not be computed right now.",
                   "no_running_data": KOSU_YOK["en"]}}



# ---------------- 8.7c: rakip oyunu ve oyuncu maç profili ----------------
# Eşikler taktik kurallarıyla aynı (kurallar/oyun_yapisi.yaml): kanat farkı 4 puan, önde blok farkı ≥ 1, derin ≤ −10.
KANAT_FARK, BLOK_ONDE, BLOK_DERIN = 4, 1, -10
OYUN_KURUCU_PAY = 12          # oyun-kurucuyu-kapat: pas payı ≥ %12; altında "belirgin oyun kurucu yok"

# Yalnız sezon istatistiğinde olan (maç profilinde karşılığı yok): soruda geçerse sezon istatistiğine düşülür
SEZONA_OZEL = r"hatlar ar|hat kiran|line break|delici|dikine|verimli|pas isabet|pass acc"


def mac_istenen(soru):
    """Soruda istenen maç profili istatistikleri (anahtar listeleri)."""

    return istenenler(soru, MAC_ISTENEN)


def istenenler(soru, kaliplar):
    """Soruda istenen istatistikler (anahtar listeleri, sırayla). Birden çok istatistik istenebilir ("pas ve şut");
    daha özel kalıbın kapladığı yer ("kilit pas") genel kalıba ("pas") ikinci kez sayılmaz.
    Soruya boşluk eklenir: "pas…␠" kalıbı cümle sonundaki "pas"ı da yakalasın."""

    alinan, sonuc = [], []
    for desen, anahtarlar in kaliplar:
        for m in re.finditer(desen, (soru or "") + " "):
            if not any(m.start() < bitis and bas < m.end() for bas, bitis in alinan):
                alinan.append(m.span())
                sonuc.append(anahtarlar)
                break
    return sonuc


def sezona_dus(sonuc, soru):
    """Yüzdelik sorusu maç profili yerine sezon istatistiğiyle mi cevaplanmalı: ligde maç istatistiği yoksa ya da
    istenen istatistik yalnız sezon verisinde varsa (URU1/BUL1 gibi liglerde eski cevap kaybolmasın)."""

    if not (((sonuc.get("profile") or {}).get("coverage") or {}).get("stats")):
        return True
    return bool(re.search(SEZONA_OZEL, soru or ""))


ZAYIF_SINYAL = {"tr": {"dribbled_past": "çalımla geçiliyor", "dispossessed": "topa dokunuşuna göre top kaybı",
                       "aerial_lost": "hava topu", "ground_lost": "yer ikilisi"},
                "en": {"dribbled_past": "dribbled past", "dispossessed": "dispossessed for their touches",
                       "aerial_lost": "aerial duels", "ground_lost": "ground duels"}}

MAC_STAT = {
    "tr": {"passes": "Pas", "passes_final_third": "Son üçte birde pas", "chances_created": "Yaratılan şans",
           "long_balls": "Uzun pas", "crosses": "Orta", "xa": "Beklenen asist (xA)", "touches": "Topla buluşma",
           "touches_opp_box": "Rakip ceza sahasında topla buluşma", "dribbles": "Dribling", "total_shots": "Şut",
           "xg": "Beklenen gol (xG)", "dispossessed": "Topu kaptırma", "tackles": "Top çalma",
           "interceptions": "Pas arası", "recoveries": "Top kazanma", "clearances": "Uzaklaştırma", "blocks": "Blok",
           "dribbled_past": "Çalım yeme", "duels_won": "Kazanılan mücadele", "ground_duels": "Yerden mücadele",
           "aerial_duels": "Hava mücadelesi", "was_fouled": "Kazanılan faul", "fouls": "Yaptığı faul",
           "saves": "Kurtarış", "goals_prevented": "Engellenen gol", "goals_conceded": "Yenen gol"},
    "en": {"passes": "Passes", "passes_final_third": "Passes into the final third", "chances_created": "Chances created",
           "long_balls": "Long balls", "crosses": "Crosses", "xa": "Expected assists (xA)", "touches": "Touches",
           "touches_opp_box": "Touches in the opposition box", "dribbles": "Dribbles", "total_shots": "Shots",
           "xg": "Expected goals (xG)", "dispossessed": "Dispossessed", "tackles": "Tackles",
           "interceptions": "Interceptions", "recoveries": "Recoveries", "clearances": "Clearances", "blocks": "Blocks",
           "dribbled_past": "Dribbled past", "duels_won": "Duels won", "ground_duels": "Ground duels",
           "aerial_duels": "Aerial duels", "was_fouled": "Fouls won", "fouls": "Fouls committed",
           "saves": "Saves", "goals_prevented": "Goals prevented", "goals_conceded": "Goals conceded"},
}

# Soruda adı geçen istatistik (maç profili anahtarları); yoksa en yüksek yüzdelikli 4 istatistik
ZAYIF_SORU = r"zayif|zaaf|eksik yon|weakness"

MAC_ISTENEN = [
    (r"bek takib\w*|savunma katki\w*|savunmaya\w*|geri donus\w*|track\w* back",
     ["tackles", "interceptions", "recoveries", "dribbled_past"]),
    (r"kilit pas|sans|chance", ["chances_created"]),
    (r"son ucte|final third", ["passes_final_third"]),
    (r"uzun pas|uzun top|long ball", ["long_balls"]),
    (r"\bpas\w*|\bpass\w*", ["passes"]),
    (r"\borta(?!lama|\s*saha)\w*|cross", ["crosses"]),          # "ortalama", "orta saha" orta (cross) değil
    (r"\bxg\b|beklenen gol", ["xg"]),
    (r"\bsut\w*|shot", ["total_shots", "xg"]),
    (r"top kazan|recover", ["recoveries"]),
    (r"top kayb|kaptir|dispossess", ["dispossessed"]),
    (r"calim\w*|dribbl", ["dribbles"]),
    (r"hava topu|aerial", ["aerial_duels"]),
    (r"ikili|duel", ["duels_won", "ground_duels", "aerial_duels"]),
    (r"top calma|tackle", ["tackles"]),
]


def _kanat_yonu(sol, sag):
    if sol - sag >= KANAT_FARK:
        return "sol"
    if sag - sol >= KANAT_FARK:
        return "sag"
    return None


def _blok(onde, kendi):
    if onde - kendi >= BLOK_ONDE:
        return "onde"
    if onde - kendi <= BLOK_DERIN:
        return "derin"
    return "orta"


def _oyun_kurucu(pasorler):
    """Kilit pasörler arasında takım paslarından en büyük payı alan (taktik sinyaliyle aynı tanım) + diğerleri."""
    adaylar = [p for p in pasorler or [] if p.get("pass_share") is not None]
    if not adaylar:
        return None, []
    kurucu = max(adaylar, key=lambda p: p["pass_share"])
    digerleri = sorted((p for p in adaylar if p is not kurucu), key=lambda p: -p["pass_share"])
    return kurucu, digerleri


def _rakip_oyunu(r, dil, konu):
    ad, n = r["club"]["name"], r["based_on"]["touches"]
    link = f"/rakip?rakip={r['club']['id']}"
    tr = dil == "tr"

    if konu in ("kanat", "blok") and not r["coverage"]["touches"]:
        return {"text": (f"Bu ligde ısı haritası verisi yok; {ad} için kanat ve blok bilgisi çıkarılamıyor." if tr
                         else f"No heatmap data in this league, so wing and block can't be worked out for {ad}."),
                "link": link}

    if konu == "kanat":
        z = r["zones"]["lanes"]
        sol, orta, sag = z["left"], z["center"], z["right"]
        yon = _kanat_yonu(sol, sag)
        if tr:
            bas = (f"{ad} son {n} maçta en çok {'sol' if yon == 'sol' else 'sağ'} kanattan oynuyor" if yon
                   else f"{ad} son {n} maçta kanatlara dengeli dağılıyor")
            metin = f"{bas}: dokunuşların %{ek(sol, 'si')} solda, %{ek(orta, 'si')} ortada, %{ek(sag, 'si')} sağda."
        else:
            bas = (f"{ad} mostly play down the {'left' if yon == 'sol' else 'right'} in the last {_say(n, 'match', 'matches')}"
                   if yon else f"{ad} spread evenly across the flanks in the last {_say(n, 'match', 'matches')}")
            metin = f"{bas}: {sol}% of touches on the left, {orta}% in the centre, {sag}% on the right."
        return {"text": metin, "link": link}

    if konu == "blok":
        t = r["zones"]["thirds"]
        onde, kendi = t["final"], t["own"]
        b = _blok(onde, kendi)
        if tr:
            bas = {"onde": "önde oynuyor", "derin": "derin blokta bekliyor", "orta": "orta blokta oynuyor"}[b]
            metin = (f"{ad} {bas}: dokunuşların %{ek(onde, 'si')} hücum üçte birinde, "
                     f"%{ek(kendi, 'si')} kendi üçte birinde.")
        else:
            bas = {"onde": "play high", "derin": "sit in a deep block", "orta": "play in a mid block"}[b]
            metin = f"{ad} {bas}: {onde}% of touches in the final third, {kendi}% in their own third."
        return {"text": metin, "link": link}

    if konu == "oyun_kurucu":
        kurucu, digerleri = _oyun_kurucu(r.get("playmakers"))
        if kurucu is None:
            return {"text": (f"{ad} için maç başı istatistik yok." if tr else f"No per-match stats for {ad}."),
                    "link": link}
        sonra = ", ".join(p["name"] for p in digerleri[:2])
        poz = ondalik(kurucu.get("chances_created"), dil, 1)
        belirgin = kurucu["pass_share"] >= OYUN_KURUCU_PAY
        if tr:
            sayilar = f"pasların %{ek(kurucu['pass_share'], 'si')}, 90 dakikada {poz} pozisyon"
            metin = (f"{ad} oyununu {kurucu['name']} kuruyor: {sayilar}." if belirgin else
                     f"{ek(ad, 'de')} belirgin bir oyun kurucu yok; pas en çok {ek(kurucu['name'], 'den')} "
                     f"geçiyor ({sayilar}).") + (f" Sonra: {sonra}." if sonra else "")
        else:
            sayilar = f"{kurucu['pass_share']}% of passes, {poz} chances created per 90"
            metin = (f"{kurucu['name']} runs {ad}'s game: {sayilar}." if belirgin else
                     f"{ad} have no clear playmaker; most passes go through {kurucu['name']} ({sayilar}).")
            metin += f" Next: {sonra}." if sonra else ""
        return {"text": metin, "link": link}

    # zayıf halka
    zayif = r.get("weak_links") or []
    if not zayif:
        return {"text": (f"{ad} için ligindeki aynı mevkideki oyunculara göre belirgin bir zayıf halka yok." if tr
                         else f"No clear weak link at {ad} compared with same-position players in their league."),
                "link": link}
    liste = ", ".join(f"{z['name']} ({ZAYIF_SINYAL[dil].get(z['signal'], z['signal'])}, "
                      f"{'yüzdelik' if tr else 'percentile'} {z['percentile']})" for z in zayif)
    return {"text": (f"{ek(ad, 'in')} zayıf halkaları: {liste}." if tr else f"Weak links at {ad}: {liste}."),
            "link": link}


def _oyun_ozeti(play, dil):
    """Genel takım cevabının sonuna tek satır: ağırlıklı kanat, blok, oyun kurucu (veri olmayan parça atlanır).
    Diziliş yazılmaz: cevabın başında "en çok kullandığı diziliş" zaten var, muhtemel 11'inki onunla çelişebilir."""
    if not play or not play.get("ok"):
        return ""
    tr = dil == "tr"
    parcalar = []
    if z := play.get("zones"):
        yon = _kanat_yonu(z["lanes"]["left"], z["lanes"]["right"])
        parcalar.append({"sol": "sol kanat ağırlıklı", "sag": "sağ kanat ağırlıklı", None: "kanatları dengeli"}[yon] if tr
                        else {"sol": "left-leaning", "sag": "right-leaning", None: "balanced across the flanks"}[yon])
        b = _blok(z["thirds"]["final"], z["thirds"]["own"])
        parcalar.append({"onde": "önde oynuyor", "derin": "derin blokta", "orta": "orta blokta"}[b] if tr
                        else {"onde": "plays high", "derin": "sits deep", "orta": "mid block"}[b])
    kurucu, _ = _oyun_kurucu(play.get("playmakers"))
    if kurucu and kurucu["pass_share"] >= OYUN_KURUCU_PAY:
        parcalar.append(f"oyunu {kurucu['name']} kuruyor" if tr else f"{kurucu['name']} runs the game")
    elif kurucu:
        parcalar.append("belirgin oyun kurucu yok" if tr else "no clear playmaker")
    if not parcalar:
        return ""
    return ("Oyun yapısı: " if tr else "Playing style: ") + ", ".join(parcalar) + "."


def _mac_satiri(m, dil):
    tr = dil == "tr"
    parca = [tarih(m["date"], dil), f"{int(m['minutes'] or 0)} {'dk' if tr else 'min'}"]
    if m.get("rating") is not None:
        parca.append(f"{'reyting' if tr else 'rating'} {ondalik(m['rating'], dil, 1)}")
    if m.get("goals"):
        parca.append(f"{int(m['goals'])} gol" if tr else _say(int(m["goals"]), "goal", "goals"))
    if m.get("assists"):
        parca.append(f"{int(m['assists'])} asist" if tr else _say(int(m["assists"]), "assist", "assists"))
    return " · ".join(parca)


def _kosu(r, dil, ad, link):
    """Oyuncunun son maçtaki koşusu, son maçlar ve son 12 ayın 90 dk koşusu / en yüksek hızı."""

    tr, son, fiz = dil == "tr", r.get("physical") or [], r.get("physical_profile") or {}
    if not son and not fiz:
        return {"text": (f"{ad} için koşu verisi yok. " if tr else f"No running data for {ad}. ") + KOSU_YOK[dil], "link": link}
    if not r.get("physical_current", True):
        metin = (f"{ad} şu an koşu verisi olan bir ligde oynamıyor. " if tr
                 else f"{ad} doesn't currently play in a league with running data. ") + KOSU_YOK[dil]
        if son:
            m = son[0]
            metin += (f" Premier Lig'deki son maçı ({tarih(m['date'], dil)}, {m.get('opponent') or '—'}): "
                      f"{fiziksel_metin('distance', m['distance'], dil)}." if tr else
                      f" Last Premier League match ({tarih(m['date'], dil)}, {m.get('opponent') or '—'}): "
                      f"{fiziksel_metin('distance', m['distance'], dil)}.")
        return {"text": metin, "link": link}
    parca = []
    if son:
        m = son[0]
        hiz_metni = fiziksel_metin("top_speed", m.get("top_speed"), dil)
        hiz = "" if hiz_metni is None else (f", en yüksek hız {hiz_metni}" if tr else f", top speed {hiz_metni}")
        km = fiziksel_metin("distance", m["distance"], dil)
        sprint = int(m.get("sprints") or 0)
        parca.append(f"{ad} koşu verisi olan son maçında ({tarih(m['date'], dil)}, {m.get('opponent') or '—'}, {int(m['minutes'] or 0)} dk) "
                     f"{km} koştu, {sprint} sprint{hiz}." if tr else
                     f"In their last match with running data ({tarih(m['date'], dil)}, {m.get('opponent') or '—'}, {int(m['minutes'] or 0)} min) "
                     f"{ad} covered {km} with {_say(sprint, 'sprint')}{hiz}.")
    d, h = fiz.get("distance") or {}, fiz.get("top_speed") or {}
    if d.get("p90") is not None:
        dilim = ""
        if d.get("percentile") is not None:
            dilim = (f" (liginde aynı mevkide yüzdelik {d['percentile']})" if tr
                     else f" (percentile {d['percentile']} in their league and position)")
        hiz = ""
        if h.get("value") is not None:
            hiz = (f"; en yüksek hızı {fiziksel_metin('top_speed', h['value'], dil)}" if tr
                   else f"; top speed {fiziksel_metin('top_speed', h['value'], dil)}")
        km = fiziksel_metin("distance", d["p90"], dil)
        parca.append(f"Son 12 ayda 90 dakikada {km} koşuyor{dilim}{hiz}." if tr
                     else f"Over the last 12 months: {km} per 90{dilim}{hiz}.")
    satirlar = []
    for m in son:
        hiz_metni = fiziksel_metin("top_speed", m.get("top_speed"), dil)
        satirlar.append({"label": tarih(m["date"], dil),
                         "detail": f"{m.get('opponent') or '—'}: {fiziksel_metin('distance', m['distance'], dil)}, "
                                   f"{int(m.get('sprints') or 0)} sprint" + ("" if hiz_metni is None else f", {hiz_metni}")})
    return {"text": " ".join(parca), "items": satirlar, "link": link}


def _mac_profili(r, dil, konu, soru):
    p, prof = r["player"], r.get("profile") or {}
    ad, tr = p["name"], dil == "tr"
    link = f"/oyuncular/{p['id']}"

    if konu == "saha":
        o = r.get("heat_summary")
        if not o:
            return {"text": (f"Bu ligde FotMob ısı haritası yayınlamıyor; {ad} için saha bölgesi çıkarılamıyor." if tr
                             else f"FotMob doesn't publish heatmaps for this league, so I can't tell where {ad} plays."),
                    "link": link}
        serit = max(("left", "center", "right"), key=lambda k: o["lanes"][k])
        pay, onde = o["lanes"][serit], o["thirds"]["final"]
        donem = {"season": ("bu sezon", "this season"), "last5": ("son 5 maçta", "in the last 5 matches")}[r["heat_window"]]
        if tr:
            yer = {"left": "sol kanat", "center": "merkez", "right": "sağ kanat"}[serit]
            metin = (f"{ad} {donem[0]} {yer} ağırlıklı oynuyor (%{pay}); dokunuşlarının %{ek(onde, 'si')} "
                     f"hücum üçte birinde.")
        else:
            yer = {"left": "the left", "center": "the centre", "right": "the right"}[serit]
            metin = f"{ad} plays mostly on {yer} {donem[1]} ({pay}%); {onde}% of their touches are in the final third."
        return {"text": metin, "link": link}

    if konu == "kosu":
        return _kosu(r, dil, ad, link)

    if konu == "form":
        son = r.get("recent") or []
        if not son:
            return {"text": (f"{ad} için maç başı istatistik yok." if tr else f"No per-match stats for {ad}."),
                    "link": link}
        satirlar = "; ".join(_mac_satiri(m, dil) for m in son)
        return {"text": (f"{ek(ad, 'in')} son {len(son)} maçı: {satirlar}." if tr
                         else f"Last {_say(len(son), 'match', 'matches')} for {ad}: {satirlar}."), "link": link}

    # yüzdelik (konu "yuzdelik" ya da belirsiz)
    if not (prof.get("coverage") or {}).get("stats"):
        return {"text": (f"{ad} için maç başı istatistik yok." if tr else f"No per-match stats for {ad}."), "link": link}
    tum = {s["key"]: s for g in prof.get("groups") or [] for s in g["stats"] if s["key"] in MAC_STAT[dil]}
    istenen = []
    for anahtarlar in mac_istenen(soru):
        istenen += [k for k in anahtarlar if k in tum and k not in istenen]
    zayif_soru = not istenen and bool(re.search(ZAYIF_SORU, soru or ""))
    if zayif_soru:
        # En düşük yüzdelikler. Kalecinin zayıf yönü orta sayısı değil: yalnız kalecilik istatistiklerine bakılır
        havuz = tum
        if prof.get("position_group") == "GK":
            havuz = {s["key"]: s for g in prof.get("groups") or [] if g.get("key") == "goalkeeping"
                     for s in g["stats"] if s["key"] in tum}
        istenen = [k for k, s in sorted(havuz.items(), key=lambda kv: kv[1].get("percentile") or 0)
                   if s.get("percentile") is not None][:4]
    if not istenen:
        istenen = [k for k, _ in sorted(tum.items(), key=lambda kv: -(kv[1].get("percentile") or 0))[:4]]
    yeterli = (prof.get("minutes") or 0) >= (prof.get("min_minutes") or 0)

    def satir(k):
        s = tum[k]
        deger = ondalik(s.get("p90"), dil, 1)
        if tr:
            ek_ = f" (liginde aynı mevkide yüzdelik {s['percentile']})" if yeterli and s.get("percentile") is not None else ""
            return f"{MAC_STAT[dil][k]}: 90 dk'da {deger}{ek_}"
        ek_ = (f" (percentile {s['percentile']} among same-position players in the league)"
               if yeterli and s.get("percentile") is not None else "")
        return f"{MAC_STAT[dil][k]}: {deger} per 90{ek_}"

    bas = f"{ad} ({prof.get('competition_name')}, {prof.get('season_label')}): "
    if zayif_soru and yeterli:                       # az dakikada "zayıf" iddiası yapılmaz, sayılar yalnız gösterilir
        bas = (f"{ad} ({prof.get('competition_name')}, {prof.get('season_label')}), liginde aynı mevkidekilere göre "
               "en zayıf olduğu alanlar: " if tr else
               f"{ad} ({prof.get('competition_name')}, {prof.get('season_label')}), weakest areas compared with "
               "same-position players in the league: ")
    metin = bas + "; ".join(satir(k) for k in istenen) + "."
    if not yeterli:
        metin += (f" Yüzdelik için en az {prof.get('min_minutes')} dakika gerekiyor (şu an {int(prof.get('minutes') or 0)} dk)."
                  if tr else f" Percentiles need at least {prof.get('min_minutes')} minutes (currently {int(prof.get('minutes') or 0)}).")
    return {"text": metin, "link": link}


def _olcum_cumleleri(o, metrics, dil):
    """Bir maç grubunun istenen ölçütleri: yalnız verisi olan sayılar yazılır; yoksa "yok" denir, uydurulmaz."""

    tr, c = dil == "tr", []
    if "record" in metrics:
        c.append(f"{o['w']} galibiyet, {o['d']} beraberlik, {o['l']} mağlubiyet, {o['points']} puan; {o['goals_for']} attı, {o['goals_against']} yedi." if tr
                 else f"{_say(o['w'], 'win')}, {_say(o['d'], 'draw')}, {_say(o['l'], 'loss', 'losses')}, {_say(o['points'], 'point')}; {o['goals_for']} scored, {o['goals_against']} conceded.")
    if "defense" in metrics:
        xg = f" Rakiplerin maç başına xG'si {ondalik(o['xg_against_avg'], dil)}." if tr and o["xg_against_avg"] is not None else \
            f" Opponents' xG per match: {ondalik(o['xg_against_avg'], dil)}." if o["xg_against_avg"] is not None else ""
        c.append(f"{o['goals_against']} gol yedi, {o['clean_sheets']} maçta gol yemedi.{xg}" if tr
                 else f"{o['goals_against']} conceded, {o['clean_sheets']} clean sheets.{xg}")
    if "attack" in metrics:
        xg = f", maç başına {ondalik(o['xg_for_avg'], dil)} xG" if tr and o["xg_for_avg"] is not None else \
            f", {ondalik(o['xg_for_avg'], dil)} xG per match" if o["xg_for_avg"] is not None else ""
        sut = f", maç başına {ondalik(o['shots_for_avg'], dil, 1)} şut" if tr and o["shots_for_avg"] is not None else \
            f", {ondalik(o['shots_for_avg'], dil, 1)} shots per match" if o["shots_for_avg"] is not None else ""
        c.append(f"{o['goals_for']} gol attı{xg}{sut}." if tr else f"{o['goals_for']} scored{xg}{sut}.")
    if "shots" in metrics:
        if o["shots_for_avg"] is None:
            c.append("Şut verisi yok." if tr else "No shot data.")
        else:
            rakip = f", rakipleri {ondalik(o['shots_against_avg'], dil, 1)}" if tr and o["shots_against_avg"] is not None else \
                f", opponents {ondalik(o['shots_against_avg'], dil, 1)}" if o["shots_against_avg"] is not None else ""
            veri = f" (şut verisi olan {o['shots_matches']} maç)" if tr else f" ({_say(o['shots_matches'], 'match', 'matches')} with shot data)"
            c.append(f"Maç başına {ondalik(o['shots_for_avg'], dil, 1)} şut, toplam {o['shots_for_total']}{rakip}{veri}." if tr
                     else f"{ondalik(o['shots_for_avg'], dil, 1)} shots per match, {o['shots_for_total']} in total{rakip}{veri}.")
    if "fouls" in metrics:
        if o["fouls_avg"] is None:
            c.append("Faul verisi yok." if tr else "No foul data.")
        else:
            c.append(f"Maç başına {ondalik(o['fouls_avg'], dil, 1)} faul yaptı, rakipleri {ondalik(o['fouls_against_avg'], dil, 1)}; "
                     f"iki takımın faullerinin %{ek(o['foul_share'], 'si')} bu takımın (faul verisi olan {o['foul_matches']} maç)." if tr
                     else f"{ondalik(o['fouls_avg'], dil, 1)} fouls per match, opponents {ondalik(o['fouls_against_avg'], dil, 1)}; "
                          f"{o['foul_share']}% of all fouls in these games ({_say(o['foul_matches'], 'match', 'matches')} with foul data).")
    if "cards" in metrics:
        c.append(f"{o['yellow_cards']} sarı, {o['red_cards']} kırmızı kart." if tr
                 else f"{o['yellow_cards']} yellow and {o['red_cards']} red cards.")
    if "comebacks" in metrics:
        if not o["comeback_matches"]:
            c.append("Bu maçlarda gol sırası verisi yok." if tr else "No goal-order data for these matches.")
        else:
            c.append(f"Geriye düşüp kazandığı maç: {o['comeback_wins']} (gol sırası bilinen {o['comeback_matches']} maç)." if tr
                     else f"Comeback wins: {o['comeback_wins']} ({_say(o['comeback_matches'], 'match', 'matches')} with known goal order).")
    if "possession" in metrics:
        c.append(("Topa sahip olma verisi yok." if tr else "No possession data.") if o["possession_avg"] is None else
                 (f"Ortalama %{ondalik(o['possession_avg'], dil, 1)} topa sahip oldu." if tr
                  else f"Average possession {ondalik(o['possession_avg'], dil, 1)}%."))
    if "running" in metrics:
        k = o.get("running")
        if not k:
            c.append(KOSU_YOK[dil])
        else:
            km, sprint = ondalik(k["km_per_match"], dil, 1), ondalik(k["sprints_per_match"], dil, 0)
            c.append(f"Maç başına {km} km koşuyor, ligde {k['league_teams']} takım arasında {k['rank']}. sırada; "
                     f"maç başına {sprint} sprint ({k['season_label']}, koşu verisi olan {k['matches']} maç)." if tr else
                     f"{km} km per match, {_sirali(k['rank'])} of {k['league_teams']} in the league; {sprint} sprints per match "
                     f"({k['season_label']}, {_say(k['matches'], 'match', 'matches')} with running data).")
    if "xg" in metrics:
        if o["xg_for_avg"] is None:
            c.append("xG verisi yok." if tr else "No xG data.")
        else:
            c.append(f"Maç başına {ondalik(o['xg_for_avg'], dil)} xG, rakipleri {ondalik(o['xg_against_avg'], dil)} (xG verisi olan {o['xg_matches']} maç)." if tr
                     else f"{ondalik(o['xg_for_avg'], dil)} xG per match, opponents {ondalik(o['xg_against_avg'], dil)} "
                          f"({_say(o['xg_matches'], 'match', 'matches')} with xG data).")
    return c


def _takim_olcum(r, dil):
    tr, k, s, o, m = dil == "tr", r["club"], r["scope"], r["totals"], r["metrics"]
    saha_tr = {"home": "evindeki ", "away": "deplasmandaki "}.get(s["venue"], "")
    saha_en = {"home": " at home", "away": " away"}.get(s["venue"], "")
    if s.get("season_label"):
        bas = (f"{k['name']} {s['season_label']} sezonunda ligde {saha_tr}{o['matches']} maçta:" if tr
               else f"{k['name']} in {s['season_label']}, {_say(o['matches'], 'league match', 'league matches')}{saha_en}:")
    else:
        bas = (f"{k['name']} {saha_tr}son {o['matches']} maçta:" if tr
               else f"{k['name']}, last {_say(o['matches'], 'match', 'matches')}{saha_en}:")
    parcalar = [bas]

    if "rank" in m:
        if r.get("rank"):
            z = r["rank"]
            parcalar.append(f"{z['teams']} takım arasında {z['rank']}. sırada, {z['played']} maçta {z['points']} puan "
                            "(maç sonuçlarından hesapladım; puan silme cezaları dahil değil)." if tr else
                            f"{_sirali(z['rank'])} of {z['teams']} teams, {z['points']} points from {z['played']} matches "
                            "(calculated from results; points deductions not included).")
        else:
            parcalar.append("Sıralamayı hesaplayamadım: bu dönem için lig tablosu verisi yok." if tr
                            else "I couldn't work out the position: no league table data for this period.")

    diger = [x for x in m if x not in ("rank", "running")]     # koşu dönem/saha süzmesiz: aşağıda ayrı cümle
    if s["venue"] == "both" and "home" in r:
        for ad_tr, ad_en, alan in (("Evde", "Home", "home"), ("Deplasmanda", "Away", "away")):
            parcalar.append(f"{ad_tr if tr else ad_en} ({_say(r[alan]['matches'], 'maç', 'maç') if tr else _say(r[alan]['matches'], 'match', 'matches')}): "
                            + " ".join(_olcum_cumleleri(r[alan], diger, dil)))
        ev, dep = r["home"].get("xg_for_avg"), r["away"].get("xg_for_avg")
        if "xg" in diger and ev is not None and dep is not None:
            parcalar.append(f"Maç başına xG farkı {ondalik(abs(ev - dep), dil)}." if tr else f"The xG gap per match is {ondalik(abs(ev - dep), dil)}.")
    else:
        parcalar += _olcum_cumleleri(o, diger, dil)
    if "running" in m:
        (kosu,) = _olcum_cumleleri(o, ["running"], dil)
        if s["venue"] or s.get("season") is not None:
            kosu += (" (Koşuya dönem/saha süzmesi uygulanmadı: koşu verisi olan son sezonun tamamı.)" if tr
                     else " (No period/venue filter applied to running: whole latest season with running data.)")
        if not diger and "rank" not in m:           # yalnız koşu soruldu: "son 10 maçta" başlığı yanıltmasın
            parcalar = [f"{k['name']}:"]
        parcalar.append(kosu)
    cevap = {"text": " ".join(parcalar), "link": f"/rakip?rakip={k['id']}"}
    if "results" in m and r.get("matches"):
        ev, dep = ("Ev", "Dep") if tr else ("Home", "Away")
        cevap["items"] = [{"label": tarih(x["date"], dil), "detail": f"{ev if x['is_home'] else dep}, {x['opponent']}: {x['gf']}-{x['ga']}"}
                          for x in r["matches"]]
    return cevap


LIDER_ADI = {"tr": {"goals": "gol", "assists": "asist", "total_shots": "şut", "fouls": "faul", "minutes": "dakika", "chances_created": "gol şansı yaratma",
                    "tackles": "top çalma", "xg": "xG", "xa": "xA", "recoveries": "top kazanma", "touches_opp_box": "ceza sahasında dokunuş",
                    "cards": "kart", "injuries": "sakatlık", "rating": "ortalama reyting",
                    "distance": "toplam koşu", "sprints": "sprint", "top_speed": "en yüksek hız"},
             "en": {"goals": "goals", "assists": "assists", "total_shots": "shots", "fouls": "fouls", "minutes": "minutes", "chances_created": "chances created",
                    "tackles": "tackles", "xg": "xG", "xa": "xA", "recoveries": "recoveries", "touches_opp_box": "box touches",
                    "cards": "cards", "injuries": "injuries", "rating": "average rating",
                    "distance": "total distance", "sprints": "sprints", "top_speed": "top speed"}}


def _takim_kosu_siralamasi(r, dil):
    tr, liste = dil == "tr", r["teams"]
    bas = liste[0]
    km = ondalik(bas["km_per_match"], dil, 1)
    metin = (f"{r['league_name']} {r['season_label']}: maç başına en çok koşan takım {bas['name']} ({km} km)." if tr
             else f"{r['league_name']} {r['season_label']}: {bas['name']} cover the most ground ({km} km per match).")
    if r.get("note") == "only_premier_league":
        metin += " " + KOSU_YOK[dil]
    satirlar = [{"label": f"{i}. {t['name']}",
                 "detail": f"{ondalik(t['km_per_match'], dil, 1)} km / maç ({t['matches']} maç)" if tr
                 else f"{ondalik(t['km_per_match'], dil, 1)} km per match ({_say(t['matches'], 'match', 'matches')})"}
                for i, t in enumerate(liste, 1)]
    return {"text": metin, "items": satirlar}


def _takim_liderleri(r, dil):
    tr, ad, olcut = dil == "tr", r["club"]["name"], LIDER_ADI[dil].get(r["metric"], r["metric"])
    liste = r["leaders"]
    donem = (f" ({r['season_label']} ligi)" if tr else f" ({r['season_label']} league)") if r.get("season_label") else \
        (" (son 3 yıl, şu anki kadro)" if tr else " (last 3 years, current squad)") if r["metric"] == "injuries" else ""
    if not liste:
        return {"text": (f"{ad} için {olcut} verisi yok." if tr else f"No {olcut} data for {ad}.")}
    if r["metric"] in ("distance", "top_speed"):            # metre → km, hız km/sa
        liste = [{**x, "value_text": fiziksel_metin(r["metric"], x["value"], dil)} for x in liste]
    bas = liste[0]
    metin = (f"{ad}{donem}: {olcut} sıralamasında {bas['name']} önde ({(bas.get('value_text') or _kisa_sayi(bas['value'], dil))})." if tr
             else f"{ad}{donem}: {bas['name']} leads for {olcut} ({(bas.get('value_text') or _kisa_sayi(bas['value'], dil))}).")
    if r["metric"] == "injuries":
        satirlar = [{"label": x["name"], "detail": f"{_kisa_sayi(x['value'], dil)} sakatlık, {x['minutes']} gün" if tr
                     else f"{_kisa_sayi(x['value'], dil)} injuries, {x['minutes']} days"} for x in liste]
    else:
        satirlar = [{"label": x["name"], "detail": f"{(x.get('value_text') or _kisa_sayi(x['value'], dil))} ({x['matches']} maç, {x['minutes']} dk)" if tr
                     else f"{(x.get('value_text') or _kisa_sayi(x['value'], dil))} ({_say(x['matches'], 'match', 'matches')}, {x['minutes']} min)"} for x in liste]
    return {"text": metin, "items": satirlar}


def _takimlar_arasi(r, dil):
    tr, a, b, maclar = dil == "tr", r["club_a"]["name"], r["club_b"]["name"], r["matches"]
    if not maclar:
        return {"text": f"{a} ile {b} arasında maç kaydı yok." if tr else f"No match records between {a} and {b}."}
    metin = (f"{a} ile {b} arasındaki son {len(maclar)} maç: {a} {r['wins_a']} galibiyet, {r['draws']} beraberlik, {b} {r['wins_b']} galibiyet." if tr
             else f"Last {_say(len(maclar), 'match', 'matches')} between {a} and {b}: {a} {r['wins_a']} wins, {r['draws']} draws, {b} {r['wins_b']} wins.")
    return {"text": metin, "items": [{"label": tarih(m["date"], dil), "detail": f"{m['home']} {m['home_goals']}-{m['away_goals']} {m['away']}"} for m in maclar]}


def _takimlari_karsilastir(r, dil):
    tr = dil == "tr"
    a, b = r["a"]["club"]["name"], r["b"]["club"]["name"]
    oa, ob = r["a"]["totals"], r["b"]["totals"]

    def satir(ad_tr, ad_en, alan, basamak=None):
        x, y = oa.get(alan), ob.get(alan)
        if x is None or y is None:
            return None
        fmt = (lambda d: ondalik(d, dil, basamak)) if basamak is not None else str
        return {"label": ad_tr if tr else ad_en, "detail": f"{a} {fmt(x)}, {b} {fmt(y)}"}

    satirlar = [satir("Maç", "Matches", "matches"), satir("Puan", "Points", "points"), satir("Galibiyet", "Wins", "w"),
                satir("Attığı gol", "Goals for", "goals_for"), satir("Yediği gol", "Goals against", "goals_against"),
                satir("Gol yemediği maç", "Clean sheets", "clean_sheets"), satir("Maç başına xG", "xG per match", "xg_for_avg", 2),
                satir("Maç başına rakip xG", "Opponent xG per match", "xg_against_avg", 2),
                satir("Maç başına şut", "Shots per match", "shots_for_avg", 1), satir("Topa sahip olma", "Possession", "possession_avg", 1)]
    donem = r.get("season_label") or ""
    return {"text": f"{a} ve {b}, {donem} ligi karşılaştırması:" if tr else f"{a} and {b}, {donem} league comparison:",
            "items": [s for s in satirlar if s]}


def _deger_gecmisi(r, dil):
    p, tr = r["player"], dil == "tr"
    if not r.get("changes"):
        return {"text": (f"{ek(p['name'], 'in')} değer geçmişi yok." if tr else f"No value history for {p['name']}."), "link": _oyuncu_link(p)}
    tepe = r["peak"]
    metin = (f"{ek(p['name'], 'in')} piyasa değeri şu an {euro(p.get('market_value_eur'), dil)}; en yüksek {euro(tepe['value'], dil)} ({tepe['date'][:7]})." if tr
             else f"{p['name']}'s market value is {euro(p.get('market_value_eur'), dil)}; peak {euro(tepe['value'], dil)} ({tepe['date'][:7]}).")
    return {"text": metin, "items": [{"label": s["date"][:7], "detail": euro(s["value"], dil)} for s in r["changes"]], "link": _oyuncu_link(p)}


def _sirali(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _oyuncu_kartlari(r, dil):
    p = r["player"]
    if not r["matches"]:
        return {"text": (f"{ek(p['name'], 'in')} takip ettiğimiz maçlarda kart verisi yok." if dil == "tr"
                         else f"No card data for {p['name']} in the matches we track."), "link": _oyuncu_link(p)}
    bas, son = r["since"][:7], r["until"][:7]
    return {"text": (f"{p['name']} takip ettiğimiz {r['matches']} maçta ({bas} – {son}) {r['red']} kırmızı, {r['yellow']} sarı kart gördü."
                     if dil == "tr" else
                     f"{p['name']}: {r['red']} red and {r['yellow']} yellow cards in {_say(r['matches'], 'match', 'matches')} we track ({bas} – {son})."),
            "link": _oyuncu_link(p)}


MEVKI_ADI = {"Keeper": "kaleci", "Center Back": "stoper", "Left Back": "sol bek", "Right Back": "sağ bek",
             "Left Wing-Back": "sol kanat bek", "Right Wing-Back": "sağ kanat bek", "Defensive Midfielder": "ön libero",
             "Central Midfielder": "merkez orta saha", "Attacking Midfielder": "on numara", "Left Midfielder": "sol orta saha",
             "Right Midfielder": "sağ orta saha", "Left Winger": "sol kanat", "Right Winger": "sağ kanat", "Striker": "santrfor"}


def _oyuncu_mevkileri(r, dil):
    p, liste = r["player"], r["positions"]
    if not liste:
        return {"text": (f"{ek(p['name'], 'in')} mevki verisi yok." if dil == "tr" else f"No position data for {p['name']}."),
                "link": _oyuncu_link(p)}
    if dil == "tr":
        return {"text": f"{p['name']} {len(liste)} farklı mevkide oynadı (takip ettiğimiz maçların toplamı; sezona göre ayıramıyorum):",
                "items": [{"label": MEVKI_ADI.get(m["label"], m["label"]), "detail": f"{m['matches']} maç"} for m in liste],
                "link": _oyuncu_link(p)}
    return {"text": f"{p['name']} has played in {len(liste)} positions (all matches we track; I can't split them by season):",
            "items": [{"label": m["label"], "detail": _say(m["matches"], "match", "matches")} for m in liste], "link": _oyuncu_link(p)}


def _oyuncu_transferleri(r, dil):
    p, liste, tr = r["player"], r["transfers"], dil == "tr"
    if not liste:
        return {"text": (f"{ek(p['name'], 'in')} transfer kaydı yok." if tr else f"No transfer records for {p['name']}."), "link": _oyuncu_link(p)}

    def bedel(t):
        if t["fee_eur"] is None:
            return "bedel bilinmiyor" if tr else "fee unknown"
        return euro(t["fee_eur"], dil) if t["fee_eur"] > 0 else ("bedel yok (serbest, kiralık ya da dönüş)" if tr else "no fee (free, loan or return)")

    bedelli = next((t for t in liste if t["fee_eur"]), None)
    son_kayit = liste[0]["date"][:7]
    if bedelli:
        metin = (f"{ek(p['name'], 'in')} son bedelli transferi: {bedelli['from']} → {bedelli['to']}, {euro(bedelli['fee_eur'], dil)} "
                 f"({bedelli['date'][:4]}). Verideki son kayıt {son_kayit}; daha yeni bir transfer görünmeyebilir." if tr else
                 f"{p['name']}'s latest transfer with a fee: {bedelli['from']} → {bedelli['to']}, {euro(bedelli['fee_eur'], dil)} "
                 f"({bedelli['date'][:4]}). Our latest record is {son_kayit}; a newer move may be missing.")
    else:
        metin = (f"{ek(p['name'], 'in')} verimizde bedelli transfer kaydı yok." if tr else f"No transfer with a fee on record for {p['name']}.")
    return {"text": metin, "link": _oyuncu_link(p),
            "items": [{"label": f"{t['from']} → {t['to']}", "detail": f"{t['date'][:7]}, {bedel(t)}"} for t in liste]}


KAPSAM_NOTU = {"tr": "Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu. ",
               "en": "I can't give the exact measure you asked for; this is the closest data I have. "}


SAYI_ISTEGI = r"\bkac\w*\b|\byuzde\w*|\boran\w*|ne kadar|\bsayisi\b|how many|how much|percent\w*"
# Genel özetlerin zaten verdiği sayılar: bunları soran soruya not gerekmez
TAKIM_OZETI_CEVAPLAR = r"\bgol\w*|\bmac\w*|\bkazan\w*|\byedi\w*|\bgoals?\b|\bmatch\w*|\bwin\w*"
OYUNCU_OZETI_CEVAPLAR = r"\bgol\w*|\basist\w*|\bmac\w*|\bdakika\w*|\bistatisti\w*|\bgoals?\b|\bassist\w*|\bmatch\w*|\bminute\w*|\bstat\w*"


# Bir ölçümü belirli bir duruma göre ayıramıyoruz: "3. bölgede", "baskı altında", "ilk 5 saniyede"
OLCULEMEYEN_NITELIK = r"\bbolge\w*|\bbaski altinda\b|under pressure|\bsaniye\w*|\bceza sahasi dis\w*|\b(?:on|arka) direk\w*"
SAKATLIK_OZEL = r"\byogun\w*|\bfikstur\w*|\bfiziksel\b|\btekrar\w*|\bdakika\w*"


def _kapsam_disi(c, soru):
    """Cevap genel özete düştü ve soruda karşılanmayan bir istek var. Cevabı engellemez, yalnız not ekler;
    yanlış alarmın zararı az, haber vermeden yanlış cevap vermenin zararı çok."""

    arac, e = c.get("tool"), c.get("entities") or {}
    kelime = e.get("uncovered_words")
    sayi_soruluyor = re.search(SAYI_ISTEGI, soru or "") is not None
    if arac == "player_injuries":
        return bool(kelime) or re.search(SAKATLIK_OZEL, soru or "") is not None
    if arac == "player_goals":                  # "skoru kilitleyen" gibi tanımı olmayan istek
        return bool(kelime)
    if arac == "compare_players":               # sorulan istatistik gösterildiyse not gerekmez
        istenen = bool(istenenler(soru, ISTENEN_STAT))
        veri = bool(_istenen_kiyas((c.get("result") or {}).get("players") or [], soru))
        return bool(kelime) or (istenen and not veri) or re.search(OLCULEMEYEN_NITELIK, soru or "") is not None
    if arac in ("player_stats", "team_analysis") and re.search(OLCULEMEYEN_NITELIK, soru or ""):
        return True
    if arac == "team_metrics":                  # istenen sayılar verildi; baskı yoğunluğunu ölçen veri yok
        return bool(kelime) or re.search(r"\bbaski\w*|\bpres\w*|\bpress\w*", soru or "") is not None
    if arac == "team_analysis" and takimda_oyuncu_soruluyor(soru) and takim_olcutleri(soru):
        return True
    # Sayı isteniyor, ama genel özet o sayıyı içermiyor (kelimeler tanıdık olsa bile)
    if arac == "team_analysis" and sayi_soruluyor and not e.get("aspects") and e.get("minute_from") is None \
            and not re.search(TAKIM_OZETI_CEVAPLAR, soru):
        return True
    if arac == "player_stats" and sayi_soruluyor and not istenenler(soru, ISTENEN_STAT) \
            and not re.search(OYUNCU_OZETI_CEVAPLAR, soru):
        return True
    if arac == "tactics":
        return bool(kelime) and (c.get("params") or {}).get("mode") != "card"
    return arac in ("player_stats", "team_analysis") and bool(kelime)


def cevapla(c, dil="tr", soru=""):
    """c: asistan.Cevap.to_dict(). soru: normalleştirilmiş soru (istenen istatistikleri bulmak için)."""

    dil = dil if dil in ("tr", "en") else "tr"
    durum, niyet, r, e = c["status"], c["intent"], c.get("result") or {}, c.get("entities") or {}
    oneriler = ORNEKLER[dil][:3]

    if durum == "untracked_league":
        lig = e["untracked_league"]
        return {"text": (f"{lig} takip ettiğimiz ligler arasında değil, bu yüzden oradan liste veremem. Takip ettiklerim: büyük 5 lig, "
                         "Süper Lig ve TFF 1. Lig, Avrupa 2. ligleri, Balkan ligleri ve Güney Amerika." if dil == "tr" else
                         f"{lig} isn't among the leagues we track, so I can't list players from it. We track the big five leagues, "
                         "the Turkish top two divisions, European second tiers, Balkan leagues and South America.")}
    if durum == "no_rule":
        return {"text": ("Kural kitabımda bu senaryoya özel kuralım yok, bu yüzden genel öneri sıralamak istemiyorum. Rakip takımı yazarsan "
                         "ona göre hazırlık önerileri, bir diziliş yazarsan o dizilişin bilgi kartını verebilirim." if dil == "tr" else
                         "I have no rule for this scenario, so I won't list generic advice. Name the opponent and I can suggest how to "
                         "prepare, or name a formation and I can show its notes."), "suggestions": oneriler}
    if durum == "list_refused":
        eksik = ", ".join(_uygulanamayan_istekler(e, soru, dil))
        return {"text": (f"Şu isteğe göre süzemiyorum: {eksik}. Yalnız mevkiye göre binlerce oyuncu listelemek işine yaramaz; "
                         "lig, yaş ya da bütçe eklersen listeyi daraltabilirim." if dil == "tr" else
                         f"I can't filter by: {eksik}. Listing thousands of players by position alone won't help; "
                         "add a league, age or budget and I can narrow it down."), "suggestions": oneriler}
    if durum == "unclear":
        secenek = [NIYET_ADI[dil][n] for n, _ in [(niyet, c["confidence"])] + c["alternatives"][:1]]
        return {"text": (f"Tam anlayamadım. Şunlardan birini mi soruyorsun: {secenek[0]} ya da {secenek[1]}?" if dil == "tr"
                         else f"I'm not sure I understood. Did you mean {secenek[0]} or {secenek[1]}?"),
                "suggestions": oneriler}
    if durum == "ambiguous":
        sorun = next(p for p in e["problems"] if p["reason"] == "ambiguous")
        return {"text": (f"\"{sorun['query']}\" ile birden çok oyuncu eşleşti. Hangisini kastettin?" if dil == "tr"
                         else f"\"{sorun['query']}\" matches more than one player. Which one did you mean?"),
                "choices": [{"query": sorun["query"], "id": a["id"], "label": f"{a['name']} ({a.get('club') or '—'})"}
                            for a in sorun["candidates"]]}
    if durum == "need_entity":
        bilinmeyen = e.get("uncovered_words") or e.get("unknown_words") or []
        if c["missing"] in ("player", "two_players") and bilinmeyen:
            ad = " ".join(bilinmeyen[:3]).title()
            return {"text": (f"\"{ad}\" adında bir oyuncu bulamadım; takip ettiğimiz 30 ligde oynamıyor olabilir. "
                             "Adı farklı yazmayı dener misin?" if dil == "tr"
                             else f"I couldn't find a player called \"{ad}\"; they may not play in the 30 leagues "
                                  "we track. Could you try another spelling?"),
                    "suggestions": oneriler}
        return {"text": EKSIK[dil][c["missing"]], "suggestions": oneriler}
    if niyet == "greeting_help":
        return {"text": YARDIM[dil], "suggestions": ORNEKLER[dil]}
    if niyet == "out_of_scope" and e.get("coaches"):
        ad = e["coaches"][0]
        return {"text": (f"{ad} bir teknik direktör; hocaları henüz analiz edemiyorum. Takımının adını yazarsan "
                         "son maçlardaki dizilişini ve oyun yapısını gösterebilirim." if dil == "tr"
                         else f"{ad} is a head coach; I can't analyse coaches yet. Give me the team's name and I'll show "
                              "its recent formations and style of play."), "suggestions": oneriler}
    if niyet == "out_of_scope":
        return {"text": ("Bu konuda yardımcı olamıyorum; elimde bu veri yok. " if dil == "tr"
                         else "I can't help with that; I don't have this data. ") + YARDIM[dil], "suggestions": oneriler}
    if durum == "not_found":
        return {"text": (f"\"{r.get('query')}\" adında aktif bir {'oyuncu' if r.get('entity') == 'player' else 'kulüp'} bulamadım."
                         if dil == "tr" else f"I couldn't find an active {r.get('entity', 'player')} called \"{r.get('query')}\".")}
    if durum == "same_team":
        return {"text": ("Kendi takımına karşı öneri veremem." if dil == "tr" else "I can't make suggestions against your own team.")
                if c.get("tool") == "tactics" else
                ("İki farklı takım seçmelisin." if dil == "tr" else "Please choose two different teams.")}
    if durum == "no_data":
        return {"text": VERI_YOK[dil].get(r.get("detail"), "Bu soru için veri yok." if dil == "tr" else "No data for this question.")}
    if durum != "ok" or not r:
        return {"text": "Bir sorun oluştu, cevap üretemedim." if dil == "tr" else "Something went wrong; I couldn't answer."}

    arac = c["tool"]
    if arac == "player_profile":
        cevap = _profil(r, e, dil)
    elif arac == "player_stats":
        cevap = _istatistik(r, e, dil, soru)
    elif arac == "player_injuries":
        cevap = _sakatlik(r, e, dil)
    elif arac == "player_goals":
        cevap = _goller(r, e, dil)
    elif arac == "player_clean_sheets":
        cevap = _gol_yememe(r, dil)
    elif arac == "player_bench":
        cevap = _yedek(r, dil)
    elif arac == "team_metrics":
        cevap = _takim_olcum(r, dil)
    elif arac == "team_leaders":
        cevap = _takim_liderleri(r, dil)
    elif arac == "team_running":
        cevap = _takim_kosu_siralamasi(r, dil)
    elif arac == "team_h2h":
        cevap = _takimlar_arasi(r, dil)
    elif arac == "team_compare":
        cevap = _takimlari_karsilastir(r, dil)
    elif arac == "player_value_history":
        cevap = _deger_gecmisi(r, dil)
    elif arac == "player_cards":
        cevap = _oyuncu_kartlari(r, dil)
    elif arac == "player_positions":
        cevap = _oyuncu_mevkileri(r, dil)
    elif arac == "player_transfers":
        cevap = _oyuncu_transferleri(r, dil)
    elif arac == "compare_players":
        cevap = _karsilastir(r, e, dil, soru)
    elif arac == "find_players":
        cevap = _bul(r, e, dil, c.get("params"), soru)
    elif arac == "similar_players":
        cevap = _benzer(r, e, dil)
    elif arac == "team_analysis":
        cevap = _takim(r, e, dil)
    elif arac == "opponent_play":
        cevap = _rakip_oyunu(r, dil, (c.get("params") or {}).get("topic"))
    elif arac == "player_match_profile":
        cevap = _mac_profili(r, dil, (c.get("params") or {}).get("topic"), soru)
        if niyet == "tactical_advice":                # oyuncuya karşı plan soruldu; yalnız profili verebiliyoruz
            cevap["text"] = ("Oyuncuya özel plan kuralım yok; hazırlık için istatistiklerini gösteriyorum. " if dil == "tr"
                             else "I have no player-specific plan rules; here are their stats to help you prepare. ") + cevap["text"]
    elif arac == "tactics":
        cevap = _taktik(r, e, dil)
    elif arac == "next_match":
        cevap = _sonraki(r, e, dil)
    elif arac == "predict_match":
        cevap = _tahmin(r, e, dil)
    elif arac == "watchlist":
        cevap = _izleme(r, e, dil)
    elif arac in ("watchlist_add", "watchlist_remove"):
        ad = r["player"]["name"]
        cevap = {"text": (f"{ad} izleme listene eklendi." if arac == "watchlist_add" else f"{ad} izleme listenden çıkarıldı.")
                 if dil == "tr" else (f"{ad} added to your watchlist." if arac == "watchlist_add"
                                      else f"{ad} removed from your watchlist."), "link": "/izleme"}
    else:
        cevap = {"text": ""}

    cevap["text"] = (KAPSAM_NOTU[dil] if _kapsam_disi(c, soru) else "") + _varsayim(r, dil) + cevap["text"]
    return cevap
