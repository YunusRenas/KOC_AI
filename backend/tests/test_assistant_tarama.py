"""Geniş soru taraması (2026-11-07) ile bulunan eksikler: soru bir araca gidiyor ama sorulan şey cevapta yoktu."""

from datetime import date

import pandas as pd
import pytest

import assistant.asistan as asistan
from assistant.araclar import deger_ozeti, lider_satirlari
from assistant.asistan import karar
from assistant.cevap import ISTENEN_STAT, cevapla, istenenler
from assistant.konu import (iki_takim_sorusu, liste_limiti, liste_olcutu, lider_olcutu, oyuncu_olcum_konusu, saha_secimi,
                            takim_konusu, takim_olcutleri, takimda_oyuncu_soruluyor)
from assistant.olcum import olcum_ozeti
from assistant.varliklar import Varliklar, kurallar, normalize
from recommend_routes import stat_degeri


BUGUN = date(2026, 10, 21)
OYUNCU = {"id": 7, "name": "Kerem", "age": 27, "club": "Fenerbahçe", "position": "Attack", "sub_position": "Left Winger",
          "market_value_eur": 22_000_000, "contract_until": "2029-06-30", "height_cm": 180, "foot": "left"}


def v(oyuncular=(), kulupler=(), **kw):
    x = Varliklar(**kw)
    x.players = [{"id": i, "name": f"O{i}"} for i in oyuncular]
    x.clubs = [{"id": i, "name": f"K{i}"} for i in kulupler]
    return x


def c(tool, result, intent=None, status="ok", **kw):
    return {"intent": intent or tool, "confidence": 0.9, "status": status, "tool": tool, "result": result,
            "alternatives": [("player_stats", 0.05), ("player_injuries", 0.03)], "entities": kw.pop("entities", {}),
            "missing": kw.pop("missing", None), "params": kw.pop("params", {})}


def _kural(metin):
    x = Varliklar()
    kurallar(normalize(metin), x, BUGUN)
    return x


class _Model:
    esik = 0.0

    def __init__(self, niyet):
        self.niyet = niyet

    def tahmin(self, masked, k=3):
        return [(self.niyet, 0.9), ("out_of_scope", 0.05), ("greeting_help", 0.05)]


def _sahte(monkeypatch, niyet, varlik, calistir=None):
    monkeypatch.setattr(asistan, "tahminci", lambda: _Model(niyet))
    monkeypatch.setattr(asistan, "cikar", lambda m: varlik)
    monkeypatch.setattr(asistan, "calistir", calistir or (lambda *a: pytest.fail("araç çağrılmamalı")))


# ---------------- takımın en çok ... oyuncusu ----------------

@pytest.mark.parametrize("soru, olcut", [
    ("en cok gol atan oyuncusu kim", "goals"), ("en cok asist yapan kim", "assists"), ("en cok faul yapan oyuncusu kim", "fouls"),
    ("en cok dakika alan oyuncular", "minutes"), ("en cok sut atan oyuncusu", "total_shots"), ("who is kulupadi s top scorer", "goals"),
    ("en cok kart goren oyuncu", "cards"), ("en cok sakat olan kim", "injuries"), ("en yuksek reytingli oyuncusu kim", "rating"),
])
def test_lider_olcutu(soru, olcut):
    assert takimda_oyuncu_soruluyor(soru) and lider_olcutu(soru) == olcut


@pytest.mark.parametrize("soru", ["takimin hocasi kim", "kim kazanir", "nasil oynuyor"])
def test_lider_sorusu_degil(soru):
    assert not takimda_oyuncu_soruluyor(soru)


def test_lider_yonlendirme():
    assert karar("team_analysis", v(kulupler=[7]), "KULUPADI en cok gol atan oyuncusu kim", {}) == ("team_leaders", {"club": 7, "metric": "goals"})
    assert karar("find_players", v(kulupler=[7]), "KULUPADI en cok asist yapan kim", {}) == ("team_leaders", {"club": 7, "metric": "assists"})
    assert karar("out_of_scope", v(), "kadromuzda en cok sakat olan kim", {"my_club_id": 3}) == ("team_leaders", {"club": 3, "metric": "injuries"})


def test_lider_satirlari_toplam_ve_ortalama():
    satirlar = [("A", 3, 270, 2.0), ("B", 3, 270, 5.0), ("C", 1, 10, 9.0)]
    assert [s["name"] for s in lider_satirlari(satirlar, "goals")] == ["C", "B", "A"]
    # Ortalama ölçütte çok az oynayan öne geçmez
    assert [s["name"] for s in lider_satirlari([("A", 3, 270, 7.0), ("C", 1, 10, 9.9)], "rating")] == ["A"]
    assert lider_satirlari([("A", 3, 270, 0.0)], "goals") == []


def test_lider_cevabi():
    r = {"ok": True, "club": {"id": 1, "name": "Fenerbahçe"}, "metric": "goals", "season_label": "2026/27",
         "leaders": [{"name": "Muriqi", "value": 8, "matches": 9, "minutes": 760}, {"name": "Asensio", "value": 3, "matches": 9, "minutes": 700}]}
    k = cevapla(c("team_leaders", r, intent="team_analysis"), "tr", "")
    assert "Muriqi" in k["text"] and "8" in k["text"] and "2026/27" in k["text"]
    assert {"label": "Asensio", "detail": "3 (9 maç, 700 dk)"} in k["items"]


def test_lider_verisi_yoksa_soyler():
    r = {"ok": True, "club": {"id": 1, "name": "X"}, "metric": "goals", "season_label": None, "leaders": []}
    assert "gol verisi yok" in cevapla(c("team_leaders", r, intent="team_analysis"), "tr", "")["text"]


# ---------------- iki takım: geçmiş maçlar ve karşılaştırma ----------------

@pytest.mark.parametrize("soru, tur", [
    ("KULUPADI ile KULUPADI son maclari nasil bitti", "h2h"), ("KULUPADI KULUPADI arasindaki son 5 mac", "h2h"), ("head to head", "h2h"),
    ("KULUPADI ile KULUPADI karsilastir", "compare"), ("compare KULUPADI and KULUPADI", "compare"),
    ("KULUPADI KULUPADI macini kim kazanir", None), ("son maci kim kazanir", None),
])
def test_iki_takim_sorusu(soru, tur):
    assert iki_takim_sorusu(soru) == tur


def test_iki_takim_yonlendirme():
    x = v(kulupler=[1, 2], last_n=5)
    assert karar("predict_match", x, "KULUPADI KULUPADI arasindaki son 5 mac", {}) == ("team_h2h", {"club_a": 1, "club_b": 2, "last": 5})
    assert karar("predict_match", v(kulupler=[1, 2]), "KULUPADI ile KULUPADI karsilastir", {}) == ("team_compare", {"club_a": 1, "club_b": 2})
    assert karar("predict_match", v(kulupler=[1, 2]), "KULUPADI KULUPADI kim kazanir", {})[0] == "predict_match"


def test_gecmis_mac_cevabi():
    r = {"ok": True, "club_a": {"id": 1, "name": "GS"}, "club_b": {"id": 2, "name": "FB"}, "wins_a": 1, "draws": 1, "wins_b": 0,
         "matches": [{"date": "2026-04-12", "home": "GS", "away": "FB", "home_goals": 2, "away_goals": 1, "competition": "TUR1"},
                     {"date": "2025-10-01", "home": "FB", "away": "GS", "home_goals": 0, "away_goals": 0, "competition": "TUR1"}]}
    k = cevapla(c("team_h2h", r, intent="team_analysis"), "tr", "")
    assert "GS 1 galibiyet" in k["text"] and "1 beraberlik" in k["text"]
    assert any(s["detail"] == "GS 2-1 FB" for s in k["items"])


def test_gecmis_mac_yoksa_soyler():
    r = {"ok": True, "club_a": {"id": 1, "name": "GS"}, "club_b": {"id": 2, "name": "X"}, "wins_a": 0, "draws": 0, "wins_b": 0, "matches": []}
    assert "maç kaydı yok" in cevapla(c("team_h2h", r, intent="team_analysis"), "tr", "")["text"]


def test_takim_karsilastirma_cevabi():
    oz = lambda g, y: {"matches": 9, "w": g, "d": 1, "l": 8 - g, "points": 3 * g + 1, "goals_for": 20, "goals_against": y,
                       "xg_for_avg": 1.5, "xg_against_avg": 1.0, "shots_for_avg": 12.0, "possession_avg": 55.0, "clean_sheets": 3}
    r = {"ok": True, "season_label": "2026/27", "a": {"club": {"name": "FB"}, "totals": oz(5, 8)}, "b": {"club": {"name": "GS"}, "totals": oz(7, 6)}}
    k = cevapla(c("team_compare", r, intent="team_analysis"), "tr", "")
    assert "FB" in k["text"] and "GS" in k["text"] and "2026/27" in k["text"]
    assert {"label": "Puan", "detail": "FB 16, GS 22"} in k["items"]


# ---------------- sıradaki maç: ihtimal ve rakip ----------------

def test_siradaki_mac_ihtimali_eklenir(monkeypatch):
    cagrilar = []

    def calistir(ad, p):
        cagrilar.append((ad, p))
        if ad == "next_match":
            return {"ok": True, "club": {"id": 1, "name": "FB"}, "match": {"opponent_club_id": 9, "is_home": False}}
        return {"ok": True}

    _sahte(monkeypatch, "next_match", v(masked="bir sonraki maci kazanma ihtimalimiz kac"), calistir)
    s = asistan.sor("x", {"my_club_id": 1})
    assert ("predict_match", {"home": 9, "away": 1}) in cagrilar and "prediction" in s.result


def test_ihtimal_sorulmadiysa_tahmin_yok(monkeypatch):
    cagrilar = []

    def calistir(ad, p):
        cagrilar.append(ad)
        return {"ok": True, "club": {"id": 1, "name": "FB"}, "match": {"opponent_club_id": 9, "is_home": True}}

    _sahte(monkeypatch, "next_match", v(masked="siradaki rakibimiz kim"), calistir)
    asistan.sor("x", {"my_club_id": 1})
    assert "predict_match" not in cagrilar


def test_siradaki_mac_cevabi_ihtimali_one_alir(monkeypatch):
    tahmin = {"ok": True, "home": {"id": 9}, "away": {"id": 1}, "prediction": {
        "home_win": 0.2, "draw": 0.3, "away_win": 0.5, "home_xg": 1.0, "away_xg": 1.5, "scores": [{"home": 1, "away": 2}], "method": "blend"}}
    r = {"ok": True, "club": {"id": 1, "name": "FB"}, "prediction": tahmin,
         "match": {"opponent_name": "Çorum", "is_home": False, "date": "2026-11-08"}}
    from assistant import cozumle

    monkeypatch.setattr(cozumle.DIZIN, "yukle", lambda: type("D", (), {"kulupler": [(9, "Çorum"), (1, "FB")]}))
    t = cevapla(c("next_match", r), "tr", "")["text"]
    assert "Çorum" in t and "%50" in t


def test_rakip_sorusunda_kulup_yoksa_siradaki_rakip_kullanilir(monkeypatch):
    cagrilar = []

    def calistir(ad, p):
        cagrilar.append((ad, p))
        if ad == "next_match":
            return {"ok": True, "club": {"id": 1, "name": "FB"}, "match": {"opponent_club_id": 9, "is_home": True}}
        return {"ok": True, "club": {"id": 9, "name": "R"}}

    _sahte(monkeypatch, "team_analysis", v(masked="rakip takim en cok hangi bolgeden gol atiyor"), calistir)
    s = asistan.sor("x", {"my_club_id": 1})
    assert s.tool == "team_analysis" and s.params["club"] == 9


def test_rakip_anilmadiysa_takim_sorulur(monkeypatch):
    _sahte(monkeypatch, "team_analysis", v(masked="takim nasil oynuyor"))
    assert asistan.sor("x", {"my_club_id": 1}).status == "need_entity"


def test_siradaki_rakip_bulunamazsa_takim_sorulur(monkeypatch):
    _sahte(monkeypatch, "team_analysis", v(masked="rakip nasil oynuyor"), lambda *a: {"ok": False, "reason": "no_data"})
    assert asistan.sor("x", {"my_club_id": 1}).status == "need_entity"


# ---------------- oyuncu listesi: istatistiğe göre sıralama ----------------

@pytest.mark.parametrize("soru, anahtar", [
    ("en cok asist yapan oyuncular", "assists"), ("en cok gol atan forvetler", "goals"), ("en yuksek reytingli stoperler", "rating"),
    ("en cok top calan orta sahalar", "matchstats.headers.tackles"), ("en cok sut atan", "shots"), ("en cok pas isabeti olan", "successful_passes_accuracy"),
    ("en cok gol sansi yaratan", "chances_created"), ("en cok kilit pas atan", "chances_created"), ("mac basi sut pasi yuksek", "chances_created"),
    ("by total aerial duels won", "aerials_won_percent"), ("highest rated centre backs", "rating"), ("most assists", "assists"),
])
def test_liste_olcutu(soru, anahtar):
    assert liste_olcutu(soru)["sort_stat"] == anahtar


@pytest.mark.parametrize("soru", ["gol atan forvetler", "asist yapan oyuncu bul", "en iyi stoperler", "23 yas alti stoper"])
def test_ustunluk_yoksa_siralama_yok(soru):
    assert liste_olcutu(soru) is None


@pytest.mark.parametrize("soru, esik", [("hava topu basarisi 70 uzeri stoperler", 70.0), ("ikili mucadele kazanma orani 65 in uzerinde", 65.0)])
def test_liste_esigi(soru, esik):
    o = liste_olcutu(soru)
    assert o["min_stat"] == esik and o["sort_stat"] in ("aerials_won_percent", "duel_won_percent")


def test_liste_90_dakika_basina():
    assert liste_olcutu("90 dakika basina en cok asist")["sort_per90"] and liste_olcutu("mac basina en cok sut")["sort_per90"]
    assert not liste_olcutu("en cok asist").get("sort_per90")


@pytest.mark.parametrize("soru, n", [("top 5 stoper", 5), ("ilk 3 forvet", 3), ("en iyi 10 oyuncu", 10), ("top 5 liglerinde stoper", None), ("stoper bul", None)])
def test_liste_limiti(soru, n):
    assert liste_limiti(soru) == n


def test_siralama_parametreye_gecer():
    x = v(filters={"competitions": ["TUR1"]})
    arac, p = karar("find_players", x, "en cok asist yapan oyuncular", {})
    assert arac == "find_players" and p == {"competitions": ["TUR1"], "sort_stat": "assists"}


def test_mevki_ve_siralanabilir_istek_reddedilmez(monkeypatch):
    x = v(filters={"position": "Midfield"}, masked="en cok pas isabeti olan on liberolar")
    _sahte(monkeypatch, "find_players", x, lambda *a: {"ok": True, "total": 0, "players": []})
    assert asistan.sor("x").tool == "find_players"


@pytest.mark.parametrize("istat, per90, beklenen", [
    ({"assists": {"value": 5.0, "per90": 0.5}}, False, 5.0), ({"assists": {"value": 5.0, "per90": 0.5}}, True, 0.5),
    ({"aerials_won_percent": {"value": 70.0, "per90": 3.0}}, True, 70.0), ({}, False, None), (None, False, None),
])
def test_stat_degeri(istat, per90, beklenen):
    anahtar = "aerials_won_percent" if istat and "aerials_won_percent" in istat else "assists"
    assert stat_degeri(istat, anahtar, per90) == beklenen


def test_stat_degeri_sezon_yoksa_12_aya_duser():
    m12 = {"chances_created": {"p90": 2.0, "pct": None}, "aerial_duels": {"p90": 5.0, "pct": 60}}
    assert stat_degeri(None, "chances_created", True, m12, 900) == 2.0
    assert stat_degeri(None, "chances_created", False, m12, 900) == 20.0
    assert stat_degeri(None, "aerials_won_percent", False, m12, 900) == 60
    assert stat_degeri({"rating": {"value": 7.0}}, "chances_created", False, None, None) is None


BUL = {"ok": True, "total": 2, "players": [
    {"player_id": 1, "name": "Ali", "age": 20, "club": "X", "market_value_eur": 1000, "stat_value": 8.0},
    {"player_id": 2, "name": "Can", "age": 21, "club": "Y", "market_value_eur": 1000, "stat_value": 2.5}]}


def test_sirali_liste_cevabi():
    k = c("find_players", BUL, entities={"uncovered_words": []}, params={"competitions": ["TUR1"], "sort_stat": "assists"})
    s = cevapla(k, "tr", "en cok asist yapan oyuncular")
    assert "asist" in s["text"] and "sıraladım" in s["text"] and "Uygulayamadığım" not in s["text"]
    assert "asist: 8" in s["items"][0]["detail"] and "asist: 2,5" in s["items"][1]["detail"]


def test_sirali_liste_90_dakika_ve_esik():
    k = c("find_players", BUL, entities={"uncovered_words": []},
          params={"sort_stat": "aerials_won_percent", "min_stat": 70.0, "competitions": ["TUR1"]})
    s = cevapla(k, "tr", "hava topu basarisi 70 uzeri")
    assert "hava topu başarısı en az %70" in s["text"] and "%8" in s["items"][0]["detail"]
    k["params"] = {"sort_stat": "assists", "sort_per90": True, "competitions": ["TUR1"]}
    assert "/ 90 dk" in cevapla(k, "tr", "90 dakika basina en cok asist")["items"][0]["detail"]


def test_sirali_liste_diger_istatistik_uygulanamayan():
    k = c("find_players", BUL, entities={"uncovered_words": []}, params={"sort_stat": "chances_created", "competitions": ["TUR2"]})
    t = cevapla(k, "tr", "en cok kilit pas atan ve hatlar arasi pas")["text"]
    assert "Uygulayamadığım: hatlar arası" in t and "gol şansı yaratma," not in t.split("Uygulayamadığım")[1]


def test_sirali_liste_verisi_yoksa_soyler():
    k = c("find_players", {"ok": True, "total": 0, "players": []}, entities={"uncovered_words": []}, params={"sort_stat": "assists", "competitions": ["ALB1"]})
    assert "asist verisi olan oyuncu bulamadım" in cevapla(k, "tr", "en cok asist")["text"]


# ---------------- filtreler ----------------

@pytest.mark.parametrize("metin, lig", [("Almanya 2. Ligi'nde forvet", "GER2"), ("İspanya 2. liginde", "ESP2"), ("Fransa 2. lig", "FRA2"),
                                        ("İtalya 2. Ligi", "ITA2"), ("Almanya liginde", "GER1")])
def test_ulke_ikinci_ligi(metin, lig):
    assert _kural(metin).filters["competitions"] == [lig]


@pytest.mark.parametrize("metin, boy", [("boyu 190 üstü santrforlar", 190), ("195 üzeri stoper", 195), ("boyu 188 olan", 188)])
def test_boy_filtresi(metin, boy):
    assert _kural(metin).filters["min_height_cm"] == boy


def test_uc_haneli_sayi_boy_sayilmaz():
    assert "min_height_cm" not in _kural("son 100 üstü maç").filters


def test_ayak_sorusu_konu_olur():
    assert "foot" in _kural("sol ayaklı mı sağ ayaklı mı").aspects


# ---------------- oyuncu profili ----------------

def test_profil_boy_ve_ayak_soruldu():
    k = c("player_profile", {"ok": True, "player": OYUNCU, "positions": []}, entities={"aspects": ["age", "height"]})
    t = cevapla(k, "tr", "")["text"]
    assert "180 cm" in t and "Piyasa değeri" not in t
    k = c("player_profile", {"ok": True, "player": OYUNCU, "positions": []}, entities={"aspects": ["foot"]})
    assert "sol ayak" in cevapla(k, "tr", "")["text"] and "left" in cevapla(k, "en", "")["text"]


def test_profil_boy_verisi_yoksa_soyler():
    k = c("player_profile", {"ok": True, "player": {**OYUNCU, "height_cm": None}, "positions": []}, entities={"aspects": ["height"]})
    assert "Boy bilgisi yok" in cevapla(k, "tr", "")["text"]


def test_tanınan_ad_tanınmış_oyuncuya_gider(monkeypatch):
    import time

    from assistant import cozumle

    d = cozumle._Dizin()
    d.oyuncular = [(1, "Carlos Vinícius", normalize("Carlos Vinícius"), 1, "Grêmio", 6_000_000),
                   (2, "Vinicius Junior", normalize("Vinicius Junior"), 2, "Real Madrid", 150_000_000)]
    d.kulupler, d.tm_kulup, d.hocalar = [], {}, []
    d._zaman = time.monotonic()
    monkeypatch.setattr(cozumle, "DIZIN", d)
    s = cozumle.oyuncu_bul("vinicius")
    assert s.match.id == 2 and s.assumed


# ---------------- oyuncu: kariyer, değer, sayılar ----------------

@pytest.mark.parametrize("soru, konu", [("hangi takimlarda oynadi", "transfer"), ("kariyeri nasil", "transfer"), ("previous clubs", "transfer"),
                                        ("piyasa degeri nasil degisti", "deger"), ("degeri artti mi", "deger"), ("value history", "deger")])
def test_oyuncu_kariyer_deger_konusu(soru, konu):
    assert oyuncu_olcum_konusu(soru) == konu


def test_deger_yonlendirme():
    assert karar("player_profile", v([5]), "OYUNCUADI piyasa degeri nasil degisti", {}) == ("player_value_history", {"player": 5})


def test_deger_ozeti_degismeyenleri_atlar():
    satirlar = [(date(2022, 1, 1), 10), (date(2023, 1, 1), 10), (date(2024, 1, 1), 100), (date(2025, 1, 1), 75)]
    o = deger_ozeti(satirlar)
    assert o["peak"] == {"date": "2024-01-01", "value": 100} and [s["value"] for s in o["changes"]] == [75, 100, 10]
    assert deger_ozeti([]) == {"peak": None, "changes": []}


def test_deger_cevabi():
    r = {"ok": True, "player": OYUNCU, "peak": {"date": "2024-01-01", "value": 100_000_000},
         "changes": [{"date": "2025-01-01", "value": 75_000_000}, {"date": "2024-01-01", "value": 100_000_000}]}
    k = cevapla(c("player_value_history", r), "tr", "")
    assert "22,0 mn €" in k["text"] and "100,0 mn €" in k["text"] and {"label": "2025-01", "detail": "75,0 mn €"} in k["items"]


def test_deger_gecmisi_yok():
    assert "değer geçmişi yok" in cevapla(c("player_value_history", {"ok": True, "player": OYUNCU, "peak": None, "changes": []}), "tr", "")["text"]


@pytest.mark.parametrize("soru, anahtar", [
    ("kac top caldi", "matchstats.headers.tackles"), ("kac faulu var", "fouls"), ("kac kurtaris yapti", "saves"), ("kac pas arasi", "interceptions"),
    ("kac uzaklastirma", "clearances"), ("kac orta yapti", "crosses_succeeeded"), ("reytingi kac", "rating"), ("kac asist", "assists"), ("kac gol", "goals"),
])
def test_oyuncu_istatistik_kaliplari(soru, anahtar):
    assert any(anahtar in g for g in istenenler(soru, ISTENEN_STAT))


def _istat_sonuc(**ek):
    return {"ok": True, "player": OYUNCU, "seasons": [],
            "current_season": {"season": "2026/2027", "minutes": 620, "stats": {
                "shots": {"value": 20.0, "per90": 3.2, "pct90": 80}, "goals": {"value": 8.0, "per90": 1.1}, "assists": {"value": 0.0}}},
            "last_365": {"matches": 50, "minutes": 3900, "goals": 20, "assists": 14, "squad_without_playing": 0, "source": "fotmob"}, **ek}


def test_istatistikte_toplam_da_yazar():
    k = cevapla(c("player_stats", _istat_sonuc(), entities={}), "tr", "bu sezon kac sut atti")
    assert any(s["label"] == "şut" and "toplam 20" in s["detail"] and "3,20 / 90 dk" in s["detail"] for s in k["items"])


def test_sezon_cumlesi_mac_verisi_daha_yeniyse_onu_kullanir():
    r = _istat_sonuc(league_season={"minutes": 710, "goals": 9, "assists": 0})
    assert "710 dakikada 9 gol" in cevapla(c("player_stats", r, entities={}), "tr", "")["text"]
    r = _istat_sonuc(league_season={"minutes": 500, "goals": 3, "assists": 0})
    assert "620 dakikada 8 gol" in cevapla(c("player_stats", r, entities={}), "tr", "")["text"]


# ---------------- bulunamayan oyuncu ----------------

def test_kapsam_disi_sanilan_oyuncu_sorusu_adi_soyler(monkeypatch):
    _sahte(monkeypatch, "out_of_scope", v(masked="icardi nin kac faulu var", kalan="icardi nin kac faulu var"))
    s = asistan.sor("x")
    assert s.status == "need_entity" and s.missing == "player" and s.entities["uncovered_words"] == ["icardi"]
    t = cevapla(s.to_dict(), "tr", "icardi nin kac faulu var")["text"]
    assert '"Icardi" adında bir oyuncu bulamadım' in t


def test_gercek_kapsam_disi_kalir(monkeypatch):
    _sahte(monkeypatch, "out_of_scope", v(masked="yarin hava nasil olacak", kalan="yarin hava nasil olacak"))
    assert asistan.sor("x").status == "ok"


def test_iki_oyuncu_gerekirken_bulunamayan_ad_soylenir():
    k = {"status": "need_entity", "intent": "compare_players", "confidence": 0.9, "alternatives": [], "tool": None, "result": None,
         "missing": "two_players", "entities": {"uncovered_words": ["icardi"]}}
    assert '"Icardi"' in cevapla(k, "tr", "")["text"]


# ---------------- takım ölçütleri ----------------

@pytest.mark.parametrize("soru, olcut", [("topa ne kadar sahip oluyor", "possession"), ("son 5 macinin sonuclari", "results"), ("results", "results"),
                                         ("savunmasi nasil", "defense"), ("hucumu nasil", "attack"), ("kac puan topladi", "rank")])
def test_yeni_takim_olcutleri(soru, olcut):
    assert olcut in takim_olcutleri(soru)


@pytest.mark.parametrize("soru", ["zayif yonu ne", "en cok sikinti cektigi nokta", "en buyuk sorunu ne", "weak spot"])
def test_takim_zayif_konusu(soru):
    assert takim_konusu(soru) == "zayif_halka"


def test_gol_yemedigi_mac_sayilir():
    m = [{"source": "f", "match_id": i, "team_ref": "a", "opponent_ref": "b", "goals_for": 1, "goals_against": g,
          "xg_for": None, "xg_against": None, "shots_for": None, "shots_against": None, "possession": None} for i, g in enumerate([0, 0, 2])]
    assert olcum_ozeti(m)["clean_sheets"] == 2


def _olcum(metrics, **kw):
    taban = {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 15, "goals_against": 9, "points": 18, "clean_sheets": 3,
             "xg_for_avg": 1.5, "xg_against_avg": 1.1, "xg_matches": 8, "shots_for_total": 120, "shots_for_avg": 12.0,
             "shots_against_avg": 9.0, "shots_matches": 10, "possession_avg": 55.0, "fouls_total": None, "fouls_avg": None,
             "fouls_against_avg": None, "foul_share": None, "foul_matches": 0, "yellow_cards": 0, "red_cards": 0,
             "comeback_wins": 0, "comeback_matches": 0}
    return {"ok": True, "club": {"id": 1, "name": "Konya"}, "metrics": metrics, "totals": taban, "rank": None,
            "scope": {"last": 10, "season": None, "season_label": None, "venue": None}, **kw}


def test_kayitta_puan_da_yazar():
    assert "18 puan" in cevapla(c("team_metrics", _olcum(["record"]), intent="team_analysis"), "tr", "")["text"]


def test_savunma_ve_hucum_cumleleri():
    t = cevapla(c("team_metrics", _olcum(["defense"]), intent="team_analysis"), "tr", "")["text"]
    assert "9 gol yedi" in t and "3 maçta gol yemedi" in t and "1,10" in t
    t = cevapla(c("team_metrics", _olcum(["attack"]), intent="team_analysis"), "tr", "")["text"]
    assert "15 gol attı" in t and "1,50" in t and "12,0 şut" in t


def test_mac_sonuclari_listelenir():
    r = _olcum(["results"], matches=[{"date": "2026-10-20", "opponent": "Rakip", "is_home": True, "gf": 2, "ga": 1}])
    k = cevapla(c("team_metrics", r, intent="team_analysis"), "tr", "")
    assert k["items"][0]["detail"] == "Ev, Rakip: 2-1"


@pytest.mark.parametrize("soru", ["ev sahibi olarak", "bu sezon kac kart gordu", "record at home"])
def test_olcum_sorusundaki_siradan_kelimeler_anlasilmayan_sayilmaz(soru):
    from assistant.asistan import kapsanmayan_kelimeler

    assert kapsanmayan_kelimeler(soru) == []


def test_oruntu_yok_metni_sifir_kural_demez():
    r = {"ok": True, "mode": "opponent", "club": {"id": 5, "name": "Çorum FK"}, "kisa_liste": [], "toplam": 0, "calismayan": 0}
    t = cevapla(c("tactics", r, intent="tactical_advice"), "tr", "")["text"]
    assert "Çorum FK" in t and "0 kural" not in t


# ---------------- anlaşılmayan kelimeler özgün yazımıyla ----------------

def test_uygulanamayan_kelime_ozgun_yazilir():
    k = c("find_players", {"ok": True, "total": 0, "players": []}, params={"competitions": ["TUR1"]},
          entities={"uncovered_words": ["maaliyeti"], "uncovered_display": ["maaliyeti"]})
    k["entities"] = {"uncovered_words": ["dusuk"], "uncovered_display": ["düşük"]}
    assert "Uygulayamadığım: düşük" in cevapla(k, "tr", "")["text"]


def test_ozgun_yazim_sorudan_alinir(monkeypatch):
    x = v(filters={"competitions": ["TUR1"]}, masked="super lig dusuk", kalan="dusuk")
    _sahte(monkeypatch, "find_players", x, lambda *a: {"ok": True, "total": 0, "players": []})
    monkeypatch.setattr(asistan, "kapsanmayan_kelimeler", lambda m: ["dusuk"])
    assert asistan.sor("Süper Lig düşük").entities["uncovered_display"] == ["düşük"]


# ---------------- gerçek veride görülenler ----------------

def _iki_sezon_havuz():
    return pd.DataFrame({"stats": [{"shots": {"value": 35.0, "per90": 3.0}}, None],
                         "m12_stats": [None, {"total_shots": {"p90": 3.0}}], "m12_minutes": [None, 1700.0], "fm_minutes": [900.0, None]})


def test_sezon_ve_12_ay_karistirilmaz():
    from recommend_routes import stat_sutunu

    # Birinin sezon verisi varsa 12 aylık tahmin (56,7) sezon toplamının (35) önüne geçmez
    assert stat_sutunu(_iki_sezon_havuz(), "shots", False) == [35.0, None]


def test_kimsede_sezon_verisi_yoksa_12_ay_kullanilir():
    from recommend_routes import stat_sutunu

    havuz = pd.DataFrame({"stats": [None, None], "m12_stats": [{"total_shots": {"p90": 3.0}}, {"total_shots": {"p90": 1.0}}],
                          "m12_minutes": [900.0, 900.0], "fm_minutes": [None, None]})
    assert stat_sutunu(havuz, "shots", False) == [30.0, 10.0]


@pytest.mark.parametrize("anahtar, per90, oranli", [("rating", False, True), ("aerials_won_percent", False, True), ("assists", True, True),
                                                    ("assists", False, False), ("goals", False, False)])
def test_oranli_olcut(anahtar, per90, oranli):
    from recommend_routes import oranli_olcut

    assert oranli_olcut(anahtar, per90) is oranli


def test_oranli_olcutte_az_sure_elenir():
    from recommend_routes import SIRALAMA_EN_AZ_DAKIKA, yeterli_sure

    havuz = pd.DataFrame({"fm_minutes": [SIRALAMA_EN_AZ_DAKIKA, 50.0, None], "m12_minutes": [None, None, 900.0]})
    assert yeterli_sure(havuz, "rating", False).tolist() == [True, False, True]
    assert yeterli_sure(havuz, "assists", False).tolist() == [True, True, True]


def test_sezon_cumlesi_ve_satir_ayni_golu_soyler():
    r = _istat_sonuc(league_season={"minutes": 710, "goals": 9, "assists": 0})
    k = cevapla(c("player_stats", r, entities={}), "tr", "kac gol atti")
    satir = next(s for s in k["items"] if s["label"] == "gol")
    assert "710 dakikada 9 gol" in k["text"] and "toplam 9" in satir["detail"] and "1,14 / 90 dk" in satir["detail"]


def test_tahmin_metni_takim_adlarini_yazar(monkeypatch):
    from assistant import cozumle

    monkeypatch.setattr(cozumle.DIZIN, "yukle", lambda: type("D", (), {"kulupler": []}))
    r = {"ok": True, "home": {"elo": 1800}, "away": {"elo": 1810}, "home_name": "Fenerbahçe", "away_name": "Galatasaray", "prediction": {
        "home_win": 0.44, "draw": 0.25, "away_win": 0.31, "home_xg": 1.7, "away_xg": 1.4, "scores": [{"home": 1, "away": 1}], "method": "blend"}}
    t = cevapla(c("predict_match", r), "tr", "")["text"]
    assert "Fenerbahçe kazanır %44" in t and "Galatasaray kazanır %31" in t and "Ev sahibi" not in t


def test_kartli_oyuncu_sorusu_takim_lideri():
    assert karar("out_of_scope", v(), "takimimizda kartli oyuncu var mi", {"my_club_id": 3}) == ("team_leaders", {"club": 3, "metric": "cards"})


def test_kendi_takim_sorusu_oyuncu_adi_sanilmaz(monkeypatch):
    _sahte(monkeypatch, "out_of_scope", v(masked="takimimizda kac faul var", kalan="takimimizda kac faulxyz var"))
    monkeypatch.setattr(asistan, "kapsanmayan_kelimeler", lambda m: ["faulxyz"])
    assert asistan.sor("x", {"my_club_id": 3}).status != "need_entity"


def test_ingilizce_tekil_cogul():
    t = cevapla(c("team_metrics", {**_olcum(["record"]), "totals": {**_olcum(["record"])["totals"], "w": 1, "d": 1, "l": 1}}, intent="team_analysis"), "en", "")["text"]
    assert "1 win," in t and "1 draw," in t and "1 loss," in t


def test_sirali_liste_metni_akici():
    k = c("find_players", BUL, entities={"uncovered_words": []}, params={"sort_stat": "goals", "competitions": ["TUR1"]})
    assert "gol sırasına göre sıraladım" in cevapla(k, "tr", "en cok gol atan")["text"]


@pytest.mark.parametrize("soru", ["topa ne kadar sahip oluyor", "hava topu 70 uzeri", "190 ustu"])
def test_olcum_kelimeleri_anlasilmayan_degil(soru):
    from assistant.asistan import kapsanmayan_kelimeler

    assert kapsanmayan_kelimeler(soru) == []


def test_gol_sansi_ayrica_gol_sayilmaz():
    assert istenenler("en cok gol sansi yaratan", ISTENEN_STAT) == [["chances_created"]]
    assert ["goals"] in istenenler("kac gol ve gol sansi", ISTENEN_STAT) or ["goals"] in istenenler("kac gol atti", ISTENEN_STAT)


def test_sakatlik_riski_neyi_olctugunu_soyler():
    r = {"ok": True, "player": OYUNCU, "injuries": [], "current_injury": None, "injury_risk": {"p_injury_365": 0.94, "percentile": 99}}
    tr = cevapla(c("player_injuries", r, entities={}), "tr", "")["text"]
    assert "en az 4 gün kaçırtan bir sakatlık" in tr and "%94" in tr
    assert "keeps him out" not in cevapla(c("player_injuries", r, entities={}), "en", "")["text"]
    assert "at least 4 days" in cevapla(c("player_injuries", r, entities={}), "en", "")["text"]
