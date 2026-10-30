"""Olay kuralları: bir oyuncunun eski ve yeni durum fotoğrafı → olay listesi.

Veritabanına dokunmaz; fotoğrafı kurmak fotograf.py'nin, olayları yazmak uretici.py'nin işi.
Her olayın `dedup_key`'i aynı değişikliğin iki kez yazılmasını önler (üretici başına oyuncu
kimliğini ekler).
"""

from dataclasses import dataclass
from datetime import date


UZAMA_GUN = 7               # sakatlık dönüşü en az bu kadar ileri kayarsa "uzadı"
SOZLESME_GUN = 183          # sözleşmenin bitmesine bundan az kaldığında bir kez uyarılır
DEGER_ORAN = 0.10           # piyasa değeri en az bu oranda değişirse
DEGER_KAT = 10              # bundan büyük sıçrama ayrıştırma hatası sayılır ('€8.0M' → 8)
FORM_ESIK = 0.6             # son 5 maç reyting ortalaması − sezon ortalaması
FORM_EN_AZ_MAC = 8          # sezonda 45+ dk oynanmış en az bu kadar maç
FORM_DAKIKA = 45
SURE_DAKIKA = 60            # "oynadı" sayılan süre
SURE_ONCEKI, SURE_ONCEKI_EN_AZ, SURE_SON = 5, 4, 3

# Brifingde aynı gün içindeki sıra: sakatlık → kulüp/sözleşme/aktiflik → değer → form/süre
ONEM = {
    "injury_new": 0, "injury_return": 0, "injury_extended": 0,
    "club_change": 1, "contract_extended": 1, "contract_expiring": 1, "inactive": 1,
    "value_change": 2,
    "form_up": 3, "form_down": 3, "minutes_lost": 3,
}


@dataclass(frozen=True)
class Fotograf:
    taken_on: date
    club_id: int | None
    contract_until: date | None
    is_active: bool
    market_value_eur: int | None
    injury_key: str | None            # "<başlangıç ISO>|<ham metin>": açık sakatlığın kimliği
    injury_from: date | None
    injury_until: date | None
    form_state: str | None            # normal, high, low; None: yetersiz maç
    minutes_state: str | None         # regular, lost; None: önceden düzenli oynamıyordu
    # Yalnız olay ayrıntısı için: veritabanında saklanmaz, karşılaştırılmaz
    form_last5: float | None = None
    form_season: float | None = None
    last_match_on: date | None = None
    minutes_last3: tuple[int, ...] | None = None


@dataclass(frozen=True)
class Olay:
    type: str
    happened_on: date
    details: dict
    dedup_key: str


def _iso(gun):
    return gun.isoformat() if gun else None


def _ham(injury_key):
    return injury_key.split("|", 1)[1] if injury_key and "|" in injury_key else injury_key


def _sakatlik(eski, yeni, bugun, donen):
    if yeni.injury_key and yeni.injury_key != eski.injury_key:
        # Tahmini dönüş tarihi geçince "döndü" denmişti, TM tarihi ileri attı: sakatlık uzadı
        if yeni.injury_key in donen:
            return [Olay("injury_extended", bugun,
                         {"from": donen[yeni.injury_key], "to": _iso(yeni.injury_until),
                          "injury_raw": _ham(yeni.injury_key)},
                         f"injury_extended:{yeni.injury_key}:{_iso(yeni.injury_until)}")]
        return [Olay("injury_new", yeni.injury_from or bugun,
                     {"injury_raw": _ham(yeni.injury_key), "until": _iso(yeni.injury_until)},
                     f"injury_new:{yeni.injury_key}")]

    if eski.injury_key and not yeni.injury_key:
        gun = (bugun - eski.injury_from).days if eski.injury_from else None
        # Aynı sakatlık yeniden açılıp kapanabilir: dönüş günü anahtarda
        return [Olay("injury_return", bugun,
                     {"days": gun, "injury_raw": _ham(eski.injury_key), "key": eski.injury_key,
                      "until": _iso(eski.injury_until)},
                     f"injury_return:{eski.injury_key}:{_iso(bugun)}")]

    if (eski.injury_key and eski.injury_key == yeni.injury_key and eski.injury_until and yeni.injury_until
            and (yeni.injury_until - eski.injury_until).days >= UZAMA_GUN):
        return [Olay("injury_extended", bugun, {"from": _iso(eski.injury_until), "to": _iso(yeni.injury_until)},
                     f"injury_extended:{yeni.injury_key}:{_iso(yeni.injury_until)}")]

    return []


def _kulup_sozlesme(eski, yeni, bugun):
    sonuc = []

    if eski.club_id and yeni.club_id and eski.club_id != yeni.club_id:
        sonuc.append(Olay("club_change", bugun, {"from_club_id": eski.club_id, "to_club_id": yeni.club_id},
                          f"club_change:{yeni.club_id}:{_iso(bugun)}"))
    elif eski.contract_until and yeni.contract_until and yeni.contract_until > eski.contract_until:
        sonuc.append(Olay("contract_extended", bugun,
                          {"from": _iso(eski.contract_until), "to": _iso(yeni.contract_until)},
                          f"contract_extended:{_iso(yeni.contract_until)}"))

    if eski.contract_until and yeni.contract_until:
        eski_kalan = (eski.contract_until - eski.taken_on).days
        yeni_kalan = (yeni.contract_until - yeni.taken_on).days

        if eski_kalan > SOZLESME_GUN >= yeni_kalan >= 0:
            sonuc.append(Olay("contract_expiring", bugun, {"until": _iso(yeni.contract_until), "days": yeni_kalan},
                              f"contract_expiring:{_iso(yeni.contract_until)}"))

    if eski.is_active and not yeni.is_active:
        sonuc.append(Olay("inactive", bugun, {}, f"inactive:{_iso(bugun)}"))

    return sonuc


def _deger(eski, yeni, bugun):
    if not eski.market_value_eur or not yeni.market_value_eur:
        return []

    kat = yeni.market_value_eur / eski.market_value_eur
    oran = kat - 1

    if abs(oran) < DEGER_ORAN - 1e-9 or not 1 / DEGER_KAT - 1e-9 <= kat <= DEGER_KAT + 1e-9:
        return []

    return [Olay("value_change", bugun,
                 {"from": eski.market_value_eur, "to": yeni.market_value_eur, "pct": round(oran * 100)},
                 f"value_change:{yeni.market_value_eur}:{_iso(bugun)}")]


def _form_sure(eski, yeni, bugun):
    sonuc, gun = [], yeni.last_match_on or bugun

    if eski.form_state == "normal" and yeni.form_state in ("high", "low"):
        tur = "form_up" if yeni.form_state == "high" else "form_down"
        sonuc.append(Olay(tur, gun, {"last5": yeni.form_last5, "season": yeni.form_season}, f"{tur}:{_iso(bugun)}"))

    if eski.minutes_state == "regular" and yeni.minutes_state == "lost":
        dakikalar = list(yeni.minutes_last3) if yeni.minutes_last3 is not None else None
        sonuc.append(Olay("minutes_lost", gun, {"minutes": dakikalar}, f"minutes_lost:{_iso(bugun)}"))

    return sonuc


def olaylar(eski, yeni, bugun, donen=None):
    """donen: bu oyuncu için daha önce "döndü" yazılmış sakatlıklar {injury_key: o anki tahmini dönüş ISO}."""

    return _sakatlik(eski, yeni, bugun, donen or {}) + _kulup_sozlesme(eski, yeni, bugun) \
        + _deger(eski, yeni, bugun) + _form_sure(eski, yeni, bugun)


def form_durumu(maclar):
    """Bu sezonun maçları [(tarih, dakika, reyting)] → (durum, son 5 ortalaması, sezon ortalaması)."""

    sayilan = sorted((g, r) for g, dk, r in maclar if (dk or 0) >= FORM_DAKIKA and r is not None)

    if len(sayilan) < FORM_EN_AZ_MAC:
        return None, None, None

    reytingler = [r for _, r in sayilan]
    son5 = sum(reytingler[-5:]) / 5
    sezon = sum(reytingler) / len(reytingler)
    fark = son5 - sezon
    durum = "high" if fark >= FORM_ESIK - 1e-9 else "low" if fark <= -FORM_ESIK + 1e-9 else "normal"
    return durum, round(son5, 2), round(sezon, 2)


def sure_durumu(takim_maclari, dakikalar):
    """Takım maç günleri (eskiden yeniye) + {gün: dakika} → (durum, son 3 maçın dakikaları)."""

    gunler = sorted(takim_maclari)[-(SURE_ONCEKI + SURE_SON):]

    if len(gunler) < SURE_ONCEKI + SURE_SON:
        return None, None

    onceki, son = gunler[:SURE_ONCEKI], gunler[SURE_ONCEKI:]

    if sum(dakikalar.get(g, 0) >= SURE_DAKIKA for g in onceki) < SURE_ONCEKI_EN_AZ:
        return None, None

    son_dk = tuple(dakikalar.get(g, 0) for g in son)
    return ("lost" if all(d < SURE_DAKIKA for d in son_dk) else "regular"), son_dk
