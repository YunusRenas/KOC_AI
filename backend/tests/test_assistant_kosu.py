"""Koşu verisi (Premier Lig) soruları: kalıplar, yönlendirme, araçlar ve cevaplar."""

import pytest

from assistant.asistan import karar
from assistant.cevap import ISTENEN_STAT, KOSU_YOK, cevapla, istenenler, _stat_etiketi
from assistant.konu import kosu_sorusu, lider_olcutu, liste_olcutu, takim_olcutleri
from assistant.varliklar import Varliklar, normalize
from recommend_routes import stat_degeri


def v(oyuncular=(), kulupler=(), **kw):
    x = Varliklar(**kw)
    x.players = [{"id": i, "name": f"O{i}"} for i in oyuncular]
    x.clubs = [{"id": i, "name": f"K{i}"} for i in kulupler]
    return x


def c(tool, result, intent=None, **kw):
    return {"intent": intent or tool, "confidence": 0.9, "status": "ok", "tool": tool, "result": result,
            "alternatives": [], "entities": {}, "missing": None, "params": kw.pop("params", {})}


# ---------------- kalıplar ----------------

def test_kosu_kalibi_kosova_ve_hizli_kanat_degil():
    assert kosu_sorusu(normalize("Saka son maçta kaç km koştu?"))
    assert kosu_sorusu(normalize("en hızlı oyuncu kim"))
    assert not kosu_sorusu(normalize("Kosova ligi oyuncuları"))
    assert not kosu_sorusu(normalize("hızlı bir kanat bul"))
    fiziksel = {"physical_metrics_distance_covered", "physical_metrics_number_of_sprints", "physical_metrics_topspeed"}
    assert not {k for g in istenenler(normalize("hızlı bir kanat bul"), ISTENEN_STAT) for k in g} & fiziksel


def test_liste_olcutu_kosu_ve_hiz():
    assert liste_olcutu(normalize("Premier Lig'de en çok koşan orta sahalar")) == \
        {"sort_stat": "physical_metrics_distance_covered", "sort_per90": True}
    assert liste_olcutu(normalize("en hızlı 10 bek")) == {"sort_stat": "physical_metrics_topspeed"}
    assert liste_olcutu(normalize("en çok sprint atan forvetler")) == \
        {"sort_stat": "physical_metrics_number_of_sprints", "sort_per90": True}


def test_lider_ve_takim_olcutu():
    assert lider_olcutu(normalize("Arsenal'in en çok koşan oyuncusu kim")) == "distance"
    assert lider_olcutu(normalize("takımın en hızlı oyuncusu")) == "top_speed"
    assert takim_olcutleri(normalize("Arsenal maç başı kaç km koşuyor")) == ["running"]


def test_istenen_stat_kosu():
    assert istenenler(normalize("Saka ve Ödegaard koşu mesafesi karşılaştır"), ISTENEN_STAT)[0] == \
        ["physical_metrics_distance_covered"]


# ---------------- yönlendirme ----------------

def test_oyuncu_kosu_sorusu_mac_profili_kosu_konusu():
    assert karar("player_stats", v([7]), normalize("Saka son maçta kaç km koştu"), {}) == \
        ("player_match_profile", {"player": 7, "topic": "kosu"})


def test_en_cok_kosan_takim_siralamaya_gider():
    for niyet in ("team_analysis", "out_of_scope", "find_players"):
        assert karar(niyet, v(), normalize("Premier Lig'de en çok koşan takım hangisi"), {}) == ("team_running", {"league": None})


def test_takim_km_sorusu_team_metrics():
    arac, p = karar("team_analysis", v(kulupler=[44]), normalize("Arsenal maç başı kaç km koşuyor"), {})
    assert arac == "team_metrics" and p["metrics"] == ["running"] and p["club"] == 44


def test_takimin_en_cok_kosan_oyuncusu():
    assert karar("team_analysis", v(kulupler=[44]), normalize("Arsenal'in en çok koşan oyuncusu kim"), {}) == \
        ("team_leaders", {"club": 44, "metric": "distance"})


# ---------------- sıralama değerleri ----------------

def test_stat_degeri_12_ay_dususu():
    assert stat_degeri(None, "physical_metrics_distance_covered", True, {"distance": {"p90": 10400.0}}, 900) == 10400.0
    assert stat_degeri(None, "physical_metrics_topspeed", False, {"top_speed": {"p90": None, "value": 33.4}}, 900) == 33.4
    assert stat_degeri({"physical_metrics_topspeed": {"value": 34.1, "per90": 34.1}}, "physical_metrics_topspeed", False) == 34.1


def test_liste_etiketi_km():
    p = {"sort_stat": "physical_metrics_distance_covered", "sort_per90": True}
    assert _stat_etiketi(10432.0, p, "tr") == "koşu mesafesi: 10,4 km / 90 dk"
    assert _stat_etiketi(34.12, {"sort_stat": "physical_metrics_topspeed"}, "en") == "top speed: 34.1 km/h"


# ---------------- cevaplar ----------------

PROFIL = {"coverage": {"stats": True}, "groups": [], "competition_name": "Premier League", "season_label": "2026/27"}


def test_kosu_cevabi_son_mac_ve_sezon():
    sonuc = {"ok": True, "player": {"id": 1297, "name": "Bukayo Saka"}, "profile": PROFIL, "recent": [],
             "physical": [{"date": "2026-10-18", "opponent": "Nottingham Forest", "minutes": 90.0,
                           "distance": 10357.0, "sprints": 14.0, "top_speed": 30.8}],
             "physical_profile": {"distance": {"p90": 10489.0, "percentile": 28}, "top_speed": {"value": 33.0, "percentile": 17}}}
    metin = cevapla(c("player_match_profile", sonuc, "player_stats", params={"topic": "kosu"}), "tr")["text"]
    assert "10,4 km" in metin and "Nottingham Forest" in metin and "14 sprint" in metin and "30,8 km/sa" in metin
    assert "10,5 km" in metin and KOSU_YOK["tr"] not in metin


def test_kosu_cevabi_veri_yoksa_not_sayi_yok():
    sonuc = {"ok": True, "player": {"id": 3988, "name": "Kerem Aktürkoğlu"}, "profile": PROFIL, "recent": [],
             "physical": [], "physical_profile": None}
    metin = cevapla(c("player_match_profile", sonuc, "player_stats", params={"topic": "kosu"}), "tr")["text"]
    assert KOSU_YOK["tr"] in metin and "km" not in metin.replace(KOSU_YOK["tr"], "")


def test_takim_kosu_olcum_cumlesi():
    from assistant.cevap import _olcum_cumleleri
    o = {"running": {"km_per_match": 119.4, "rank": 2, "league_teams": 20, "sprints_per_match": 108.2,
                     "season_label": "2026/27", "matches": 10}}
    (cumle,) = _olcum_cumleleri(o, ["running"], "tr")
    assert "119,4 km" in cumle and "2." in cumle and "20" in cumle
    (yok,) = _olcum_cumleleri({"running": None}, ["running"], "tr")
    assert yok == KOSU_YOK["tr"]


def test_takim_siralama_cevabi():
    sonuc = {"ok": True, "league": "ENG1", "league_name": "Premier League", "season_label": "2026/27",
             "note": "only_premier_league",
             "teams": [{"name": "Fulham", "km_per_match": 119.4, "matches": 11}, {"name": "Arsenal", "km_per_match": 119.4, "matches": 10}]}
    cevap = cevapla(c("team_running", sonuc, "team_analysis"), "tr")
    assert "Fulham" in cevap["text"] and KOSU_YOK["tr"] in cevap["text"] and len(cevap["items"]) == 2
    red = c("team_running", {"ok": False, "reason": "no_data", "detail": "no_running_data"}, "team_analysis")
    red["status"] = "no_data"
    assert KOSU_YOK["tr"] in cevapla(red, "tr")["text"]


# ---------------- araçlar (gerçek veri) ----------------

@pytest.mark.db
def test_team_running_araci():
    from assistant.araclar import calistir
    r = calistir("team_running", {})
    assert r["ok"] and r["league"] == "ENG1" and r["note"] == "only_premier_league" and len(r["teams"]) <= 10
    assert r["teams"][0]["km_per_match"] >= r["teams"][-1]["km_per_match"]
    red = calistir("team_running", {"league": "TUR1"})
    assert (red["ok"], red["reason"], red["detail"]) == (False, "no_data", "no_running_data")


@pytest.mark.db
def test_lider_en_yuksek_hiz_en_buyuk():
    from assistant.araclar import lider_ifadesi
    assert lider_ifadesi("top_speed") == "max(top_speed)" and lider_ifadesi("distance") == "sum(distance)"


def test_takim_lideri_km_ve_hiz_birimi():
    r = {"ok": True, "club": {"id": 44, "name": "Arsenal"}, "metric": "distance", "season_label": "2026/27",
         "leaders": [{"name": "Declan Rice", "matches": 10, "minutes": 900, "value": 112345.0}]}
    cevap = cevapla(c("team_leaders", r, "team_analysis"), "tr")
    assert "112,3 km" in cevap["text"] and "112,3 km" in cevap["items"][0]["detail"]
    r = {**r, "metric": "top_speed", "leaders": [{"name": "Saka", "matches": 10, "minutes": 900, "value": 34.2}]}
    assert "34,2 km/sa" in cevapla(c("team_leaders", r, "team_analysis"), "tr")["text"]


def test_kosu_sirali_liste_notu():
    p = {"sort_stat": "physical_metrics_distance_covered", "sort_per90": True, "competitions": ["TUR1"]}
    bos = cevapla(c("find_players", {"ok": True, "total": 0, "players": []}, params=p), "tr")
    assert KOSU_YOK["tr"] in bos["text"] and not bos.get("items")
    oyuncu = {"player_id": 1, "name": "Declan Rice", "age": 27, "club": "Arsenal", "position": "Midfield",
              "market_value_eur": 100_000_000, "stat_value": 11800.0}
    dolu = cevapla(c("find_players", {"ok": True, "total": 1, "players": [oyuncu]},
                     params={"sort_stat": "physical_metrics_distance_covered", "sort_per90": True}), "tr")
    assert KOSU_YOK["tr"] in dolu["text"] and "11,8 km / 90 dk" in dolu["items"][0]["detail"]


def test_pl_disi_ligde_kosu_listesi_reddedilir():
    """Süper Lig filtresiyle 'en hızlı': PL'den gelen oyuncuların eski PL hızı Süper Lig hızı gibi listelenmesin."""
    from assistant.asistan import kosu_listesi
    assert kosu_listesi({"competitions": ["TUR1"], "sort_stat": "physical_metrics_topspeed"}) is None
    assert kosu_listesi({"competitions": ["ENG1", "TUR1"], "sort_stat": "physical_metrics_topspeed"})["competitions"] == ["ENG1"]
    assert kosu_listesi({"sort_stat": "physical_metrics_distance_covered"})["competitions"] == ["ENG1"]
    assert kosu_listesi({"competitions": ["TUR1"], "sort_stat": "goals"}) == {"competitions": ["TUR1"], "sort_stat": "goals"}


def test_en_hizli_sayisi_limit():
    from assistant.konu import liste_limiti
    assert liste_limiti(normalize("Premier Lig'de en hızlı 5 bek")) == 5
