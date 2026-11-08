"""Sorunun hangi konuyu sorduğu (8.7c): niyet modeli kararından sonra, normalize edilmiş (ASCII, küçük harf) metinde.

Yeni niyet eklenmedi (bu sorular team_analysis / player_stats niyetlerine zaten öğretilmişti); konu, aynı niyetin
içinde hangi aracın ve cevabın kullanılacağını seçer. Listedeki sırayla ilk eşleşen konu kazanır.
"""

import re


# Koşu verisi (yalnız Premier Lig maçlarında): "Kosova" ve "hızlı kanat bul" eşleşmez
KOSU = r"\bkos(?!ova)\w*|\bkm\b|kilometre|distance covered|\bran\b|\brunning\b"
SPRINT = r"\bsprint\w*"
HIZ = r"en hizli|\bsurat\w*|\bhiz(?:i|ini|lari)?\b|top speed|fastest"
KOSU_TAKIM = r"\btakim\w*|\bteams?\b|\bkulup\w*|\bclubs?\b"


def kosu_sorusu(norm):
    """Soru koşu mesafesi, sprint ya da en yüksek hız mı soruyor."""
    return any(re.search(d, norm or "") for d in (KOSU, SPRINT, HIZ))


def kosu_takim_sirasi(norm):
    """"En çok koşan takım", "koşu sıralaması takımlar": takım adı olmadan lig sıralaması."""
    return kosu_sorusu(norm) and re.search(KOSU_TAKIM, norm or "") is not None


TAKIM_KONULARI = [
    # "taraftar" kanat değil; "wingers" (kanat oyuncuları) kanat konusu değil
    (r"\bkanat\w*|\btaraf(?!tar)\w*|\bwing\b|\bflank\w*|\bside\b", "kanat"),
    # "yüksek" yalnız baskı/blok/hat bağlamında ("en yüksek reytingli" blok değil)
    (r"\bonde\b|\byuksek (baski|blok|hat|savunma|press)\w*|\byuksekte\b|\bhatt?\w* yuksek\w*|\bderin\w*|\bblok\w*"
     r"|\bgeride\b|baski yap\w*|high line|\bdeep\b|\bblock\b|press(es|ing)? high", "blok"),
    (r"oyun\w* kim kur\w*|oyun kurucu\w*|\bpasor\w*|pas\w* kim|playmaker\w*|who creates|build ?up", "oyun_kurucu"),
    (r"zayif (halka|nokta|yon)\w*|\bsikinti\w*|en buyuk (?:sorun|eksi)\w*|\byuklen\w*|acik veren|weak (link|spot)\w*", "zayif_halka"),
]

OYUNCU_KONULARI = [
    # "son 20 dakikada yedekten girdiği maçlar": yalnız oyuna girişi anlatan ifadeler ("yedek kaleci" değil)
    (r"\byedekten\b|oyuna sonradan|sonradan (?:oyuna )?gir\w*|off the bench|as a sub\w*|substitute appearance\w*", "yedek"),
    # 8.8: diğer konulardan önce; "son 5 maçta kaç maçta gol yemedi" form değil
    (r"gole kapat\w*|gol yeme\w*|kalesini kapat\w*|clean sheet\w*", "gol_yememe"),
    # "forma", "formasyon", "formation", "former" form değil
    (r"son \d+ mac\w*|son maclar\w*|\bform(?!a|asyon|ation|er)\w*|last \d+ (games|matches)|recent form|lately", "form"),
    (r"90 (dakika|dk)\w*|per 90|\bkacinci\b|yuzdelik\w*|ligine gore|percentile|compared to (the )?league"
     r"|zayif (yon|nokta)\w*|\bzaaf\w*|eksik yon\w*|weakness\w*|bek takib\w*|savunma katki\w*|geri donus\w*", "yuzdelik"),
    (r"sahanin neresi\w*|hangi bolge\w*|hangi kanat\w*|isi harita\w*|where on the pitch|heat ?map|which (side|wing)",
     "saha"),
]


# Genel ölçüm katmanı (assistant/olcum.py): sorunun istediği sayılar, dönem ve saha
TAKIM_OLCUTLERI = [
    (r"\bgalibiyet\w*|\bmaglubiyet\w*|\bberaberlik\w*|\bkac (?:mac )?(?:kazan|kaybet|yenil)\w*"
     r"|how many (?:wins|losses|draws|games did)", "record"),
    (r"\bkacinci\b|puan durumu|\bkac puan\b|league position|what position|which place|finish(?:ed)? (?:in|the)", "rank"),
    (r"\bsut\w*|\bshots?\b", "shots"),
    (r"\bfaul\w*|\bfouls?\b", "fouls"),
    (r"\bkart(?!al)\w*|\bcards?\b", "cards"),
    (r"(?:sonradan|geriden) gel\w*|yenik durumdan|comeback\w*|come from behind|from behind", "comebacks"),
    (KOSU + "|" + SPRINT, "running"),
    (r"topa (?:\w+ ){0,2}sahip\w*|top hakimiyet\w*|\bpossession\b", "possession"),
    (r"\bsonuc\w*|\bresults?\b", "results"),
    (r"\bsavunma\w*|\bdefen[cs]e\b|\bdefending\b", "defense"),
    (r"\bhucum\w*|\battack\w*|\bofans\w*", "attack"),
]
XG_DESEN = r"\bxg\b|beklenen gol|gol beklenti|expected goal"
ONCEKI_SEZON = r"\b(?:gecen|onceki) (?:sezon|sene|yil)\w*|bir onceki sezon|last season|previous season"
BU_SEZON = r"\bbu (?:sezon|sene|yil)\w*|this season"
EV = r"\bev(?:de|inde|imizde|lerinde)?\b|kendi saha\w*|\bat home\b|\bhome\b"
DEPLASMAN = r"\bdeplasman\w*|\baway\b"
# Takım geçiyor ama soru bir oyuncuyu arıyor: "en çok şut atan oyuncusu", "hangi oyuncu", "who has the most shots"
TAKIMDA_OYUNCU = (r"\ben (?:cok|fazla|az|yuksek|hizli) .*(?:oyuncu|futbolcu)\w*|\b(?:oyuncu|futbolcu)\w* kim\b|\bhangi (?:oyuncu|futbolcu)\w*"
                  r"|\ben (?:cok|fazla) .*\bkim\b|\bwhich player|\bwho (?:has|scored|shot|made|committed)\b|\btop scorer\w*|\btop assist\w*|\ben golcu\w*|\bkartli\b")
LIDER_OLCUTLERI = [
    (r"sansi? yarat\w*|kilit pas\w*|chances? creat\w*", "chances_created"),
    (r"\bxg\b|beklenen gol\w*", "xg"), (r"\bxa\b|beklenen asist\w*", "xa"),
    (r"\basist\w*|\bassists?\b", "assists"), (r"\bgol\w*|\bgoals?\b|\bscorer\w*", "goals"),
    (r"\bsut\w*|\bshots?\b", "total_shots"), (r"\bfaul\w*|\bfouls?\b", "fouls"), (r"\bkart(?!al)\w*|\bcards?\b", "cards"),
    (r"\bsakat\w*|\binjur\w*", "injuries"), (r"\bdakika\w*|\bsure\b|\bminutes?\b", "minutes"),
    (r"\breyting\w*|\brating\w*|\brated\b", "rating"), (r"\btop (?:cal|kap)\w*|\btackle\w*", "tackles"),
    (r"\btop kazan\w*|\brecover\w*", "recoveries"), (r"ceza saha\w*|\bin the box\b", "touches_opp_box"),
    (HIZ, "top_speed"), (SPRINT, "sprints"), (KOSU, "distance"),
]
# İki takım geçiyor: geçmiş maçlar mı, karşılaştırma mı? Tahmin soruları bunlara girmez
IKI_TAKIM_TAHMIN = r"\bkim kazanir\w*|\bkazanma\b|\bihtimal\w*|\bolasilik\w*|\btahmin\w*|\bwho will\b|\bpredict\w*|\bfavori\w*"
IKI_TAKIM_GECMIS = r"\bson (?:\d+ )?mac\w*|\barasindaki\b|\baralarinda\w*|\bkafa kafaya\b|\bh2h\b|head to head|\bson karsilasma\w*|\bgecmis mac\w*|\blast meeting\w*"
IKI_TAKIM_KIYAS = r"\bkarsilastir\w*|\bkiyasla\w*|\bcompare\b"
# Oyuncu listesi: bir istatistiğe göre sıralama ("en çok asist yapan") ya da eşik ("hava topu %70 üzeri")
LISTE_OLCUTLERI = [
    (r"\bxa\b|\bxga\b|beklenen asist\w*|expected assist\w*", "expected_assists"), (r"\bxg\b|beklenen gol\w*|expected goal\w*", "expected_goals"),
    (r"kilit pas\w*|sansi? yarat\w*|chances? creat\w*|key pass\w*|\bsut pas\w*", "chances_created"),
    (r"pas isabet\w*|pass accuracy", "successful_passes_accuracy"), (r"hatlar aras\w*|hat kiran\w*|line.?breaking", "line_breaking_passes"),
    (r"uzun (?:top|pas)\w*|long ball\w*", "long_balls_accurate"), (r"hava topu|aerial", "aerials_won_percent"), (r"\bikili\b|\bduel\w*", "duel_won_percent"),
    (r"\btop (?:cal|kap)\w*|\btackle\w*", "matchstats.headers.tackles"), (r"\btop kazan\w*|\brecover\w*", "recoveries"),
    (r"\bpas aras\w*|\bintercept\w*", "interceptions"), (r"\bcalim\w*|\bdribbl\w*", "dribbles_succeeded"),
    (r"ceza saha\w*(?: \w+){0,2} (?:bulus|dokun)\w*|touch\w* in the (?:opposition )?box", "touches_opp_box"),
    (r"\bsut\w*|\bshots?\b", "shots"), (r"\bkurtaris\w*|\bsaves?\b", "saves"), (r"\breyting\w*|\brating\w*|\brated\b", "rating"),
    (r"\bfaul\w*|\bfouls?\b", "fouls"), (r"\basist\w*|\bassists?\b", "assists"), (r"\bgol\w*|\bgoals?\b|\bscorer\w*", "goals"),
    (HIZ, "physical_metrics_topspeed"), (SPRINT, "physical_metrics_number_of_sprints"), (KOSU, "physical_metrics_distance_covered"),
]
# Koşu mesafesi ve sprint sayısı süreye bağlı: listede 90 dk başına sıralanır (yedek oyuncu haksız yere geride kalmasın)
LISTE_HEP_90 = {"physical_metrics_distance_covered", "physical_metrics_number_of_sprints"}
LISTE_USTUN = r"\ben (?:cok|fazla|yuksek|iyi|basarili|hizli)\b|\bfastest\b|\bmost\b|\bhighest\b|\byuksek\b|\brank\w*|\bby total\b"
LISTE_ESIK = r"\b(\d{2,3})(?: \w{1,3})? (?:ve )?(?:uzer\w*|ustu\w*|above|over)\b"
LISTE_90 = r"\b90\b|\bmac bas\w*|\bper (?:game|match)\b"
# "from home" (away from home) ev sayılmaz
EV_DEGIL = r"\baway from home\b"

OYUNCU_OLCUMLERI = [
    (r"\bkart(?!al)\w*|\bcards?\b", "kart"),
    (r"\bdeger\w* (?:nasil |ne kadar )?(?:degis|art|azal|dus|yuksel)\w*|\bdeger gecmis\w*|value history|how has .*value", "deger"),
    (r"\bkac (?:farkli )?(?:pozisyon|mevki)\w*|\bfarkli (?:pozisyon|mevki)\w*|how many (?:different )?positions", "mevki"),
    (r"\bone gec\w*|\bskorda one\b|\besitleyen\w*|\bgalibiyet\w* (?:gol|getir)\w*|\bskor degistir\w*|\bkilit gol\w*"
     r"|\bskoru? kilit\w*|\bkazandiran gol\w*|\bmaci kazandir\w*"
     r"|\bgo.?ahead\b|\bequali[sz]\w*|\bwinning goal\w*|\bgame.?winn\w*", "gol_baglam"),
    (r"\bsakat\w*|\binjur\w*|\brisk\w*|\badale\w*|\bhamstring\w*", "sakatlik"),
    (r"\bhangi (?:takim|kulup)\w* oyna\w*|\bkariyer\w*|\bcareer\b|\bprevious clubs\b|\beski (?:takim|kulup)\w*"
     r"|\btransfer\w* (?:oldu|bedel|ucret|gecmis|fee|history)\w*|\bkaca (?:transfer|alin|gel|satil)\w*"
     r"|\bbonservis (?:bedel|ucret)\w*|how much .*(?:cost|sign)", "transfer"),
]


def _ilk(norm, konular):
    for desen, konu in konular:
        if re.search(desen, norm or ""):
            return konu
    return None


def takim_konusu(norm):
    """kanat | blok | oyun_kurucu | zayif_halka | None (genel takım analizi)."""
    return _ilk(norm, TAKIM_KONULARI)


def takim_olcutleri(norm):
    """Soruda istenen takım ölçütleri, listedeki sırayla: record, rank, shots, fouls, cards, comebacks, possession."""
    return [olcut for desen, olcut in TAKIM_OLCUTLERI if re.search(desen, norm or "")]


def takimda_oyuncu_soruluyor(norm):
    return re.search(TAKIMDA_OYUNCU, norm or "") is not None


def xg_soruluyor(norm):
    return re.search(XG_DESEN, norm or "") is not None


def donem_secimi(norm):
    """previous | current | None. "geçen sezon" önce: "bir önceki sezon" da geçmiş dönemdir."""
    if re.search(ONCEKI_SEZON, norm or ""):
        return "previous"
    return "current" if re.search(BU_SEZON, norm or "") else None


def saha_secimi(norm):
    """home | away | both | None."""
    norm = norm or ""
    ev = re.search(EV, re.sub(EV_DEGIL, " ", norm)) is not None
    deplasman = re.search(DEPLASMAN, norm) is not None
    return "both" if ev and deplasman else "home" if ev else "away" if deplasman else None


def lider_olcutu(norm):
    """Takımın "en çok ... oyuncusu" sorusunda ölçüt (match_player_stats sütunu ya da cards, injuries)."""
    return _ilk(norm, LIDER_OLCUTLERI)


def iki_takim_sorusu(norm):
    """h2h | compare | None (tahmin ya da başka iş)."""
    norm = norm or ""
    if re.search(IKI_TAKIM_TAHMIN, norm):
        return None
    if re.search(IKI_TAKIM_GECMIS, norm):
        return "h2h"
    return "compare" if re.search(IKI_TAKIM_KIYAS, norm) else None


def liste_olcutu(norm):
    """{"sort_stat", "sort_per90"?, "min_stat"?} ya da None. Üstünlük ya da eşik söylenmediyse sıralama istenmemiştir."""
    norm = norm or ""
    anahtar = _ilk(norm, LISTE_OLCUTLERI)
    esik = re.search(LISTE_ESIK, norm)
    if anahtar is None or not (esik or re.search(LISTE_USTUN, norm)):
        return None
    sonuc = {"sort_stat": anahtar}
    if re.search(LISTE_90, norm) or anahtar in LISTE_HEP_90:
        sonuc["sort_per90"] = True
    if esik:
        sonuc["min_stat"] = float(esik.group(1))
    return sonuc


def liste_limiti(norm):
    """"ilk 3 forvet", "top 5 stoper" → 3, 5. "top 5 ligleri" lig anlamındadır."""
    m = re.search(r"\b(?:top|ilk|en iyi|en hizli) (\d{1,2})\b(?! (?:lig|league))", norm or "")
    return min(int(m.group(1)), 30) if m and int(m.group(1)) > 0 else None


def oyuncu_olcum_konusu(norm):
    """kart | deger | mevki | gol_baglam | sakatlik | transfer | None."""
    return _ilk(norm, OYUNCU_OLCUMLERI)


def kadro_ici_soru(norm):
    """Kendi kadromuz içinde seçim ("mevcut kadrodaki hangi stoper"); "kadroma sol bek bul" transfer aramasıdır."""
    return re.search(r"\bmevcut kadro\w*|\bkadrodaki\w*|\bkadro(?:m|muz)daki\w*|\belim(?:de|iz)(?:de)?(?:ki)? kadro\w*|\b(?:our|my) squad\b",
                     norm or "") is not None


def oyuncu_konusu(norm):
    """yedek | gol_yememe | form | yuzdelik | saha | None (sezon istatistikleri)."""
    return _ilk(norm, OYUNCU_KONULARI)
