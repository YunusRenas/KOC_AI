"""Sorunun hangi konuyu sorduğu (8.7c): niyet modeli kararından sonra, normalize edilmiş (ASCII, küçük harf) metinde.

Yeni niyet eklenmedi (bu sorular team_analysis / player_stats niyetlerine zaten öğretilmişti); konu, aynı niyetin
içinde hangi aracın ve cevabın kullanılacağını seçer. Listedeki sırayla ilk eşleşen konu kazanır.
"""

import re


TAKIM_KONULARI = [
    # "taraftar" kanat değil; "wingers" (kanat oyuncuları) kanat konusu değil
    (r"\bkanat\w*|\btaraf(?!tar)\w*|\bwing\b|\bflank\w*|\bside\b", "kanat"),
    # "yüksek" yalnız baskı/blok/hat bağlamında ("en yüksek reytingli" blok değil)
    (r"\bonde\b|\byuksek (baski|blok|hat|savunma|press)\w*|\byuksekte\b|\bhatt?\w* yuksek\w*|\bderin\w*|\bblok\w*"
     r"|\bgeride\b|baski yap\w*|high line|\bdeep\b|\bblock\b|press(es|ing)? high", "blok"),
    (r"oyun\w* kim kur\w*|oyun kurucu\w*|\bpasor\w*|pas\w* kim|playmaker\w*|who creates|build ?up", "oyun_kurucu"),
    (r"zayif (halka|nokta)\w*|\byuklen\w*|acik veren|weak (link|spot)\w*", "zayif_halka"),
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
    (r"\bkacinci\b|puan durumu|league position|what position|which place|finish(?:ed)? (?:in|the)", "rank"),
    (r"\bsut\w*|\bshots?\b", "shots"),
    (r"\bfaul\w*|\bfouls?\b", "fouls"),
    (r"\bkart(?!al)\w*|\bcards?\b", "cards"),
    (r"(?:sonradan|geriden) gel\w*|yenik durumdan|comeback\w*|come from behind|from behind", "comebacks"),
    (r"topa sahip\w*|top hakimiyet\w*|\bpossession\b", "possession"),
]
XG_DESEN = r"\bxg\b|beklenen gol|gol beklenti|expected goal"
ONCEKI_SEZON = r"\b(?:gecen|onceki) (?:sezon|sene|yil)\w*|bir onceki sezon|last season|previous season"
BU_SEZON = r"\bbu (?:sezon|sene|yil)\w*|this season"
EV = r"\bev(?:de|inde|imizde|lerinde)?\b|kendi saha\w*|\bat home\b|\bhome\b"
DEPLASMAN = r"\bdeplasman\w*|\baway\b"
# Takım geçiyor ama soru bir oyuncuyu arıyor: "en çok şut atan oyuncusu", "hangi oyuncu", "who has the most shots"
TAKIMDA_OYUNCU = (r"\ben (?:cok|fazla|az) .*(?:oyuncu|futbolcu)\w*|\b(?:oyuncu|futbolcu)\w* kim\b|\bhangi (?:oyuncu|futbolcu)\w*"
                  r"|\bwhich player|\bwho (?:has|scored|shot|made|committed)\b")
# "from home" (away from home) ev sayılmaz
EV_DEGIL = r"\baway from home\b"

OYUNCU_OLCUMLERI = [
    (r"\bkart(?!al)\w*|\bcards?\b", "kart"),
    (r"\bkac (?:farkli )?(?:pozisyon|mevki)\w*|\bfarkli (?:pozisyon|mevki)\w*|how many (?:different )?positions", "mevki"),
    (r"\bone gec\w*|\bskorda one\b|\besitleyen\w*|\bgalibiyet gol\w*|\bskor degistir\w*|\bkilit gol\w*"
     r"|\bgo.?ahead\b|\bequali[sz]\w*|\bwinning goal\w*|\bgame.?winn\w*", "gol_baglam"),
    (r"\bsakat\w*|\binjur\w*|\brisk\w*|\badale\w*|\bhamstring\w*", "sakatlik"),
    (r"\btransfer\w* (?:oldu|bedel|ucret|gecmis|fee|history)\w*|\bkaca (?:transfer|alin|gel|satil)\w*"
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


def oyuncu_olcum_konusu(norm):
    """kart | mevki | gol_baglam | sakatlik | transfer | None."""
    return _ilk(norm, OYUNCU_OLCUMLERI)


def kadro_ici_soru(norm):
    """Kendi kadromuz içinde seçim ("mevcut kadrodaki hangi stoper"); "kadroma sol bek bul" transfer aramasıdır."""
    return re.search(r"\bmevcut kadro\w*|\bkadrodaki\w*|\bkadro(?:m|muz)daki\w*|\belim(?:de|iz)(?:de)?(?:ki)? kadro\w*|\b(?:our|my) squad\b",
                     norm or "") is not None


def oyuncu_konusu(norm):
    """yedek | gol_yememe | form | yuzdelik | saha | None (sezon istatistikleri)."""
    return _ilk(norm, OYUNCU_KONULARI)
