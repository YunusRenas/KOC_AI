"""Takım verisinden adı konmuş ölçümler (sinyaller). Saf fonksiyonlar: veritabanı yok.

Her sinyal: değer + dayandığı örnek sayısı + örneğin cinsi (güven notu buradan çıkar).
Veri yoksa değer None olur; o sinyale dayanan kural "veri yok" sayılır, öneri vermez.

Adlar kural dosyalarında `rakip.<ad>` ve `biz.<ad>` olarak geçer; aynı ölçümler iki taraf için hesaplanır.
"""

import logging
from dataclasses import dataclass, field

import pandas as pd

from opponent import DURUM_GRUBU, GOL_TURLERI, _kendi, _rakip


log = logging.getLogger(__name__)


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
    baski_kendi: float | None = None                     # kendi baskı toplamı, lig tablosuyla aynı yöntemle
    oyun: dict | None = None                             # 8.7b oyun yapısı (opponent_play_veri.oyun_verisi)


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


def _ilk11_eksikleri(t):
    """Son maçların en az yarısında ilk 11'de başlamış eksiklerin pozisyonları (yedeğin eksikliği önemsiz)."""

    n = t.analiz["summary"]["matches"]
    if t.oyuncular.empty or not n:
        return []
    baslayan = t.oyuncular[t.oyuncular.starter.fillna(False).astype(bool)].dropna(subset=["player_id"])
    baslama = baslayan.groupby(baslayan.player_id.astype(int)).match_id.nunique()
    duzenli = {pid for pid, adet in baslama.items() if adet / n >= 0.5}
    return [e["sub_position"] for e in t.eksikler if e.get("player_id") in duzenli and e.get("sub_position")]


def _oyuncular(t):
    gf = t.analiz["summary"]["goals_for"]
    kilit = t.analiz["key_players"]
    golcu = max(kilit, key=lambda o: o["goals"], default=None)
    eksik_id = {e.get("player_id") for e in t.eksikler if e.get("player_id")}
    sonuc = {
        "eksik_sayisi": Sinyal(len(t.eksikler), 1, "durum"),
        "eksik_pozisyonlar": Sinyal([e["sub_position"] for e in t.eksikler if e.get("sub_position")], 1, "durum"),
        "eksik_ilk11_pozisyonlar": Sinyal(_ilk11_eksikleri(t), 1, "durum"),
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
    + ["gol_bagimliligi", "en_golcu", "kilit_eksik", "eksik_sayisi", "eksik_pozisyonlar", "eksik_ilk11_pozisyonlar"]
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
        try:
            sonuc |= hesap(t)
        except Exception:                   # beklenmedik veri: o grubun sinyalleri "veri yok" kalır
            log.exception("sinyal hesabı başarısız: %s (kulüp %s)", hesap.__name__, t.kulup.get("id"))
    return sonuc


# ---------------- oyuncu istatistiklerinden ----------------
# Muhtemel 11'in sezon istatistikleri (FotMob: 90 dk başına değer + pozisyondakilere göre yüzdelik).
# x/y yalnız diziliş şemasındaki yerdir (gerçek ortalama konum değil): sadece rolü bulmak için kullanılır.

def _ist(istatistik, pid, anahtar, alan="per90"):
    x = (istatistik.get(pid) or {}).get(anahtar)
    if not x:
        return None
    deger = x.get(alan) if x.get(alan) is not None else x.get("pct" if alan == "pct90" else "value")
    return None if deger is None else float(deger)


def _xi(t):
    xi = (t.analiz or {}).get("probable_xi") or {}
    return [o for o in xi.get("players") or [] if o.get("player_id")]


def bek_yuvasi_mi(o):
    """Şemada savunma ya da kanat-bek sırasında (kaleci değil, orta saha önü değil) en geniş yuvalar."""
    return 0.15 < o["x"] < 0.55 and abs(o["y"] - 0.5) >= 0.3


def _kanat_mi(o):
    return o["x"] >= 0.55 and abs(o["y"] - 0.5) >= 0.3


def _toplam(xi, istatistik, anahtar):
    """11'in toplamı; verisi olmayan oyuncular için ortalama kullanılır (ölçek 11 oyuncu)."""
    degerler = [d for o in xi if (d := _ist(istatistik, o["player_id"], anahtar)) is not None]
    return (sum(degerler) / len(degerler) * len(xi) if degerler else None), len(degerler)


def baski_toplami(xi, istatistik):
    return _toplam(xi, istatistik, "poss_won_att_3rd_team_title")[0] if xi else None


def _dilim(deger, dagilim):
    if deger is None or not dagilim:
        return None
    return 100 * sum(d < deger for d in dagilim) / len(dagilim)


def _ortalama(xi, istatistik, anahtarlar, alan="pct90"):
    degerler = [d for o in xi for a in anahtarlar if (d := _ist(istatistik, o["player_id"], a, alan)) is not None]
    return (sum(degerler) / len(degerler) if degerler else None)


def _lider(xi, istatistik, anahtar, alan, filtre=lambda o: True):
    adaylar = [(d, o) for o in xi if filtre(o) and (d := _ist(istatistik, o["player_id"], anahtar, alan)) is not None]
    if not adaylar:
        return _bos("oyuncu")
    d, o = max(adaylar, key=lambda a: a[0])
    return Sinyal(round(d), len(adaylar), "oyuncu", o["name"])


def _pay_dagilimi(xi, istatistik, anahtar):
    degerler = [(o, d) for o in xi if (d := _ist(istatistik, o["player_id"], anahtar)) is not None]
    return degerler, sum(d for _, d in degerler)


OYUNCU_SINYAL_ADLARI = ["hucum_bolgesi_top_kazanma", "top_kazanma", "savunma_hareketi", "baski_dilimi",
                        "bek_hucum_dilimi", "sag_bek_hucum_dilimi", "sol_bek_hucum_dilimi",
                        "hat_kiran_pas_lideri", "orta_yuku_sag", "orta_yuku_sol", "uzun_top_payi",
                        "kosu_mesafesi_ort", "sprint_ort"]
BIZ_SINYAL_ADLARI = ["en_iyi_hava_topu", "en_iyi_calimci_kanat", "uzun_top_isabeti_dilimi", "kilit_pas_lideri",
                     "kazanma_olasiligi", "guc_farki"]          # son ikisini motor maç modelinden ekler
BEK_ISTATISTIKLERI = ("crosses_succeeeded", "touches_opp_box")


def oyuncu_sinyalleri(t, kendi_mi):
    xi, ist = _xi(t), t.istatistik
    adlar = OYUNCU_SINYAL_ADLARI + (BIZ_SINYAL_ADLARI[:4] if kendi_mi else [])
    sonuc = {ad: _bos("oyuncu") for ad in adlar}
    if not xi:
        return sonuc

    for ad, anahtar in (("hucum_bolgesi_top_kazanma", "poss_won_att_3rd_team_title"), ("top_kazanma", "recoveries"),
                        ("savunma_hareketi", "defensive_actions")):
        deger, n = _toplam(xi, ist, anahtar)
        sonuc[ad] = Sinyal(deger, n, "oyuncu")
    baski = sonuc["hucum_bolgesi_top_kazanma"]
    # Dilim lig tablosuyla aynı yöntemle (en çok dakika alan 11) hesaplanan değerden; yoksa muhtemel 11'den
    kendi = t.baski_kendi if t.baski_kendi is not None else baski.deger
    sonuc["baski_dilimi"] = Sinyal(_dilim(kendi, t.lig_baski), baski.ornek, "oyuncu")

    # Her bek için orta + ceza sahasında topla buluşma yüzdeliklerinin ortalaması; genel değer beklerin ortalaması
    bek_degeri = [(o, d) for o in xi if bek_yuvasi_mi(o) and (d := _ortalama([o], ist, BEK_ISTATISTIKLERI)) is not None]
    for ad, secim in (("bek_hucum_dilimi", lambda o: True), ("sag_bek_hucum_dilimi", lambda o: o["y"] > 0.5),
                      ("sol_bek_hucum_dilimi", lambda o: o["y"] < 0.5)):
        degerler = [d for o, d in bek_degeri if secim(o)]
        sonuc[ad] = Sinyal(sum(degerler) / len(degerler) if degerler else None, len(degerler), "oyuncu")

    paslar, toplam = _pay_dagilimi(xi, ist, "line_breaking_passes")
    if toplam:
        o, d = max(paslar, key=lambda a: a[1])
        sonuc["hat_kiran_pas_lideri"] = Sinyal(d / toplam, len(paslar), "oyuncu", o["name"])
    ortalar, toplam = _pay_dagilimi(xi, ist, "crosses_succeeeded")
    if toplam:
        sonuc["orta_yuku_sag"] = Sinyal(sum(d for o, d in ortalar if o["y"] > 0.5) / toplam, len(ortalar), "oyuncu")
        sonuc["orta_yuku_sol"] = Sinyal(sum(d for o, d in ortalar if o["y"] < 0.5) / toplam, len(ortalar), "oyuncu")
    uzun, n_uzun = _pay_dagilimi(xi, ist, "long_balls_accurate")
    pas, _ = _pay_dagilimi(xi, ist, "successful_passes")
    if pas and sum(d for _, d in pas):
        sonuc["uzun_top_payi"] = Sinyal(n_uzun / sum(d for _, d in pas), len(uzun), "oyuncu")

    for ad, anahtar in (("kosu_mesafesi_ort", "physical_metrics_distance_covered"),
                        ("sprint_ort", "physical_metrics_number_of_sprints")):
        degerler = [d for o in xi if (d := _ist(ist, o["player_id"], anahtar)) is not None]
        sonuc[ad] = Sinyal(sum(degerler) / len(degerler) if degerler else None, len(degerler), "oyuncu")

    if kendi_mi:
        sonuc["en_iyi_hava_topu"] = _lider(xi, ist, "aerials_won_percent", "pct90")
        sonuc["en_iyi_calimci_kanat"] = _lider(xi, ist, "dribbles_succeeded", "pct90", _kanat_mi)
        sonuc["kilit_pas_lideri"] = _lider(xi, ist, "chances_created", "pct90")
        verili = [o for o in xi if _ist(ist, o["player_id"], "long_ball_succeeeded_accuracy", "pct90") is not None]
        sonuc["uzun_top_isabeti_dilimi"] = Sinyal(_ortalama(xi, ist, ["long_ball_succeeeded_accuracy"]), len(verili), "oyuncu")
    return sonuc


# ---------------- oyun yapısından (8.7c) ----------------
# Son N maçın dokunuşları (kanat / üçte bir payları, bekin gerçek konumu) ve maç istatistikleri (oyun kurucu).
# Pay sinyalleri 0-1; bek ileri çıkışı metre (gerçek ortalama x − kâğıttaki x). Örnek: dayandığı maç sayısı.
# Kanat ve üçte bir payları takımlar arasında çok dar aralıkta (kanat ~%33-38): kurallar farka bakar
# (kanat_farki = sol − sağ, blok_farki = hücum − kendi üçte biri; kullanıcı kararı 2026-11-01).
# Oyun kurucu: kilit pasörler arasında takım paslarından en büyük payı alan oyuncu.

OYUN_SINYAL_ADLARI = ["sol_kanat_payi", "orta_payi", "sag_kanat_payi", "kanat_farki", "hucum_ucte_bir_payi",
                      "kendi_ucte_bir_payi", "blok_farki", "sol_bek_ileri_m", "sag_bek_ileri_m", "oyun_kurucu_pas_payi",
                      "oyun_kurucu_pozisyon"]


def _bek_ileri(xi, sekil):
    """Taraf → bekin kâğıttan ne kadar önde oynadığı (m). Yuva yoksa ya da gerçek konum yoksa None."""

    konum = {o["player_id"]: o for o in (sekil or {}).get("players") or []}
    sonuc = {"sol": None, "sag": None}
    for taraf, secim in (("sol", lambda o: o["y"] < 0.5), ("sag", lambda o: o["y"] >= 0.5)):
        bekler = [o for o in xi if bek_yuvasi_mi(o) and secim(o)]
        if not bekler:
            continue
        bek = max(bekler, key=lambda o: abs(o["y"] - 0.5))
        k = konum.get(bek["player_id"])
        if k and k.get("real") and k.get("paper"):
            sonuc[taraf] = k["real"]["x"] - k["paper"]["x"]
    return sonuc


def oyun_sinyalleri(t):
    """Ön eksiz adlar. `t.oyun` yoksa ya da ilgili bölüm boşsa sinyal "veri yok"."""

    sonuc = {ad: _bos("mac") for ad in OYUN_SINYAL_ADLARI}
    o = t.oyun
    if not o:
        return sonuc
    dokunus, istat = (o.get("based_on") or {}).get("touches", 0), (o.get("based_on") or {}).get("stats", 0)

    bolge = o.get("zones") or {}
    for ad, grup, anahtar in (("sol_kanat_payi", "lanes", "left"), ("orta_payi", "lanes", "center"),
                              ("sag_kanat_payi", "lanes", "right"), ("hucum_ucte_bir_payi", "thirds", "final"),
                              ("kendi_ucte_bir_payi", "thirds", "own")):
        deger = (bolge.get(grup) or {}).get(anahtar)
        if deger is not None:
            sonuc[ad] = Sinyal(deger / 100, dokunus, "mac")
    for ad, a, b in (("kanat_farki", "sol_kanat_payi", "sag_kanat_payi"),
                     ("blok_farki", "hucum_ucte_bir_payi", "kendi_ucte_bir_payi")):
        if sonuc[a].deger is not None and sonuc[b].deger is not None:
            # yuvarla: 0.37 − 0.33 = 0.03999… eşikte (≥ 0.04) kuralı kaçırırdı; asistan tamsayı yüzdeyle bakar
            sonuc[ad] = Sinyal(round(sonuc[a].deger - sonuc[b].deger, 4), dokunus, "mac")

    for taraf, metre in _bek_ileri(_xi(t), o.get("average_shape")).items():
        if metre is not None:
            sonuc[f"{taraf}_bek_ileri_m"] = Sinyal(metre, dokunus, "mac")

    pasorler = [p for p in o.get("playmakers") or [] if p.get("pass_share") is not None]
    if pasorler:
        p = max(pasorler, key=lambda p: p["pass_share"])
        if p.get("pass_share") is not None:
            sonuc["oyun_kurucu_pas_payi"] = Sinyal(p["pass_share"] / 100, istat, "mac", p.get("name"))
        if p.get("chances_created") is not None:
            sonuc["oyun_kurucu_pozisyon"] = Sinyal(p["chances_created"], istat, "mac", p.get("name"))
    return sonuc


def hesapla(rakip, biz=None):
    def taraf(t, kendi_mi):
        return mac_sinyalleri(t) | oyuncu_sinyalleri(t, kendi_mi) | oyun_sinyalleri(t)

    sonuc = {f"rakip.{k}": v for k, v in taraf(rakip, False).items()}
    if biz is not None:
        sonuc |= {f"biz.{k}": v for k, v in taraf(biz, True).items()}
    return sonuc


BILINEN_SINYALLER = frozenset(
    [f"{kok}.{ad}" for kok in ("rakip", "biz") for ad in MAC_SINYAL_ADLARI + OYUNCU_SINYAL_ADLARI + OYUN_SINYAL_ADLARI]
    + [f"biz.{ad}" for ad in BIZ_SINYAL_ADLARI]
)
