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
    # "forma", "formasyon", "formation", "former" form değil
    (r"son \d+ mac\w*|son maclar\w*|\bform(?!a|asyon|ation|er)\w*|last \d+ (games|matches)|recent form|lately", "form"),
    (r"90 (dakika|dk)\w*|per 90|\bkacinci\b|yuzdelik\w*|ligine gore|percentile|compared to (the )?league", "yuzdelik"),
    (r"sahanin neresi\w*|hangi bolge\w*|hangi kanat\w*|isi harita\w*|where on the pitch|heat ?map|which (side|wing)",
     "saha"),
]


def _ilk(norm, konular):
    for desen, konu in konular:
        if re.search(desen, norm or ""):
            return konu
    return None


def takim_konusu(norm):
    """kanat | blok | oyun_kurucu | zayif_halka | None (genel takım analizi)."""
    return _ilk(norm, TAKIM_KONULARI)


def oyuncu_konusu(norm):
    """form | yuzdelik | saha | None (sezon istatistikleri)."""
    return _ilk(norm, OYUNCU_KONULARI)
