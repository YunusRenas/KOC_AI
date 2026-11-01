"""Rakip oyun yapısı hesapları (8.7b): ortalama diziliş, bölgeler, kilit pasörler, zayıf halkalar."""

import pandas as pd
import pytest

from opponent_play import bolgeler, ortalama_dizilis


TAKIM = "fm:1"
RAKIP = "fm:2"


def _xi(oyuncular, formation="4-4-2"):
    """oyuncular: [(ref, x, y)] (0-1 kâğıt koordinatı)."""

    return {"formation": formation, "based_on_matches": 5, "players": [
        {"player_ref": ref, "player_id": i + 1, "name": f"Oyuncu {ref}", "position": "34", "x": x, "y": y,
         "confidence": 0.8}
        for i, (ref, x, y) in enumerate(oyuncular)
    ]}


def _dokunus(satirlar):
    """satirlar: [(match_id, team_ref, player_ref, xs, ys)]."""

    return pd.DataFrame(satirlar, columns=["match_id", "team_ref", "player_ref", "xs", "ys"])


def _ayni_nokta(ref, x, y, n=30, mac=1, takim=TAKIM):
    return (mac, takim, ref, [x] * n, [y] * n)


# ---------------- ortalama diziliş ----------------

def test_kagit_metreye_cevrilir():
    s = ortalama_dizilis(_xi([("fm:10", 0.3, 0.85)]), _dokunus([_ayni_nokta("fm:10", 31.5, 57.8)]), TAKIM)
    assert s["formation"] == "4-4-2"
    assert s["players"][0]["paper"] == {"x": 31.5, "y": 57.8}
    assert s["players"][0]["player_id"] == 1 and s["players"][0]["position"] == "34"


def test_gercek_yer_dokunus_ortalamasi():
    d = _dokunus([(1, TAKIM, "fm:10", [40, 50], [60, 62]), (2, TAKIM, "fm:10", [44], [58])])
    s = ortalama_dizilis(_xi([("fm:10", 0.4, 0.9)]), d, TAKIM)
    o = s["players"][0]
    assert o["touches"] == 3
    assert o["real"] is None  # 30'dan az


def test_gercek_yer_ortalamasi_30_ve_ustu():
    xs = [40, 50] * 15
    ys = [60, 62] * 15
    s = ortalama_dizilis(_xi([("fm:10", 0.4, 0.9)]), _dokunus([(1, TAKIM, "fm:10", xs, ys)]), TAKIM)
    assert s["players"][0]["real"] == {"x": 45.0, "y": 61.0}


def test_az_dokunus_real_null():
    s29 = ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), _dokunus([_ayni_nokta("fm:10", 50, 30, n=29)]), TAKIM)
    s30 = ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), _dokunus([_ayni_nokta("fm:10", 50, 30, n=30)]), TAKIM)
    assert s29["players"][0]["real"] is None and s29["players"][0]["touches"] == 29
    assert s30["players"][0]["real"] == {"x": 50.0, "y": 30.0}


def test_dokunussuz_oyuncu():
    xi = _xi([("fm:10", 0.5, 0.5), ("fm:11", 0.6, 0.2)])
    s = ortalama_dizilis(xi, _dokunus([_ayni_nokta("fm:10", 80, 34)]), TAKIM)
    yeni = next(o for o in s["players"] if o["player_id"] == 2)
    assert yeni["real"] is None and yeni["touches"] == 0
    assert all(n["player_id"] != 2 for n in s["notes"])


def test_sapma_notlari():
    # Kâğıt x=0.5 (52.5 m); gerçek yer x ekseninde 9.9, 10.5, 12, 20, 15 m önde
    farklar = [9.9, 10.5, 12, 20, 15]
    xi = _xi([(f"fm:{i}", 0.5, 0.5) for i in range(5)])
    d = _dokunus([_ayni_nokta(f"fm:{i}", 52.5 + f, 34) for i, f in enumerate(farklar)])
    notlar = ortalama_dizilis(xi, d, TAKIM)["notes"]
    assert [n["meters"] for n in notlar] == [20, 15, 12]
    assert [n["player_id"] for n in notlar] == [4, 5, 3]
    assert all(n["kind"] == "forward" for n in notlar)
    assert notlar[0]["name"] == "Oyuncu fm:3"


@pytest.mark.parametrize("dx, dy, tur, metre", [
    (14, 3, "forward", 14), (-2, -11, "left", 11), (-12, 0, "back", 12), (0, 11, "right", 11),
])
def test_sapma_yonu(dx, dy, tur, metre):
    xi = _xi([("fm:10", 0.5, 0.5)])
    s = ortalama_dizilis(xi, _dokunus([_ayni_nokta("fm:10", 52.5 + dx, 34 + dy)]), TAKIM)
    assert s["notes"] == [{"player_id": 1, "name": "Oyuncu fm:10", "kind": tur, "meters": metre}]


def test_karsi_takim_haric():
    xi = _xi([("fm:10", 0.5, 0.5)])
    d = _dokunus([_ayni_nokta("fm:10", 50, 30), _ayni_nokta("fm:10", 100, 60, takim=RAKIP),
                  _ayni_nokta("fm:99", 10, 10, takim=RAKIP)])
    s = ortalama_dizilis(xi, d, TAKIM)
    assert s["players"][0]["real"] == {"x": 50.0, "y": 30.0} and s["players"][0]["touches"] == 30
    b = bolgeler(d, TAKIM, frozenset())
    assert sum(b["grid"]) == pytest.approx(30)


def test_dokunus_yoksa_none():
    bos = _dokunus([])
    assert ortalama_dizilis(_xi([("fm:10", 0.5, 0.5)]), bos, TAKIM) is None
    assert ortalama_dizilis(None, _dokunus([_ayni_nokta("fm:10", 50, 30)]), TAKIM) is None
    assert bolgeler(bos, TAKIM, frozenset()) is None
    assert bolgeler(_dokunus([_ayni_nokta("fm:10", 50, 30, takim=RAKIP)]), TAKIM, frozenset()) is None


# ---------------- bölgeler ----------------

def test_bolge_yuzdeleri():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50, 50], [10, 10, 30, 50])])
    assert bolgeler(d, TAKIM, frozenset())["lanes"] == {"left": 50, "center": 25, "right": 25}


def test_bolge_ucte_bir_sinirlari():
    d = _dokunus([(1, TAKIM, "fm:10", [34.9, 35, 70, 105], [30, 30, 30, 30])])
    assert bolgeler(d, TAKIM, frozenset())["thirds"] == {"own": 25, "middle": 25, "final": 50}


def test_bolge_kanat_sinirlari():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50, 50], [0, 22.6, 22.7, 68])])
    assert bolgeler(d, TAKIM, frozenset())["lanes"] == {"left": 50, "center": 25, "right": 25}


def test_bolge_toplam_100():
    d = _dokunus([(1, TAKIM, "fm:10", [50, 50, 50], [10, 30, 50])])
    b = bolgeler(d, TAKIM, frozenset())
    assert sum(b["lanes"].values()) == 100 and sorted(b["lanes"].values()) == [33, 33, 34]
    assert sum(b["thirds"].values()) == 100


def test_kaleci_haric_yuzdelerde():
    d = _dokunus([_ayni_nokta("fm:1", 5, 34, n=10), _ayni_nokta("fm:10", 80, 10, n=10)])
    b = bolgeler(d, TAKIM, frozenset({"fm:1"}))
    assert b["lanes"] == {"left": 100, "center": 0, "right": 0}
    assert b["thirds"] == {"own": 0, "middle": 0, "final": 100}
    assert sum(b["grid"]) == pytest.approx(20)


def test_kaleci_bilgisi_yok_ama_xi_kaleci():
    xi = _xi([("fm:1", 0.1, 0.5), ("fm:10", 0.6, 0.2)])
    d = _dokunus([_ayni_nokta("fm:1", 5, 34, n=10), _ayni_nokta("fm:10", 80, 10, n=10)])
    b = bolgeler(d, TAKIM, frozenset(), xi=xi)
    assert b["lanes"] == {"left": 100, "center": 0, "right": 0}
    assert sum(b["grid"]) == pytest.approx(20)


def test_izgara_mac_sayisina_bolunur():
    d = _dokunus([(1, TAKIM, "fm:10", [52, 52, 52, 52], [30, 30, 30, 30]), (2, TAKIM, "fm:10", [90], [60])])
    b = bolgeler(d, TAKIM, frozenset())
    assert (b["cols"], b["rows"], len(b["grid"])) == (21, 14, 294)
    assert max(b["grid"]) == 2.0
    assert sum(b["grid"]) == pytest.approx(2.5)


def test_izgara_sinir_noktalari():
    d = _dokunus([(1, TAKIM, "fm:10", [105, 0], [68, 0])])
    b = bolgeler(d, TAKIM, frozenset())
    assert b["grid"][13 * 21 + 20] == 1.0 and b["grid"][0] == 1.0


# ---------------- kilit pasörler ----------------

from opponent_play import aday_oyuncular, adlari_uygula, kilit_pasorler, oyun_yapisi, zayif_halkalar  # noqa: E402


def _ist(satirlar):
    """satirlar: dict listesi; eksik sütunlar varsayılanla doldurulur."""

    varsayilan = {"match_id": 1, "team_ref": TAKIM, "player_ref": "fm:10", "player_id": 10, "name": "A",
                  "is_goalkeeper": False, "minutes": 90.0, "chances_created": 0.0, "passes_final_third": 0.0,
                  "xa": 0.0, "passes_ok": 0.0, "passes_total": 0.0}
    return pd.DataFrame([{**varsayilan, **s} for s in satirlar])


def test_kilit_pasor_180_dk_esigi():
    d = _ist([{"player_ref": "fm:10", "player_id": 10, "minutes": 179.0},
              {"player_ref": "fm:11", "player_id": 11, "minutes": 180.0}])
    assert [p["player_id"] for p in kilit_pasorler(d, TAKIM)] == [11]


def test_kilit_pasor_p90_ve_pay():
    d = _ist([
        {"match_id": 1, "chances_created": 3.0, "passes_ok": 32.0, "passes_total": 40.0, "xa": 0.3,
         "passes_final_third": 4.0},
        {"match_id": 2, "chances_created": 1.0, "passes_ok": 48.0, "passes_total": 60.0, "xa": 0.1,
         "passes_final_third": 2.0},
        {"match_id": 1, "player_ref": "fm:11", "player_id": 11, "minutes": 10.0, "passes_total": 400.0},
    ])
    p = kilit_pasorler(d, TAKIM)[0]
    assert p == {"player_id": 10, "name": "A", "minutes": 180, "chances_created": 2.0, "passes_final_third": 3.0,
                 "xa": 0.2, "pass_pct": 80, "pass_share": 20}


def test_kilit_pasor_siralama():
    satirlar = []
    for pid, ch, pas, dk in [(1, 4, 10, 200), (2, 4, 30, 200), (3, 4, 30, 400), (4, 1, 0, 200), (5, 2, 0, 200),
                             (6, 3, 0, 200)]:
        satirlar.append({"player_ref": f"fm:{pid}", "player_id": pid, "minutes": float(dk),
                         "chances_created": ch * dk / 90, "passes_total": float(pas), "passes_ok": float(pas)})
    sira = [p["player_id"] for p in kilit_pasorler(_ist(satirlar), TAKIM)]
    assert sira == [3, 2, 1, 6, 5]


def test_kilit_pasor_kaleci_haric():
    d = _ist([{"player_ref": "fm:1", "player_id": 1, "is_goalkeeper": True, "minutes": 900.0, "chances_created": 9.0}])
    assert kilit_pasorler(d, TAKIM) == []


def test_xa_yoksa_null():
    d = _ist([{"minutes": 200.0, "xa": None}])
    assert kilit_pasorler(d, TAKIM)[0]["xa"] is None


def test_pas_toplami_sifir():
    d = _ist([{"minutes": 200.0, "passes_ok": None, "passes_total": None}])
    p = kilit_pasorler(d, TAKIM)[0]
    assert p["pass_share"] is None and p["pass_pct"] is None


def test_kilit_pasor_karsi_takim_haric():
    d = _ist([{"minutes": 200.0, "passes_total": 50.0},
              {"team_ref": RAKIP, "player_ref": "fm:99", "player_id": 99, "minutes": 900.0, "passes_total": 950.0}])
    p = kilit_pasorler(d, TAKIM)
    assert [o["player_id"] for o in p] == [10] and p[0]["pass_share"] == 100


# ---------------- zayıf halkalar ----------------

def _profil(dakika=1200, mevki="DEF", **sinyaller):
    # dispossessed: 100 dokunuş başına top kaybı (dokunuş 50/90 sabit); verilmezse 2 (akranlar arasında orta)
    kayip = sinyaller.get("dispossessed", 2.0)
    stats = {"dribbled_past": {"p90": 1.0, "pct": None, "percentile": sinyaller.get("dribbled_past", 60)},
             "dispossessed": {"p90": kayip * 50 / 100, "pct": None, "percentile": sinyaller.get("disp_p90_pct", 60)},
             "touches": {"p90": 50.0, "pct": None, "percentile": 50},
             "aerial_duels": {"p90": 2.0, "pct": sinyaller.get("aerial_pct"), "percentile": 50},
             "ground_duels": {"p90": 3.0, "pct": sinyaller.get("ground_pct"), "percentile": 50}}
    return {"season": 2026, "competition_ref": "TUR1", "position_group": mevki, "minutes": dakika, "stats": stats}


_GRUP = {"aerial_duels": [40, 50, 60, 70, 45], "ground_duels": [40, 50, 60, 70, 45],
         "dispossessed_per_touch": [1.0, 1.5, 2.0, 2.5, 3.0]}
AKRAN = {(2026, "TUR1", g): _GRUP for g in ("DEF", "MID", "ATT")}  # oyuncu kendi grubunda


def test_aday_oyuncular_birlesim():
    xi = _xi([("fm:1", 0.1, 0.5)] + [(f"fm:{i}", 0.5, 0.5) for i in range(2, 12)])
    for i, o in enumerate(xi["players"]):
        o["player_id"] = i + 1
    d = _ist([{"player_ref": "fm:50", "player_id": 50, "minutes": 200.0},
              {"player_ref": "fm:51", "player_id": None, "minutes": 900.0},
              {"player_ref": "fm:52", "player_id": 52, "minutes": 900.0, "is_goalkeeper": True},
              {"player_ref": "fm:3", "player_id": 3, "minutes": 900.0}])
    adaylar = aday_oyuncular(xi, d, TAKIM)
    kimlikler = [a["player_id"] for a in adaylar]
    assert sorted(kimlikler) == list(range(2, 12)) + [50]
    assert len(kimlikler) == len(set(kimlikler))


def test_zayif_halka_esik():
    adaylar = [{"player_id": 1, "name": "A"}, {"player_id": 2, "name": "B"}]
    sonuc = zayif_halkalar(adaylar, {1: _profil(dribbled_past=25), 2: _profil(dribbled_past=26)}, AKRAN)
    assert [(z["player_id"], z["signal"], z["percentile"]) for z in sonuc] == [(1, "dribbled_past", 25)]
    assert sonuc[0]["position_group"] == "DEF" and sonuc[0]["season_minutes"] == 1200


def test_zayif_halka_en_kotu_sinyal():
    sonuc = zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(dribbled_past=20, aerial_pct=40)}, AKRAN)
    assert (sonuc[0]["signal"], sonuc[0]["percentile"]) == ("aerial_lost", 10)


def test_zayif_halka_top_kaybi_dokunus_basina():
    # 100 dokunuşta 3,5 top kaybı akranların hepsinden kötü → yüzdelik 0; 90 dk başına yüzdeliği (60) önemsiz
    sonuc = zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(dispossessed=3.5)}, AKRAN)
    assert (sonuc[0]["signal"], sonuc[0]["percentile"]) == ("dispossessed", 0)


def test_zayif_halka_cok_top_tasiyan_cezalanmaz():
    # 90 dk başına en çok top kaybeden (yüzdelik 1) ama dokunuş başına akranlar kadar → zayıf halka değil
    assert zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(disp_p90_pct=1, dispossessed=2.0)}, AKRAN) == []


def test_zayif_halka_hucumcuda_ikili_sinyali_yok():
    # Hava topu / yer ikilisi zayıflığı yalnız savunma ve orta sahada sayılır
    adaylar = [{"player_id": 1, "name": "Forvet"}, {"player_id": 2, "name": "Orta saha"}]
    profiller = {1: _profil(mevki="ATT", aerial_pct=10, ground_pct=10),
                 2: _profil(mevki="MID", aerial_pct=40)}
    sonuc = zayif_halkalar(adaylar, profiller, AKRAN)
    assert [(z["player_id"], z["signal"]) for z in sonuc] == [(2, "aerial_lost")]


def test_zayif_halka_isabet_yuzdeligi():
    sonuc = zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(ground_pct=40)}, AKRAN)
    assert (sonuc[0]["signal"], sonuc[0]["percentile"]) == ("ground_lost", 10)


def test_zayif_halka_kucuk_grup():
    kucuk = {(2026, "TUR1", "DEF"): {"aerial_duels": [50, 60, 70, 45], "ground_duels": [50, 60, 70, 45]}}
    assert zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(aerial_pct=10, ground_pct=10)}, kucuk) == []


def test_zayif_halka_450_alti():
    assert zayif_halkalar([{"player_id": 1, "name": "A"}], {1: _profil(dakika=449, dribbled_past=5)}, AKRAN) == []


def test_zayif_halka_profilsiz():
    assert zayif_halkalar([{"player_id": 1, "name": "A"}], {}, AKRAN) == []


def test_zayif_halka_siralama_ve_sinir():
    yuzdelik = [20, 5, 15, 5, 25, 10, 1]
    adaylar = [{"player_id": i, "name": f"O{i}"} for i in range(7)]
    profiller = {i: _profil(dakika=1000 + i, dribbled_past=p) for i, p in enumerate(yuzdelik)}
    sonuc = zayif_halkalar(adaylar, profiller, AKRAN)
    assert [z["player_id"] for z in sonuc] == [6, 3, 1, 5, 2]


def test_adlar_bizim_kayittan_yazilir():
    # FotMob 'Aral Simsir' yazıyor, bizim kayıt 'Aral Şimşir': iki listede de aynı ad görünmeli
    govde = {"playmakers": [{"player_id": 7, "name": "Aral Simsir"}, {"player_id": None, "name": "Eşleşmeyen"}],
             "weak_links": [{"player_id": 7, "name": "Aral Simsir"}, {"player_id": 8, "name": "Kayıtsız"}]}
    adlari_uygula(govde, {7: "Aral Şimşir"})
    assert [o["name"] for o in govde["playmakers"]] == ["Aral Şimşir", "Eşleşmeyen"]
    assert [o["name"] for o in govde["weak_links"]] == ["Aral Şimşir", "Kayıtsız"]


# ---------------- cevap ----------------

def test_oyun_yapisi_kapsam():
    s = oyun_yapisi(_xi([("fm:10", 0.5, 0.5)]), _ist([]).iloc[0:0], _dokunus([]), {}, AKRAN, TAKIM, 10)
    assert s["coverage"] == {"stats": False, "touches": False}
    assert s["based_on"] == {"stats": 0, "touches": 0, "requested": 10}
    assert s["average_shape"] is None and s["zones"] is None
    assert s["playmakers"] == [] and s["weak_links"] == []


def test_oyun_yapisi_dokunussuz_lig():
    s = oyun_yapisi(_xi([("fm:10", 0.5, 0.5)]), _ist([{"minutes": 200.0}]), _dokunus([]), {}, AKRAN, TAKIM, 10)
    assert s["coverage"] == {"stats": True, "touches": False}
    assert s["average_shape"] is None and s["zones"] is None
    assert [p["player_id"] for p in s["playmakers"]] == [10]


def test_oyun_yapisi_based_on():
    ist = _ist([{"match_id": m} for m in range(9)] + [{"match_id": 50, "team_ref": RAKIP, "player_ref": "fm:99"}])
    dok = _dokunus([_ayni_nokta("fm:10", 50, 30, mac=m) for m in range(7)])
    s = oyun_yapisi(_xi([("fm:10", 0.5, 0.5)]), ist, dok, {}, AKRAN, TAKIM, 10)
    assert s["based_on"] == {"stats": 9, "touches": 7, "requested": 10}
    assert s["coverage"] == {"stats": True, "touches": True}
    assert s["average_shape"]["players"][0]["touches"] == 210


# ---------------- final inceleme düzeltmeleri ----------------

def test_kilit_pasor_haric_refler():
    d = _ist([{"player_ref": "fm:10", "player_id": 10, "minutes": 200.0, "passes_total": 50.0},
              {"player_ref": "fm:11", "player_id": 11, "minutes": 200.0, "passes_total": 50.0}])
    p = kilit_pasorler(d, TAKIM, haric=frozenset({"fm:11"}))
    assert [o["player_id"] for o in p] == [10]
    assert p[0]["pass_share"] == 50          # ayrılan oyuncunun pasları takım toplamında kalır


def test_pas_payi_ayni_maclar():
    d = _ist([{"match_id": 1, "player_ref": "fm:10", "player_id": 10, "passes_total": 50.0},
              {"match_id": 2, "player_ref": "fm:10", "player_id": 10, "passes_total": 50.0},
              {"match_id": 1, "player_ref": "fm:11", "player_id": 11, "passes_total": 50.0},
              {"match_id": 2, "player_ref": "fm:11", "player_id": 11, "passes_total": 50.0},
              {"match_id": 3, "player_ref": "fm:11", "player_id": 11, "passes_total": 50.0}])
    pay = {o["player_id"]: o["pass_share"] for o in kilit_pasorler(d, TAKIM)}
    assert pay == {10: 50, 11: 60}           # 11: 150 / (100 + 150); tüm maç paydasıyla 10 → 40 olurdu


def test_kilit_pasor_xi_kaleci():
    xi = _xi([("fm:1", 0.1, 0.5)])
    d = _ist([{"player_ref": "fm:1", "player_id": 1, "is_goalkeeper": None, "minutes": 900.0, "passes_total": 300.0}])
    assert kilit_pasorler(d, TAKIM, xi=xi) == []


def test_aday_oyuncular_haric():
    xi = _xi([("fm:2", 0.5, 0.5), ("fm:3", 0.5, 0.6)])
    d = _ist([{"player_ref": "fm:50", "player_id": 50, "minutes": 200.0}])
    adaylar = aday_oyuncular(xi, d, TAKIM, haric=frozenset({"fm:3", "fm:50"}))
    assert [a["player_id"] for a in adaylar] == [1]


def test_zayif_halka_grupsuz():
    p = _profil(aerial_pct=10)
    p["position_group"] = None
    bos_grup = {(2026, "TUR1", None): {"aerial_duels": [10, 50, 60, 70, 45], "ground_duels": []}}
    assert zayif_halkalar([{"player_id": 1, "name": "A"}], {1: p}, bos_grup) == []


def test_oyun_yapisi_haric():
    ist = _ist([{"player_ref": "fm:10", "player_id": 10, "minutes": 200.0},
                {"player_ref": "fm:11", "player_id": 11, "minutes": 200.0}])
    profiller = {11: _profil(dribbled_past=5)}
    s = oyun_yapisi(None, ist, _dokunus([]), profiller, AKRAN, TAKIM, 10, haric=frozenset({"fm:11"}))
    assert [p["player_id"] for p in s["playmakers"]] == [10] and s["weak_links"] == []


# ---------------- oyuncu ısı haritası özeti (8.7c) ----------------

def test_izgara_ozeti_serit_ve_ucte_bir():
    from opponent_play import izgara_ozeti

    izgara = [0] * 294
    izgara[0 * 21 + 18] = 10            # satır 0 (y 0-4,9 m: sol şerit), sütun 18 (x 90-95 m: hücum üçte biri)
    izgara[13 * 21 + 3] = 10            # satır 13 (sağ şerit), sütun 3 (kendi üçte biri)
    assert izgara_ozeti(izgara) == {"lanes": {"left": 50, "center": 0, "right": 50},
                                    "thirds": {"own": 50, "middle": 0, "final": 50}}


def test_izgara_ozeti_bos():
    from opponent_play import izgara_ozeti

    assert izgara_ozeti([0] * 294) is None
    assert izgara_ozeti(None) is None
