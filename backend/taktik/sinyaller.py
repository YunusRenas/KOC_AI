"""Takım verisinden adı konmuş ölçümler (sinyaller). Saf fonksiyonlar: veritabanı yok.

Her sinyal: değer + dayandığı örnek sayısı + örneğin cinsi (güven notu buradan çıkar).
Veri yoksa değer None olur; o sinyale dayanan kural "veri yok" sayılır, öneri vermez.

Adlar kural dosyalarında `rakip.<ad>` ve `biz.<ad>` olarak geçer; aynı ölçümler iki taraf için hesaplanır.
"""

from dataclasses import dataclass, field

import pandas as pd

from opponent import DURUM_GRUBU, GOL_TURLERI, _kendi, _rakip


@dataclass(frozen=True)
class Sinyal:
    deger: object
    ornek: int
    tur: str                 # mac | gol | sut | oyuncu | durum (anlık bilgi: ad, eksikler — her zaman sağlam)
    etiket: str | None = None


@dataclass
class TakimVerisi:
    kulup: dict
    analiz: dict | None
    maclar: pd.DataFrame
    oyuncular: pd.DataFrame
    olaylar: pd.DataFrame
    sutlar: pd.DataFrame
    eksikler: list
    istatistik: dict = field(default_factory=dict)       # player_id → player_season_stats.stats
    lig_baski: list = field(default_factory=list)        # aynı ligdeki diğer takımların baskı toplamları


# FotMob şut koordinatları metre: x 0–105 (rakip kaleye doğru), y 0–68. Ceza sahası: x ≥ 88,5 ve y 13,84–54,16
CEZA_SAHASI = (88.5, 13.84, 54.16)

DILIM_SAYISI = 6
GOL_TURU_ADLARI = {"corner": "korner", "set_piece": "duran_top", "counter": "kontra", "penalty": "penalti"}


def _pay(pay, payda, tur):
    return Sinyal(pay / payda if payda else None, int(payda or 0), tur)


def _bos(tur="mac"):
    return Sinyal(None, 0, tur)


# ---------------- maç verisinden ----------------

def _genel(t):
    o, n = t.analiz["summary"], t.analiz["summary"]["matches"]
    mac = lambda deger, ornek=n: Sinyal(deger, int(ornek), "mac")        # noqa: E731
    sahip = t.maclar.possession.dropna() if "possession" in t.maclar else pd.Series(dtype=float)

    return {
        "mac_sayisi": mac(n), "puan_ort": mac(o["ppg"]),
        "gol_ort": mac(o["goals_for"] / n if n else None), "yenen_ort": mac(o["goals_against"] / n if n else None),
        "xg_ort": mac(o["xg_for_avg"], o["xg_matches"]), "xg_yenen_ort": mac(o["xg_against_avg"], o["xg_matches"]),
        "topa_sahip_olma": mac(o["possession_avg"], len(sahip)),
        "ic_saha_puan": mac(o["home"]["ppg"], o["home"]["matches"]),
        "deplasman_puan": mac(o["away"]["ppg"], o["away"]["matches"]),
        "gol_yemeden_payi": _pay(o["clean_sheets"], n, "mac"),
    }


def _zamanlama(t):
    z = t.analiz["goal_timing"]
    sonuc = {}
    for ad, liste in (("atilan", z["scored"]), ("yenen", z["conceded"])):
        toplam = sum(liste)
        for i in range(DILIM_SAYISI):
            sonuc[f"{ad}_dilim_payi_{i}"] = _pay(liste[i], toplam, "gol")
        sonuc[f"ilk_yari_{ad}_payi"] = _pay(sum(liste[:3]), toplam, "gol")
    sonuc |= {"ilk15_yenen_payi": sonuc["yenen_dilim_payi_0"], "son15_atilan_payi": sonuc["atilan_dilim_payi_5"],
              "son15_yenen_payi": sonuc["yenen_dilim_payi_5"]}
    return sonuc


def _gol_turleri(t):
    """Yalnız durum bilgisi olan (FotMob) maçlardaki goller; diğer kaynaklarda tür bilinmez → None."""

    detayli = t.maclar[t.maclar.source == "fotmob"]
    goller = t.olaylar[t.olaylar.type.isin(GOL_TURLERI)] if not t.olaylar.empty else t.olaylar
    sonuc = {}

    for ek, df in (("gol", _kendi(goller, detayli) if not detayli.empty else goller.iloc[0:0]),
                   ("yenen", _rakip(goller, detayli) if not detayli.empty else goller.iloc[0:0])):
        say = {ad: 0 for ad in GOL_TURU_ADLARI.values()}
        for g in df.itertuples():
            tur = "penalty" if g.penalty else DURUM_GRUBU.get(g.situation) if g.type != "own_goal" else None
            if tur in GOL_TURU_ADLARI:
                say[GOL_TURU_ADLARI[tur]] += 1
        n = len(df)
        for ad, adet in say.items():
            sonuc[f"{ad}_{ek}_payi"] = _pay(adet, n, "gol")
        sonuc["siniflanan_gol" if ek == "gol" else "siniflanan_yenen"] = Sinyal(n or None, n, "gol")
    return sonuc


def _ceza_sahasinda(df):
    x0, y0, y1 = CEZA_SAHASI
    return (df.x >= x0) & df.y.between(y0, y1)


def _sutlar(t):
    if t.sutlar.empty:
        return {ad: _bos("sut") for ad in ("kafa_sut_payi", "uzak_sut_payi", "sut_basi_xg", "yenen_kafa_sut_payi",
                                           "yenen_sut_basi_xg")}
    kendi, rakip = _kendi(t.sutlar, t.maclar), _rakip(t.sutlar, t.maclar)
    n, m = len(kendi), len(rakip)
    return {
        "kafa_sut_payi": _pay(int((kendi.shot_type == "Header").sum()), n, "sut"),
        "uzak_sut_payi": _pay(int((~_ceza_sahasinda(kendi)).sum()), n, "sut"),
        "sut_basi_xg": Sinyal(float(kendi.xg.mean()) if n else None, n, "sut"),
        "yenen_kafa_sut_payi": _pay(int((rakip.shot_type == "Header").sum()), m, "sut"),
        "yenen_sut_basi_xg": Sinyal(float(rakip.xg.mean()) if m else None, m, "sut"),
    }


def _dizilis(t):
    d = t.analiz["formations"]
    if not d:
        return {ad: _bos() for ad in ("en_cok_dizilis", "dizilis_payi", "dizilis_cesidi", "dizilise_gore_puan")}
    toplam = sum(x["matches"] for x in d)
    return {
        "en_cok_dizilis": Sinyal(d[0]["formation"], d[0]["matches"], "mac"),
        "dizilis_payi": Sinyal(d[0]["share"], toplam, "mac"),
        "dizilis_cesidi": Sinyal(len(d), toplam, "mac"),
        "dizilise_gore_puan": Sinyal({x["formation"]: (3 * x["w"] + x["d"]) / x["matches"] for x in d}, toplam, "mac"),
    }


def _oyuncular(t):
    gf = t.analiz["summary"]["goals_for"]
    kilit = t.analiz["key_players"]
    golcu = max(kilit, key=lambda o: o["goals"], default=None)
    eksik_id = {e.get("player_id") for e in t.eksikler if e.get("player_id")}
    sonuc = {
        "eksik_sayisi": Sinyal(len(t.eksikler), 1, "durum"),
        "eksik_pozisyonlar": Sinyal([e["sub_position"] for e in t.eksikler if e.get("sub_position")], 1, "durum"),
        "kilit_eksik": Sinyal(any(o["player_id"] in eksik_id for o in kilit[:3] if o["player_id"]), 1, "durum"),
    }
    if golcu and golcu["goals"] and gf:
        sonuc["gol_bagimliligi"] = Sinyal(golcu["goals"] / gf, gf, "gol", golcu["name"])
        sonuc["en_golcu"] = Sinyal(golcu["goals"], gf, "gol", golcu["name"])
    else:
        sonuc["gol_bagimliligi"], sonuc["en_golcu"] = _bos("gol"), _bos("gol")
    return sonuc


def _disiplin(t):
    n = t.analiz["summary"]["matches"]
    kartlar = _kendi(t.olaylar, t.maclar) if not t.olaylar.empty else t.olaylar
    sari = int(kartlar.type.isin(["yellow", "second_yellow"]).sum()) if not kartlar.empty else 0
    kirmizi = int(kartlar.type.isin(["red", "second_yellow"]).sum()) if not kartlar.empty else 0

    ilk = None, 0
    if not t.oyuncular.empty and "minute_in" in t.oyuncular:
        giren = t.oyuncular[t.oyuncular.minute_in.fillna(0) > 0]
        mac_basi = giren.groupby("match_id").minute_in.min()
        ilk = (float(mac_basi.mean()) if len(mac_basi) else None), len(mac_basi)

    return {"sari_ort": Sinyal(sari / n if n else None, n, "mac"), "kirmizi_toplam": Sinyal(kirmizi, n, "mac"),
            "ilk_degisiklik_dk": Sinyal(ilk[0], ilk[1], "mac")}


_MAC_HESAPLARI = (_genel, _zamanlama, _gol_turleri, _sutlar, _dizilis, _oyuncular, _disiplin)
MAC_SINYAL_ADLARI = (
    ["ad", "mac_sayisi", "puan_ort", "gol_ort", "yenen_ort", "xg_ort", "xg_yenen_ort", "topa_sahip_olma",
     "ic_saha_puan", "deplasman_puan", "gol_yemeden_payi"]
    + [f"{a}_dilim_payi_{i}" for a in ("atilan", "yenen") for i in range(DILIM_SAYISI)]
    + ["ilk_yari_atilan_payi", "ilk_yari_yenen_payi", "ilk15_yenen_payi", "son15_atilan_payi", "son15_yenen_payi"]
    + [f"{t}_{e}_payi" for t in GOL_TURU_ADLARI.values() for e in ("gol", "yenen")] + ["siniflanan_gol", "siniflanan_yenen"]
    + ["kafa_sut_payi", "uzak_sut_payi", "sut_basi_xg", "yenen_kafa_sut_payi", "yenen_sut_basi_xg"]
    + ["en_cok_dizilis", "dizilis_payi", "dizilis_cesidi", "dizilise_gore_puan"]
    + ["gol_bagimliligi", "en_golcu", "kilit_eksik", "eksik_sayisi", "eksik_pozisyonlar"]
    + ["sari_ort", "kirmizi_toplam", "ilk_degisiklik_dk"]
)


def mac_sinyalleri(t):
    """Ön eksiz adlar ("korner_gol_payi"). Maç verisi yoksa yalnız ad ve maç sayısı (0) dolu."""

    sonuc = {ad: _bos() for ad in MAC_SINYAL_ADLARI}
    sonuc["ad"] = Sinyal(t.kulup.get("name"), 1, "durum")
    sonuc["mac_sayisi"] = Sinyal(0, 0, "mac")
    if t.analiz is None or not t.analiz["summary"]["matches"]:
        return sonuc
    for hesap in _MAC_HESAPLARI:
        sonuc |= hesap(t)
    return sonuc


def hesapla(rakip, biz=None):
    sonuc = {f"rakip.{k}": v for k, v in mac_sinyalleri(rakip).items()}
    if biz is not None:
        sonuc |= {f"biz.{k}": v for k, v in mac_sinyalleri(biz).items()}
    return sonuc


BILINEN_SINYALLER = frozenset(f"{kok}.{ad}" for kok in ("rakip", "biz") for ad in MAC_SINYAL_ADLARI)
