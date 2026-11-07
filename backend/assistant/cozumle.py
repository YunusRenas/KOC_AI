"""Oyuncu ve kulüp adlarını veritabanı kayıtlarına çözümler.

Kullanıcı adları eksik, bitişik ya da hatalı yazar: "irfancan", "osimen", "barselona",
"fener". Bu yüzden veritabanı araması yerine bellekteki bir dizinde bulanık eşleştirme
(rapidfuzz) yapılır; dizin bir saat önbellekte tutulur.

Belirsizlik kuralları:
  - Soruda kulüp geçiyorsa (ör. "fenerde oynayan irfancan") o kulübün oyuncusu öne alınır.
  - Puanı neredeyse eşit adaylardan biri ötekilerden çok daha tanınmışsa (piyasa değeri
    3 katı) o seçilir ama `assumed=True` döner: cevap "X'i kastettiğini varsaydım" der.
  - Aksi hâlde `ambiguous` döner ve adaylar listelenir: cevap "hangisini kastettin?" sorar.
"""

import re
import threading
import time
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz, process

from db import get_connection


DIZIN_OMRU = 3600            # saniye
# Bu benzerliğin altındaki adaylar elenir. 0,85: "osimen"→Osimhen (0,92) ve "mbape"→Mbappé (0,91)
# geçer; olmayan bir oyuncu için "icardi"→Picard (0,83) gibi yanlış eşleşmeler elenir.
ESIK = 0.85
YAKIN = 0.015                # en iyi adaya bu kadar yakın olanlar "eşit" sayılır
SOYAD_PAYI = 0.025           # soyad eki (+0,02) kadar geride ama çok daha tanınmış aday varsayılır: "vinicius" → Vinicius Jr, Carlos Vinícius değil
TANINMISLIK_KATI = 3.0
# Kelime başı eşleşmesi için sorgunun adın en az ne kadarı olması gerekir. Kulüpte gevşek: "sivas" → sivasspor.
# Oyuncuda sıkı: "belli" → Bellingham, "asagi" → Asagidigbi olmasın; "akturk" → Aktürkoğlu kalsın.
KULUP_ONEK, OYUNCU_ONEK = 0.5, 0.6

# Türkçe takma adlar ve kısaltmalar → Transfermarkt kulüp kimliği
TAKMA_AD = {
    "fener": 36, "fb": 36, "fenerbahce": 36,
    "cimbom": 141, "gs": 141, "galata": 141,
    "bjk": 114, "besiktas": 114, "kartal": 114,
    "ts": 449, "trabzon": 449,
    "barsa": 131, "barca": 131, "barselona": 131, "barcelona": 131,
    "real": 418, "madrid": 418,
    "atletico": 13, "atleti": 13,
    "bayern": 27, "psg": 583, "city": 281, "man city": 281, "united": 985, "man united": 985, "manu": 985,
    "liverpool": 31, "arsenal": 11, "chelsea": 631, "juve": 506, "juventus": 506,
    "inter": 46, "milan": 5, "dortmund": 16, "bvb": 16, "napoli": 6195, "tottenham": 148, "spurs": 148,
    "roma": 12,
}

# Kulüp adlarında ayırt edici olmayan ekler
KULUP_EKLERI = {"fc", "sk", "jk", "fk", "cf", "sc", "ac", "as", "afc", "cd", "rcd", "ssc", "club", "spor", "kulubu"}


def normalize(metin):
    """Veritabanındaki core.search_norm ile aynı sonuç: küçük harf, aksansız, sadece harf/rakam."""

    metin = (metin or "").replace("đ", "dj").replace("Đ", "Dj")
    metin = metin.translate(str.maketrans("ıİøØłŁ", "iIoOlL"))
    metin = unicodedata.normalize("NFKD", metin)
    metin = "".join(h for h in metin if not unicodedata.combining(h)).lower()
    return re.sub(r"[^a-z0-9]+", " ", metin).strip()


@dataclass
class Aday:
    id: int
    name: str
    score: float
    club_id: int | None = None
    club: str | None = None
    value: int = 0


@dataclass
class Sonuc:
    status: str                      # ok, ambiguous, not_found
    match: Aday | None = None
    candidates: list | None = None
    assumed: bool = False

    def to_dict(self):
        return {
            "status": self.status,
            "match": _aday_dict(self.match) if self.match else None,
            "candidates": [_aday_dict(a) for a in self.candidates or []],
            "assumed": self.assumed,
        }


def _aday_dict(a):
    return {"id": a.id, "name": a.name, "club": a.club, "score": round(a.score, 3)}


class _Dizin:
    def __init__(self):
        self._kilit = threading.Lock()
        self._zaman = 0.0
        self.oyuncular = []
        self.kulupler = []
        self.tm_kulup = {}
        self.hocalar = []            # [(görünen ad, normalleştirilmiş ad)]

    def yukle(self, zorla=False):
        with self._kilit:
            if not zorla and self.oyuncular and time.monotonic() - self._zaman < DIZIN_OMRU:
                return self

            conn = get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT p.id, p.name, p.current_club_id, cl.name, coalesce(p.market_value_eur, 0)
                        FROM core.players p LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
                        WHERE p.is_active;
                        """
                    )
                    self.oyuncular = [(r[0], r[1], normalize(r[1]), r[2], r[3], r[4]) for r in cur.fetchall()]
                    # Görünen ad: FotMob adı varsa o (Türkçe karakterli, kısa)
                    cur.execute(
                        """
                        SELECT cl.id, cl.tm_id,
                               coalesce((SELECT f.team_name FROM core.team_matches f WHERE f.source = 'fotmob'
                                         AND f.club_id = cl.id ORDER BY f.date DESC LIMIT 1), cl.name),
                               cl.name,
                               coalesce((SELECT sum(market_value_eur) FROM core.players p
                                         WHERE p.current_club_id = cl.id AND p.is_active), 0)
                        FROM core.clubs cl WHERE cl.competition_key IS NOT NULL;
                        """
                    )
                    self.kulupler = [(r[0], r[2], {normalize(r[2]), normalize(r[3])}, int(r[4])) for r in cur.fetchall()]
                    cur.execute("SELECT tm_id, id FROM core.clubs WHERE tm_id IS NOT NULL;")
                    self.tm_kulup = dict(cur.fetchall())
                    # Son iki yılın teknik direktörleri. Aynı adda aktif oyuncu varsa oyuncu kazanır.
                    cur.execute("SELECT DISTINCT coach FROM core.team_matches "
                                "WHERE coach IS NOT NULL AND date >= current_date - 730;")
                    oyuncu_adlari = {o[2] for o in self.oyuncular}
                    self.hocalar = [(r[0], n) for r in cur.fetchall() if len((n := normalize(r[0])).split()) >= 2
                                    and n not in oyuncu_adlari]
            finally:
                conn.close()

            self._zaman = time.monotonic()
            return self


DIZIN = _Dizin()


def _kelime(sk, ak, onek=KULUP_ONEK):
    """Tek kelime benzerliği. Kelime başı eşleşmesi ("akturk" → "akturkoglu", "samsun" → "samsunspor")
    neredeyse tam sayılır; tam eşleşmenin bir tık altında ki "partizan", Partizani'yi değil Partizan'ı bulsun."""

    if sk == ak:
        return 1.0
    if len(sk) >= 5 and ak.startswith(sk) and len(sk) / len(ak) >= onek:
        return 0.97
    return fuzz.ratio(sk, ak) / 100.0


def _benzerlik(sorgu, ad, onek=KULUP_ONEK):
    """0-1. Bitişik yazım ("irfancan"), eksik ad ("salah"), kısaltma ("akturk") ve yazım hatası ("osimen") için."""

    s_kel, a_kel = sorgu.split(), ad.split()
    n = len(s_kel)
    bitisik = fuzz.ratio(sorgu.replace(" ", ""), ad.replace(" ", "")) / 100.0
    # Sorgu kelimeleri adın ardışık kelimeleriyle hizalanır (tek kelime: herhangi bir kelimesi)
    hizali = max((sum(_kelime(s, a, onek) for s, a in zip(s_kel, a_kel[i:i + n])) / n
                  for i in range(max(1, len(a_kel) - n + 1))), default=0.0)
    bitisik_parca = max((fuzz.ratio(sorgu.replace(" ", ""), "".join(a_kel[i:i + k])) / 100.0
                         for k in (2, 3) for i in range(max(0, len(a_kel) - k + 1))), default=0.0)
    puan = max(fuzz.ratio(sorgu, ad) / 100.0, bitisik, hizali, bitisik_parca)

    # Tek kelimelik sorgu soyada (son kelime) uyuyorsa küçük öncelik: "salah" → Mohamed Salah,
    # Salah-Eddine değil. Tavan 1'in üstünde ki tam eşleşmeler arasında da sıra belirlesin.
    if n == 1 and len(a_kel) > 1 and _kelime(sorgu, a_kel[-1], onek) >= 0.95:
        puan += 0.02
    return puan


def _sec(adaylar, oncelikli=None):
    """Aday listesinden karar: ok / ambiguous / not_found."""

    adaylar = [a for a in adaylar if a.score >= ESIK]

    if not adaylar:
        return Sonuc("not_found")

    if oncelikli is not None:
        kulupte = [a for a in adaylar if a.club_id == oncelikli]
        if kulupte:
            adaylar = kulupte

    adaylar.sort(key=lambda a: (a.score, a.value), reverse=True)
    en_iyi = adaylar[0].score
    yakin = [a for a in adaylar if a.score >= en_iyi - SOYAD_PAYI]
    taninmis = max(yakin, key=lambda a: a.value)
    if taninmis is not adaylar[0] and taninmis.score < en_iyi - YAKIN and taninmis.value >= TANINMISLIK_KATI * max(adaylar[0].value, 1):
        return Sonuc("ok", taninmis, yakin[:5], assumed=True)
    esit = [a for a in adaylar if a.score >= en_iyi - YAKIN]

    if len(esit) == 1:
        return Sonuc("ok", esit[0], adaylar[:5])

    esit.sort(key=lambda a: a.value, reverse=True)
    if esit[0].value >= TANINMISLIK_KATI * max(esit[1].value, 1):
        return Sonuc("ok", esit[0], esit[:5], assumed=True)

    return Sonuc("ambiguous", None, esit[:5])


def oyuncu_bul(metin, kulup_id=None, dizin=None):
    """Ad → oyuncu. kulup_id verilirse o kulübün oyuncusu öne alınır."""

    dizin = (dizin or DIZIN).yukle()
    sorgu = normalize(metin)

    if len(sorgu) < 3:
        return Sonuc("not_found")

    # Önce hızlı ön eleme (rapidfuzz, C), sonra ayrıntılı benzerlik
    on = process.extract(sorgu, [o[2] for o in dizin.oyuncular], scorer=fuzz.WRatio, limit=60, score_cutoff=60)
    adaylar = []
    for _, _, i in on:
        pid, ad, norm, kulup, kulup_adi, deger = dizin.oyuncular[i]
        adaylar.append(Aday(pid, ad, _benzerlik(sorgu, norm, OYUNCU_ONEK), kulup, kulup_adi, deger))

    return _sec(adaylar, kulup_id)


def tam_ad_konumlari(kelimeler, dizin=None):
    """Bir oyuncunun tam adını (2-3 kelime) birebir oluşturan kelimelerin konumları."""

    dizin = (dizin or DIZIN).yukle()
    adlar = {o[2] for o in dizin.oyuncular}
    konumlar = set()
    for n in (2, 3):
        for i in range(len(kelimeler) - n + 1):
            if " ".join(kelimeler[i:i + n]) in adlar:
                konumlar.update(range(i, i + n))
    return konumlar


def hoca_bul(norm, dizin=None):
    """Normalleştirilmiş metinde geçen teknik direktörlerin tam adları: [(ad, başlangıç, bitiş)]."""

    dizin = (dizin or DIZIN).yukle()
    return [(ad, m.start(), m.end()) for ad, n in dizin.hocalar for m in re.finditer(rf"\b{re.escape(n)}\w*", norm)]


def kulup_bul(metin, dizin=None):
    """Ad, takma ad ya da kısaltma → kulüp."""

    dizin = (dizin or DIZIN).yukle()
    sorgu = normalize(metin)

    if not sorgu:
        return Sonuc("not_found")

    tm = TAKMA_AD.get(sorgu)
    if tm and tm in dizin.tm_kulup:
        kid = dizin.tm_kulup[tm]
        kayit = next((k for k in dizin.kulupler if k[0] == kid), None)
        if kayit:
            return Sonuc("ok", Aday(kid, kayit[1], 1.0, kid, kayit[1], kayit[3]))

    sorgu_kok = " ".join(k for k in sorgu.split() if k not in KULUP_EKLERI) or sorgu
    adaylar = []
    for kid, gorunen, adlar, deger in dizin.kulupler:
        puan = 0.0
        for ad in adlar:
            kok = " ".join(k for k in ad.split() if k not in KULUP_EKLERI) or ad
            puan = max(puan, _benzerlik(sorgu_kok, kok), _benzerlik(sorgu, ad))
        adaylar.append(Aday(kid, gorunen, puan, kid, gorunen, deger))

    return _sec(adaylar)
