import pandas as pd
import pytest

from opponent import analiz
from taktik.sinyaller import BILINEN_SINYALLER, CEZA_SAHASI, TakimVerisi, hesapla, mac_sinyalleri
from tests.test_opponent import kadro, maclar


KULUP = {"id": 1, "name": "Beşiktaş"}


def olay(mid, takim, tur, dk, durum=None, penalti=False, oyuncu=None, kaynak="fotmob"):
    return {"source": kaynak, "match_id": mid, "team_ref": takim, "type": tur, "minute": dk, "situation": durum,
            "penalty": penalti, "player_ref": oyuncu, "assist_ref": None}


def sut(mid, takim, x, y, xg, tur):
    return {"source": "fotmob", "match_id": mid, "team_ref": takim, "x": x, "y": y, "xg": xg, "shot_type": tur,
            "player_ref": "p10", "player_id": None, "minute": 50, "result": "Miss", "situation": "RegularPlay"}


def ornek_veri():
    """4 maç: 2G-1B-1M, 5 attı 5 yedi. Son maç ilk sırada (match_id 100)."""

    m = maclar(["4-4-2", "4-4-2", "4-4-2", "4-3-3"], [(2, 0), (1, 1), (0, 3), (2, 1)])
    refler = [f"p{i}" for i in range(1, 12)]
    o = pd.DataFrame([{**r, "minute_in": 0} for mid in m.match_id for r in kadro(mid, refler)]
                     + [{**kadro(100, ["p12"])[0], "starter": False, "x": None, "y": None, "minute_in": 60},
                        {**kadro(101, ["p13"])[0], "starter": False, "x": None, "y": None, "minute_in": 70}])
    olaylar = pd.DataFrame([
        olay(100, "fm:1", "goal", 10, "FromCorner", oyuncu="p10"), olay(100, "fm:1", "goal", 80, "RegularPlay", oyuncu="p10"),
        olay(101, "fm:1", "goal", 50, "FastBreak", oyuncu="p11"),
        olay(103, "fm:1", "goal", 88, "Penalty", penalti=True, oyuncu="p10"), olay(103, "fm:1", "goal", 30, "FromCorner", oyuncu="p11"),
        olay(101, "fm:901", "goal", 85, "RegularPlay"),
        olay(102, "fm:902", "goal", 5, "RegularPlay"), olay(102, "fm:902", "goal", 60, "FromCorner"), olay(102, "fm:902", "goal", 89, "FastBreak"),
        olay(103, "fm:903", "goal", 77, "RegularPlay"),
        olay(100, "fm:1", "yellow", 20), olay(101, "fm:1", "yellow", 40), olay(102, "fm:1", "yellow", 70),
        olay(102, "fm:1", "red", 75), olay(102, "fm:902", "yellow", 30),
    ])
    sutlar = pd.DataFrame([
        sut(100, "fm:1", 95, 34, 0.2, "Header"), sut(100, "fm:1", 80, 34, 0.05, "RightFoot"),
        sut(101, "fm:1", 100, 30, 0.4, "LeftFoot"), sut(101, "fm:1", 95, 10, 0.03, "Header"),
        sut(101, "fm:901", 95, 34, 0.1, "Header"), sut(101, "fm:901", 98, 30, 0.3, "RightFoot"),
    ])
    eksik = [{"player_id": 5, "name": "X", "sub_position": "Centre-Back", "position": "Defender", "type": "injury"}]
    return TakimVerisi(KULUP, analiz(m, o, olaylar, sutlar), m, o, olaylar, sutlar, eksik)


def test_genel_sinyaller():
    s = mac_sinyalleri(ornek_veri())
    assert s["ad"].deger == "Beşiktaş"
    assert (s["mac_sayisi"].deger, s["mac_sayisi"].ornek, s["mac_sayisi"].tur) == (4, 4, "mac")
    assert s["puan_ort"].deger == pytest.approx(7 / 4)
    assert s["gol_ort"].deger == pytest.approx(5 / 4) and s["yenen_ort"].deger == pytest.approx(5 / 4)
    assert s["gol_yemeden_payi"].deger == pytest.approx(0.25)
    assert s["xg_ort"].deger == pytest.approx(1.5) and s["topa_sahip_olma"].deger == pytest.approx(55.0)
    assert s["ic_saha_puan"].deger == pytest.approx(1.5) and s["deplasman_puan"].deger == pytest.approx(2.0)


def test_zamanlama_paylari():
    s = mac_sinyalleri(ornek_veri())
    assert s["son15_yenen_payi"].deger == pytest.approx(3 / 5)
    assert (s["son15_yenen_payi"].ornek, s["son15_yenen_payi"].tur) == (5, "gol")
    assert s["ilk15_yenen_payi"].deger == pytest.approx(1 / 5)
    assert s["son15_atilan_payi"].deger == pytest.approx(2 / 5)
    assert s["ilk_yari_atilan_payi"].deger == pytest.approx(2 / 5)
    assert sum(s[f"atilan_dilim_payi_{i}"].deger for i in range(6)) == pytest.approx(1.0)


def test_gol_turu_paylari():
    s = mac_sinyalleri(ornek_veri())
    assert s["korner_gol_payi"].deger == pytest.approx(2 / 5)
    assert s["kontra_gol_payi"].deger == pytest.approx(1 / 5)
    assert s["penalti_gol_payi"].deger == pytest.approx(1 / 5)
    assert s["duran_top_gol_payi"].deger == 0
    assert (s["siniflanan_gol"].deger, s["siniflanan_gol"].tur) == (5, "gol")
    assert s["korner_yenen_payi"].deger == pytest.approx(1 / 5) and s["kontra_yenen_payi"].deger == pytest.approx(1 / 5)


def test_sut_sinyalleri():
    s = mac_sinyalleri(ornek_veri())
    assert CEZA_SAHASI == (88.5, 13.84, 54.16)
    assert (s["kafa_sut_payi"].deger, s["kafa_sut_payi"].ornek, s["kafa_sut_payi"].tur) == (0.5, 4, "sut")
    assert s["uzak_sut_payi"].deger == pytest.approx(0.5)            # x 80 ve y 10 ceza sahası dışında
    assert s["sut_basi_xg"].deger == pytest.approx(0.17)
    assert s["yenen_kafa_sut_payi"].deger == pytest.approx(0.5) and s["yenen_sut_basi_xg"].deger == pytest.approx(0.2)


def test_dizilis_ve_oyuncu_sinyalleri():
    s = mac_sinyalleri(ornek_veri())
    assert (s["en_cok_dizilis"].deger, s["en_cok_dizilis"].ornek) == ("4-4-2", 3)
    assert s["dizilis_payi"].deger == pytest.approx(0.75) and s["dizilis_cesidi"].deger == 2
    assert s["dizilise_gore_puan"].deger == {"4-4-2": pytest.approx(4 / 3), "4-3-3": pytest.approx(3.0)}
    assert (s["gol_bagimliligi"].deger, s["gol_bagimliligi"].etiket) == (pytest.approx(3 / 5), "P10")
    assert (s["en_golcu"].deger, s["en_golcu"].etiket) == (3, "P10")
    assert s["eksik_pozisyonlar"].deger == ["Centre-Back"] and s["eksik_sayisi"].deger == 1
    assert s["kilit_eksik"].deger is False


def test_disiplin_ve_degisiklik():
    s = mac_sinyalleri(ornek_veri())
    assert s["sari_ort"].deger == pytest.approx(3 / 4)               # rakibin sarısı sayılmaz
    assert s["kirmizi_toplam"].deger == 1
    assert (s["ilk_degisiklik_dk"].deger, s["ilk_degisiklik_dk"].ornek) == (pytest.approx(65.0), 2)


def test_golsuz_takimda_paylar_bos():
    m = maclar(["4-4-2"] * 3, [(0, 0)] * 3)
    bos = pd.DataFrame(columns=["source", "match_id", "team_ref", "type", "minute", "situation", "penalty",
                                "player_ref", "assist_ref"])
    t = TakimVerisi(KULUP, analiz(m, pd.DataFrame(), bos, pd.DataFrame()), m, pd.DataFrame(), bos, pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["korner_gol_payi"].deger is None and s["son15_atilan_payi"].deger is None
    assert s["gol_bagimliligi"].deger is None and s["kafa_sut_payi"].deger is None
    assert s["gol_ort"].deger == 0 and s["gol_yemeden_payi"].deger == 1.0


def test_ayrintisiz_ligde_bos():
    m = maclar(["4-4-2"] * 2, [(1, 0), (0, 1)], kaynak="kaggle_tm")
    olaylar = pd.DataFrame([olay(100, "fm:1", "goal", 20, kaynak="kaggle_tm"), olay(101, "fm:901", "goal", 70, kaynak="kaggle_tm")])
    t = TakimVerisi(KULUP, analiz(m, pd.DataFrame(), olaylar, pd.DataFrame()), m, pd.DataFrame(), olaylar, pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["korner_gol_payi"].deger is None and s["siniflanan_gol"].deger is None
    assert s["kafa_sut_payi"].deger is None
    assert s["gol_ort"].deger == pytest.approx(0.5) and s["son15_yenen_payi"].deger == 0


def test_mac_verisi_yoksa_sadece_ad_ve_sayi():
    t = TakimVerisi(KULUP, None, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), [])
    s = mac_sinyalleri(t)
    assert s["ad"].deger == "Beşiktaş" and s["mac_sayisi"].deger == 0
    assert all(v.deger is None for k, v in s.items() if k not in ("ad", "mac_sayisi"))


def test_onekler_ve_bilinen_adlar():
    r = ornek_veri()
    tek = hesapla(r, None)
    assert tek and all(k.startswith("rakip.") for k in tek) and set(tek) <= BILINEN_SINYALLER
    iki = hesapla(r, ornek_veri())
    assert "biz.mac_sayisi" in iki and set(iki) <= BILINEN_SINYALLER


# ---------------- oyuncu istatistiklerinden (Görev 3) ----------------

from taktik.sinyaller import baski_toplami, bek_yuvasi_mi, oyuncu_sinyalleri  # noqa: E402

# 4-4-2 şeması: kaleci, sağ bek (y 0.875), 2 stoper, sol bek, 4 orta saha (kanatlar y 0.875 / 0.125), 2 forvet
SEMA = [(0.1, 0.5), (0.292, 0.875), (0.292, 0.625), (0.292, 0.375), (0.292, 0.125),
        (0.678, 0.875), (0.485, 0.6), (0.485, 0.4), (0.678, 0.125), (0.87, 0.6), (0.87, 0.4)]


def ist(**degerler):
    """ist(recoveries=(per90, pct90), ...) → player_season_stats.stats biçimi."""
    return {k: {"value": v[0], "per90": v[0], "pct": v[1], "pct90": v[1]} for k, v in degerler.items()}


def xi_verisi(istatistik, lig_baski=()):
    xi = [{"player_id": i + 1, "name": f"O{i + 1}", "position": str(i), "x": x, "y": y} for i, (x, y) in enumerate(SEMA)]
    analiz_ = {"probable_xi": {"formation": "4-4-2", "players": xi}}
    bos = pd.DataFrame()
    return TakimVerisi(KULUP, analiz_, bos, bos, bos, bos, [], istatistik, list(lig_baski))


def test_baski_gostergesi():
    s = oyuncu_sinyalleri(xi_verisi({i: ist(poss_won_att_3rd_team_title=(0.2, 50), recoveries=(5.0, 50)) for i in range(1, 12)},
                                    lig_baski=[1.0, 2.0, 3.0]), kendi_mi=False)
    assert s["hucum_bolgesi_top_kazanma"].deger == pytest.approx(2.2)
    assert (s["hucum_bolgesi_top_kazanma"].ornek, s["hucum_bolgesi_top_kazanma"].tur) == (11, "oyuncu")
    assert s["top_kazanma"].deger == pytest.approx(55.0)
    assert s["baski_dilimi"].deger == pytest.approx(66.7, abs=0.1)        # 2.2 → 3 takımdan 2'sini geçiyor
    # Eksik oyuncu verisi: ortalama 11'e ölçeklenir
    eksik = {i: ist(poss_won_att_3rd_team_title=(0.2, 50)) for i in range(1, 9)}
    assert baski_toplami(xi_verisi(eksik).analiz["probable_xi"]["players"], eksik) == pytest.approx(2.2)
    assert baski_toplami([], {}) is None


def test_lig_dagilimi_yoksa_baski_dilimi_bos():
    s = oyuncu_sinyalleri(xi_verisi({1: ist(poss_won_att_3rd_team_title=(0.2, 50))}, lig_baski=[]), kendi_mi=False)
    assert s["baski_dilimi"].deger is None and s["hucum_bolgesi_top_kazanma"].deger is not None


def test_bek_hucum_dilimi():
    xi = xi_verisi({}).analiz["probable_xi"]["players"]
    assert [bek_yuvasi_mi(o) for o in xi] == [False, True, False, False, True, False, False, False, False, False, False]
    istatistik = {2: ist(crosses_succeeeded=(1.0, 80), touches_opp_box=(2.0, 60)), 5: ist(crosses_succeeeded=(0.2, 20))}
    s = oyuncu_sinyalleri(xi_verisi(istatistik), kendi_mi=False)
    assert s["sag_bek_hucum_dilimi"].deger == pytest.approx(70.0)          # y 0.875 = sağ (veriyle doğrulandı)
    assert s["sol_bek_hucum_dilimi"].deger == pytest.approx(20.0)
    assert (s["bek_hucum_dilimi"].deger, s["bek_hucum_dilimi"].ornek) == (pytest.approx(45.0), 2)


def test_oyun_kurma():
    istatistik = {7: ist(line_breaking_passes=(6.0, 90), successful_passes=(50.0, 70), long_balls_accurate=(5.0, 60)),
                  8: ist(line_breaking_passes=(2.0, 40), successful_passes=(30.0, 40), long_balls_accurate=(3.0, 30)),
                  6: ist(crosses_succeeeded=(1.5, 90)), 9: ist(crosses_succeeeded=(0.5, 30))}
    s = oyuncu_sinyalleri(xi_verisi(istatistik), kendi_mi=False)
    assert (s["hat_kiran_pas_lideri"].deger, s["hat_kiran_pas_lideri"].etiket) == (pytest.approx(0.75), "O7")
    assert s["orta_yuku_sag"].deger == pytest.approx(0.75) and s["orta_yuku_sol"].deger == pytest.approx(0.25)
    assert s["uzun_top_payi"].deger == pytest.approx(8.0 / 80.0)


def test_fiziksel_sadece_veri_varsa():
    s = oyuncu_sinyalleri(xi_verisi({1: ist(recoveries=(3.0, 50))}), kendi_mi=False)
    assert s["kosu_mesafesi_ort"].deger is None and s["sprint_ort"].deger is None
    s = oyuncu_sinyalleri(xi_verisi({1: ist(physical_metrics_distance_covered=(10500.0, 70),
                                            physical_metrics_number_of_sprints=(20.0, 60)),
                                     2: ist(physical_metrics_distance_covered=(9500.0, 40))}), kendi_mi=False)
    assert s["kosu_mesafesi_ort"].deger == pytest.approx(10000.0) and s["sprint_ort"].deger == pytest.approx(20.0)


def test_biz_yuzdelikleri():
    istatistik = {10: ist(aerials_won_percent=(70.0, 92)), 3: ist(aerials_won_percent=(60.0, 75)),
                  6: ist(dribbles_succeeded=(2.5, 88)), 7: ist(dribbles_succeeded=(3.0, 95), chances_created=(2.0, 81)),
                  2: ist(long_ball_succeeeded_accuracy=(60.0, 70)), 4: ist(long_ball_succeeeded_accuracy=(50.0, 50))}
    s = oyuncu_sinyalleri(xi_verisi(istatistik), kendi_mi=True)
    assert (s["en_iyi_hava_topu"].deger, s["en_iyi_hava_topu"].etiket) == (92, "O10")
    assert (s["en_iyi_calimci_kanat"].deger, s["en_iyi_calimci_kanat"].etiket) == (88, "O6")   # O7 kanat değil
    assert s["uzun_top_isabeti_dilimi"].deger == pytest.approx(60.0)
    assert (s["kilit_pas_lideri"].deger, s["kilit_pas_lideri"].etiket) == (81, "O7")
    assert "en_iyi_hava_topu" not in oyuncu_sinyalleri(xi_verisi(istatistik), kendi_mi=False)


def test_muhtemel_11_yoksa_oyuncu_sinyalleri_bos():
    t = TakimVerisi(KULUP, None, pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), [])
    assert all(v.deger is None for v in oyuncu_sinyalleri(t, kendi_mi=True).values())


def test_hesapla_oyuncu_sinyallerini_birlestirir():
    s = hesapla(ornek_veri(), ornek_veri())
    assert "rakip.baski_dilimi" in s and "biz.en_iyi_hava_topu" in s and "rakip.en_iyi_hava_topu" not in s
    assert {"biz.kazanma_olasiligi", "biz.guc_farki"} <= BILINEN_SINYALLER


# ---------------- Görev 11 düzeltmeleri ----------------

def test_baski_dilimi_lig_tablosuyla_ayni_olcekte():
    # Muhtemel 11'den hesaplanan toplam 2.2; lig tablosundaki kendi değeri (en çok dakikalı 11) 1.5 → 1.5 kullanılır
    t = xi_verisi({i: ist(poss_won_att_3rd_team_title=(0.2, 50)) for i in range(1, 12)}, lig_baski=[1.0, 2.0, 3.0])
    t.baski_kendi = 1.5
    s = oyuncu_sinyalleri(t, kendi_mi=False)
    assert s["baski_dilimi"].deger == pytest.approx(33.3, abs=0.1)
    assert s["hucum_bolgesi_top_kazanma"].deger == pytest.approx(2.2)          # ham ölçüm değişmez


def test_ilk_11_eksikleri():
    t = ornek_veri()
    # p1..p11 4 maçın hepsinde ilk 11'de; p12 bir maçta yedekten girdi
    t.oyuncular.loc[t.oyuncular.player_ref == "p4", "player_id"] = 44
    t.oyuncular.loc[t.oyuncular.player_ref == "p12", "player_id"] = 55
    t.eksikler = [{"player_id": 44, "sub_position": "Centre-Back"}, {"player_id": 55, "sub_position": "Left-Back"},
                  {"player_id": None, "name": "Bilinmeyen", "sub_position": "Right-Back"}]
    s = mac_sinyalleri(t)
    assert s["eksik_ilk11_pozisyonlar"].deger == ["Centre-Back"]                 # yedek bek sayılmaz
    assert s["eksik_pozisyonlar"].deger == ["Centre-Back", "Left-Back", "Right-Back"]
    assert "rakip.eksik_ilk11_pozisyonlar" in BILINEN_SINYALLER


# ---------------- oyun yapısından (8.7c) ----------------

from taktik.sinyaller import OYUN_SINYAL_ADLARI, oyun_sinyalleri  # noqa: E402


def oyun_verisi_(oyun, sema=SEMA):
    t = xi_verisi({})
    if sema is not SEMA:
        t.analiz["probable_xi"]["players"] = [{"player_id": i + 1, "name": f"O{i + 1}", "position": str(i), "x": x, "y": y}
                                              for i, (x, y) in enumerate(sema)]
    t.oyun = oyun
    return t


def _oyun(lanes=None, thirds=None, sekil=None, pasorler=None, dokunus=10, istat=10):
    return {"coverage": {"stats": istat > 0, "touches": dokunus > 0},
            "based_on": {"stats": istat, "touches": dokunus, "requested": 10},
            "zones": {"lanes": lanes, "thirds": thirds, "grid": []} if lanes else None,
            "average_shape": {"formation": "4-4-2", "players": sekil or [], "notes": []} if sekil is not None else None,
            "playmakers": pasorler or [], "weak_links": []}


def test_oyun_kanat_ve_ucte_bir_paylari():
    s = oyun_sinyalleri(oyun_verisi_(_oyun(lanes={"left": 46, "center": 30, "right": 24},
                                           thirds={"own": 20, "middle": 45, "final": 35})))
    assert s["sol_kanat_payi"].deger == pytest.approx(0.46)
    assert s["orta_payi"].deger == pytest.approx(0.30) and s["sag_kanat_payi"].deger == pytest.approx(0.24)
    assert s["hucum_ucte_bir_payi"].deger == pytest.approx(0.35)
    assert s["kendi_ucte_bir_payi"].deger == pytest.approx(0.20)
    assert (s["sol_kanat_payi"].ornek, s["sol_kanat_payi"].tur) == (10, "mac")
    # Kullanıcı kararı (Task 4): kurallar kanat/blok farkına bakar (paylar takımlar arasında çok dar aralıkta)
    assert s["kanat_farki"].deger == pytest.approx(0.22)            # sol − sağ
    assert s["blok_farki"].deger == pytest.approx(0.15)             # hücum − kendi üçte biri


def test_bek_ileri_metre():
    # SEMA: 5 numara sol bek (y 0.125), 2 numara sağ bek (y 0.875)
    sekil = [{"player_id": 5, "paper": {"x": 30.7, "y": 8.5}, "real": {"x": 50.0, "y": 13.2}},
             {"player_id": 2, "paper": {"x": 30.7, "y": 59.5}, "real": None}]
    s = oyun_sinyalleri(oyun_verisi_(_oyun(lanes={"left": 34, "center": 33, "right": 33},
                                           thirds={"own": 30, "middle": 40, "final": 30}, sekil=sekil)))
    assert s["sol_bek_ileri_m"].deger == pytest.approx(19.3)
    assert s["sag_bek_ileri_m"].deger is None


def test_bek_yoksa_bos():
    # Üçlü savunma, kanatlar orta saha hattında: hiçbir yuva bek değil (x 0.15-0.55 ve |y − 0.5| ≥ 0.3 yok)
    uclu = [(0.1, 0.5), (0.292, 0.25), (0.292, 0.5), (0.292, 0.75), (0.6, 0.95), (0.6, 0.05),
            (0.485, 0.6), (0.485, 0.4), (0.7, 0.5), (0.87, 0.6), (0.87, 0.4)]
    sekil = [{"player_id": i, "paper": {"x": 30.0, "y": 34.0}, "real": {"x": 50.0, "y": 34.0}} for i in range(1, 12)]
    s = oyun_sinyalleri(oyun_verisi_(_oyun(lanes={"left": 34, "center": 33, "right": 33},
                                           thirds={"own": 30, "middle": 40, "final": 30}, sekil=sekil), sema=uclu))
    assert s["sol_bek_ileri_m"].deger is None and s["sag_bek_ileri_m"].deger is None


def test_oyun_kurucu():
    # Oyun kurucu = kilit pasörler arasında takım paslarından en büyük payı alan (pozisyon sırası değil)
    pasorler = [{"player_id": 3, "name": "Boutrah", "pass_share": 8, "chances_created": 2.67},
                {"player_id": 9, "name": "Elitim", "pass_share": 14, "chances_created": 1.51}]
    s = oyun_sinyalleri(oyun_verisi_(_oyun(pasorler=pasorler, dokunus=0)))
    assert s["oyun_kurucu_pas_payi"].deger == pytest.approx(0.14) and s["oyun_kurucu_pas_payi"].etiket == "Elitim"
    assert s["oyun_kurucu_pozisyon"].deger == pytest.approx(1.51)
    assert s["oyun_kurucu_pas_payi"].ornek == 10
    # Dokunuş yok: kanat/blok/bek sinyalleri boş, oyun kurucu dolu
    assert s["sol_kanat_payi"].deger is None and s["sol_bek_ileri_m"].deger is None


def test_oyun_yoksa_hepsi_bos():
    s = oyun_sinyalleri(oyun_verisi_(None))
    assert set(s) == set(OYUN_SINYAL_ADLARI) and len(OYUN_SINYAL_ADLARI) == 11
    assert all(v.deger is None for v in s.values())


def test_hesapla_oyun_sinyallerini_iki_tarafa_ekler():
    t = oyun_verisi_(_oyun(lanes={"left": 46, "center": 30, "right": 24}, thirds={"own": 20, "middle": 45, "final": 35}))
    t.analiz["summary"] = {"matches": 0}
    sonuc = hesapla(t, t)
    assert sonuc["rakip.sol_kanat_payi"].deger == pytest.approx(0.46) and "biz.sol_kanat_payi" in sonuc
    assert {"rakip.oyun_kurucu_pas_payi", "biz.sag_bek_ileri_m"} <= BILINEN_SINYALLER


@pytest.mark.parametrize("lanes, thirds, kanat, blok", [
    ({"left": 37, "center": 30, "right": 33}, {"own": 38, "middle": 34, "final": 28}, 0.04, -0.10),
    ({"left": 33, "center": 30, "right": 37}, {"own": 30, "middle": 39, "final": 31}, -0.04, 0.01),
])
def test_kanat_blok_farki_sinirda_tam(lanes, thirds, kanat, blok):
    # 37/100 − 33/100 = 0.03999…: tamsayı yüzde farkından hesaplanmazsa kural eşikte tetiklenmez (inceleme I1)
    s = oyun_sinyalleri(oyun_verisi_(_oyun(lanes=lanes, thirds=thirds)))
    assert s["kanat_farki"].deger == kanat and s["blok_farki"].deger == blok
