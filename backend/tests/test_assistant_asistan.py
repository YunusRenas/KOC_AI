from datetime import date

import pytest

from assistant.asistan import karar
from assistant.varliklar import Varliklar


def v(oyuncular=(), kulupler=(), **kw):
    x = Varliklar(**kw)
    x.players = [{"id": i, "name": f"O{i}"} for i in oyuncular]
    x.clubs = [{"id": i, "name": f"K{i}"} for i in kulupler]
    return x


def test_oyuncu_niyeti_varliktan_ya_da_baglamdan():
    assert karar("player_profile", v([5]), "", {}) == ("player_profile", {"player": 5})
    # "peki onun sakatlıkları?" → son konuşulan oyuncu
    assert karar("player_injuries", v(), "", {"player_id": 9}) == ("player_injuries", {"player": 9})
    assert karar("player_stats", v(), "", {}) == (None, "player")


def test_benzer_oyuncu_butce_ve_ucuz():
    arac, p = karar("similar_players", v([5], filters={"max_value": 5_000_000}), "OYUNCUADI yerine daha ucuz", {})
    assert arac == "similar_players" and p == {"player": 5, "max_value": 5_000_000, "cheaper": True}


def test_karsilastirma_baglamla_tamamlanir():
    assert karar("compare_players", v([1, 2]), "", {}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([2]), "", {"player_id": 1}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([2]), "", {}) == (None, "two_players")


def test_oyuncu_bulma_sadece_bilinen_filtreler():
    x = v(filters={"age_max": 22, "regions": ["balkans"], "contract_until_max": date(2027, 6, 30), "bilinmeyen": 1})
    arac, p = karar("find_players", x, "", {})
    assert arac == "find_players" and p == {"age_max": 22, "regions": ["balkans"], "contract_until_max": date(2027, 6, 30)}


def test_takim_analizi_ve_rakip_takim_baglami():
    assert karar("team_analysis", v(kulupler=[7], last_n=5), "", {}) == ("team_analysis", {"club": 7, "last": 5})
    # "rakip takım ... kaç gol attı" → son konuşulan kulüp
    assert karar("team_analysis", v(), "rakip takim", {"club_id": 8}) == ("team_analysis", {"club": 8, "last": 10})
    assert karar("next_match", v(), "siradaki rakibimiz kim", {"my_club_id": 3}) == ("next_match", {"club": 3})


def test_mac_tahmini_biz():
    assert karar("predict_match", v(kulupler=[1, 2]), "", {}) == ("predict_match", {"home": 1, "away": 2})
    assert karar("predict_match", v(kulupler=[2]), "biz KULUPADI yener miyiz", {"my_club_id": 1}) == \
        ("predict_match", {"home": 1, "away": 2})
    assert karar("predict_match", v(kulupler=[2]), "KULUPADI yener mi", {}) == (None, "two_clubs")


def test_aracsiz_niyetler():
    assert karar("greeting_help", v(), "merhaba", {}) == (None, None)
    assert karar("out_of_scope", v(), "hava nasil", {}) == (None, None)


def test_taktik_yonlendirme():
    # Soru 14: diziliş + konu, kulüp yok → bilgi kartı (bağlamdaki kulüp KULLANILMAZ)
    x = v(formation_text="4-2-3-1")
    assert karar("tactical_advice", x, "4 2 3 1 dizlisinde stoper ikilisi", {"club_id": 8}) == \
        ("tactics", {"mode": "card", "formation": "4-2-3-1", "topic": None, "query": "4 2 3 1 dizlisinde stoper ikilisi"})
    # Soru 10: kadro isteği → kendi takımına göre diziliş (rakip bağlamdan)
    k = v(lineup_request=True)
    assert karar("tactical_advice", k, "", {"my_club_id": 1, "club_id": 5}) == \
        ("tactics", {"mode": "lineup", "own": 1, "club": 5})
    assert karar("tactical_advice", k, "", {"my_club_id": 1, "club_id": 1}) == \
        ("tactics", {"mode": "lineup", "own": 1, "club": None})
    assert karar("tactical_advice", k, "", {}) == (None, "own_team")
    # Soru 11: kulüp + baskı
    assert karar("tactical_advice", v(kulupler=[5], tactic_topic="baski"), "", {"my_club_id": 1}) == \
        ("tactics", {"mode": "opponent", "club": 5, "own": 1, "topic": "baski"})
    # Soru 15: "rakip takım" + duran top → bağlamdaki kulüp
    assert karar("tactical_advice", v(tactic_topic="duran_top"), "", {"club_id": 5}) == \
        ("tactics", {"mode": "opponent", "club": 5, "own": None, "topic": "duran_top"})
    # Rakip yok: kendi takım varsa sıradaki rakip, yoksa sor
    assert karar("tactical_advice", v(), "", {"my_club_id": 1}) == \
        ("tactics", {"mode": "opponent", "club": "next", "own": 1, "topic": None})
    assert karar("tactical_advice", v(), "", {}) == (None, "club")


def test_taktik_ayni_takim():
    from assistant.araclar import calistir

    sonuc = calistir("tactics", {"mode": "opponent", "club": 5, "own": 5})
    assert sonuc["ok"] is False and sonuc["reason"] == "same_team"


def test_taktik_bilgi_karti_eslesir():
    from assistant.araclar import calistir

    r = calistir("tactics", {"mode": "card", "formation": "4-2-3-1", "query": "4 2 3 1 dizlisinde stoper ikilisi nasil olmali"})
    assert r["ok"] and r["kart"]["id"] == "4231-stoper-ikilisi" and r["kart"]["metin"]["tr"]
    yok = calistir("tactics", {"mode": "card", "formation": "4-2-3-1", "query": "kaleci nasil olmali"})
    assert yok["kart"] is None and len(yok["oneriler_kart"]) == 3


def test_kadro_sorusu_dizilis_icerse_de_kadroya_gider():
    # "Elimdeki kadroyla 4-3-3 mü 4-4-2 mi oynamalıyım?" → kart değil, kadroya göre diziliş
    x = v(formation_text="4-3-3", lineup_request=True)
    assert karar("tactical_advice", x, "", {"my_club_id": 1}) == ("tactics", {"mode": "lineup", "own": 1, "club": None})


def test_baglamdaki_kulup_kendi_takimimsa_siradaki_rakip():
    assert karar("tactical_advice", v(tactic_topic="duran_top"), "", {"my_club_id": 1, "club_id": 1}) == \
        ("tactics", {"mode": "opponent", "club": "next", "own": 1, "topic": "duran_top"})


def test_kart_onerileri_ingilizcede_ingilizce_konu():
    from assistant.araclar import calistir

    yok = calistir("tactics", {"mode": "card", "formation": "4-2-3-1", "query": "goalkeeper", "lang": "en"})
    assert yok["oneriler_kart"] and all(o.isascii() for o in yok["oneriler_kart"])


def test_karsilastirma_sayfasi_iki_oyuncu():
    assert karar("compare_players", v(), "", {"player_ids": [1, 2]}) == ("compare_players", {"players": [1, 2]})
    assert karar("compare_players", v([5, 6]), "", {"player_ids": [1, 2]}) == ("compare_players", {"players": [5, 6]})
    assert karar("player_injuries", v(), "", {"player_ids": [1, 2], "player_id": 9})[1]["player"] == 1


def test_sorudaki_ad_etiketi_yener():
    assert karar("player_injuries", v([77]), "", {"player_id": 123, "player_ids": [1, 2]})[1]["player"] == 77


def test_belirsiz_ad_etiketin_oyuncusuna_dusmez():
    # Muriqi'nin sayfasında "İrfan Can'ın sakatlıkları": iki İrfan Can var → seçenek sorulmalı, Muriqi değil
    belirsiz = {"entity": "player", "reason": "ambiguous", "query": "irfan can", "candidates": [{"id": 7}, {"id": 8}]}
    x = v()
    x.problems = [belirsiz]
    assert karar("player_injuries", x, "", {"player_id": 123}) == (None, "player")
    y = v([5])
    y.problems = [belirsiz]
    assert karar("compare_players", y, "", {"player_ids": [1, 2], "player_id": 9}) == (None, "two_players")


def test_anlamsiz_yazi_taninan_kelime_yoksa():
    from assistant.asistan import anlamsiz

    def v(maske, **alan):
        return Varliklar(masked=maske, **alan)

    assert anlamsiz(v("asdfgh")) and anlamsiz(v("qwerty zxcv"))
    # Şablonlarda geçen selam/teşekkür ve adsız takip soruları anlamlı
    for maske in ("merhaba", "naber", "thanks", "hi", "nereli", "hangisi daha iyi", "how old is he", "kac yasinda"):
        assert not anlamsiz(v(maske)), maske
    # Ad ya da kulüp yakalandıysa ya da kural bir filtre çıkardıysa anlamsız değil
    assert not anlamsiz(v("OYUNCUADI"))
    assert not anlamsiz(v("xyzt", filters={"age_max": 22}))


def test_bilinmeyen_kelimeler_ad_adayini_verir():
    from assistant.asistan import bilinmeyen_kelimeler

    # Kesme işaretinden kalan ek ("nin") ve soru kelimeleri ad adayı değil
    assert bilinmeyen_kelimeler("icardi nin sakatliklari ne") == ["icardi"]
    assert bilinmeyen_kelimeler("OYUNCUADI kac yasinda") == []


# ---------------- 8.7c: konu → yeni araçlar ----------------

def test_kanat_sorusu_opponent_play_cagirir():
    assert karar("team_analysis", v(kulupler=[7]), "kulupadi hangi kanattan oynuyor", {}) == \
        ("opponent_play", {"club": 7, "last": 10, "topic": "kanat"})
    # konusuz soru eskisi gibi takım analizi
    assert karar("team_analysis", v(kulupler=[7]), "kulupadi analiz et", {}) == ("team_analysis", {"club": 7, "last": 10})


def test_adsiz_kanat_sorusu_baglamdaki_kulup():
    # Rakip sayfasında "hangi kanattan oynuyor?" → açık sayfadaki kulüp
    assert karar("team_analysis", v(), "hangi kanattan oynuyor", {"club_id": 142}) == \
        ("opponent_play", {"club": 142, "last": 10, "topic": "kanat"})


def test_form_sorusu_mac_profili_cagirir():
    assert karar("player_stats", v([5]), "oyuncuadi son 5 macta nasil", {}) == \
        ("player_match_profile", {"player": 5, "topic": "form"})
    assert karar("player_stats", v([5]), "oyuncuadi sahanin neresinde oynuyor", {}) == \
        ("player_match_profile", {"player": 5, "topic": "saha"})
    assert karar("player_stats", v([5]), "oyuncuadi bu sezon kac gol atti", {}) == ("player_stats", {"player": 5})


def test_konusuz_takim_analizine_oyun_eklenir(monkeypatch):
    from assistant import asistan

    class Model:
        esik = 0.0

        def tahmin(self, metin, k=3):
            return [("team_analysis", 0.9), ("next_match", 0.05), ("tactical_advice", 0.05)]

    def sahte_cikar(metin):
        x = v(kulupler=[7])
        x.masked = "KULUPADI analiz et"
        return x

    cagrilar = []

    def sahte_calistir(arac, parametre):
        cagrilar.append((arac, parametre))
        return {"tool": arac, "ok": True, "club": {"id": 7, "name": "K7"}}

    monkeypatch.setattr(asistan, "tahminci", lambda: Model())
    monkeypatch.setattr(asistan, "cikar", sahte_cikar)
    monkeypatch.setattr(asistan, "calistir", sahte_calistir)
    monkeypatch.setattr(asistan, "anlamsiz", lambda v: False)
    c = asistan.sor("KULUPADI analiz et")
    assert [a for a, _ in cagrilar] == ["team_analysis", "opponent_play"]
    assert cagrilar[1][1] == {"club": 7, "last": 10} and c.result["play"]["tool"] == "opponent_play"


# ---------------- 8.7c inceleme (a): yüzdelik sorusu sezon istatistiğine düşer ----------------

def _yuzdelik_sor(monkeypatch, masked, kapsam):
    from assistant import asistan

    class Model:
        esik = 0.0

        def tahmin(self, metin, k=3):
            return [("player_stats", 0.9), ("player_profile", 0.05), ("compare_players", 0.05)]

    def sahte_cikar(metin):
        x = v([5])
        x.masked = masked
        return x

    cagrilar = []

    def sahte_calistir(arac, parametre):
        cagrilar.append((arac, parametre))
        if arac == "player_match_profile":
            return {"tool": arac, "ok": True, "player": {"id": 5, "name": "O5"},
                    "profile": {"coverage": {"stats": kapsam, "heatmap": False}}}
        return {"tool": arac, "ok": True, "player": {"id": 5, "name": "O5"}}

    monkeypatch.setattr(asistan, "tahminci", lambda: Model())
    monkeypatch.setattr(asistan, "cikar", sahte_cikar)
    monkeypatch.setattr(asistan, "calistir", sahte_calistir)
    monkeypatch.setattr(asistan, "anlamsiz", lambda v: False)
    return asistan.sor(masked), cagrilar


def test_mac_istatistigi_yoksa_sezon_istatistigine_duser(monkeypatch):
    # URU1/BUL1 gibi maç istatistiği olmayan liglerde "liginde kaçıncı" eskisi gibi sezon istatistiğiyle cevaplanır
    c, cagrilar = _yuzdelik_sor(monkeypatch, "OYUNCUADI 90 dakikada kac pas atiyor liginde kacinci", False)
    assert [a for a, _ in cagrilar] == ["player_match_profile", "player_stats"]
    assert c.tool == "player_stats" and c.params == {"player": 5} and c.result["tool"] == "player_stats"


def test_yalniz_sezonda_olan_istatistik_sezon_istatistigine_duser(monkeypatch):
    # "hatlar arası pas" maç profilinde yok; sezon istatistiğinde var
    c, cagrilar = _yuzdelik_sor(monkeypatch, "OYUNCUADI hatlar arasi pas liginde kacinci", True)
    assert c.tool == "player_stats"


def test_mac_istatistigi_varsa_mac_profili_kalir(monkeypatch):
    c, cagrilar = _yuzdelik_sor(monkeypatch, "OYUNCUADI 90 dakikada kac pas atiyor liginde kacinci", True)
    assert [a for a, _ in cagrilar] == ["player_match_profile"] and c.tool == "player_match_profile"


def test_oyuncu_soran_taktik_sorusu_siradaki_rakibe_gitmez():
    """"Uğurcan'ın zayıf noktaları": oyuncu sorulmuşken sessizce sıradaki rakibin önerileri verilmesin."""
    assert karar("tactical_advice", v([5]), "", {"my_club_id": 141}) == (
        "player_match_profile", {"player": 5, "topic": "yuzdelik"})


def test_kulup_de_varsa_taktik_rakibe_gider():
    arac, p = karar("tactical_advice", v([5], [7]), "", {"my_club_id": 141})
    assert arac == "tactics" and p["club"] == 7


def test_yalniz_hoca_sorulursa_kapsam_disi_ve_acik_mesaj(monkeypatch):
    from assistant import asistan
    from assistant.cevap import cevapla

    class Model:
        esik = 0.0

        def tahmin(self, metin, k=3):
            return [("similar_players", 0.5), ("player_stats", 0.3), ("team_analysis", 0.2)]

    monkeypatch.setattr(asistan, "tahminci", lambda: Model())
    monkeypatch.setattr(asistan, "cikar", lambda metin: v(coaches=["Okan Buruk"], masked="okan buruk oyun sistemi"))
    c = asistan.sor("Okan Buruk oyun sistemi")
    assert c.intent == "out_of_scope" and c.tool is None
    assert cevapla(c.to_dict(), "tr")["text"].startswith("Okan Buruk bir teknik direktör")


def test_gol_yememe_sorusu_kendi_aracina_gider():
    assert karar("player_stats", v([5]), "kac macta gol yemedi", {}) == ("player_clean_sheets", {"player": 5})


def test_ceza_sahasi_sorusunda_kutu_verisi_eklenir(monkeypatch):
    from assistant import asistan

    class Model:
        esik = 0.0

        def tahmin(self, metin, k=3):
            return [("team_analysis", 0.9), ("player_stats", 0.05), ("next_match", 0.05)]

    cagrilar = []

    def sahte_calistir(ad, p):
        cagrilar.append(ad)
        return {"ok": True, "tool": ad}

    monkeypatch.setattr(asistan, "tahminci", lambda: Model())
    monkeypatch.setattr(asistan, "anlamsiz", lambda x: False)
    monkeypatch.setattr(asistan, "calistir", sahte_calistir)
    monkeypatch.setattr(asistan, "cikar", lambda m: v(kulupler=[7], aspects=["box_touches"], masked="KULUPADI"))
    c = asistan.sor("x")
    assert "team_box_touches" in cagrilar and c.result["box_touches"]["tool"] == "team_box_touches"


def test_duran_top_savunma_sorusu_motora_yon_olarak_gider():
    x = v(tactic_topic="duran_top", duran_top_savunma=True)
    assert karar("tactical_advice", x, "", {"my_club_id": 1}) == \
        ("tactics", {"mode": "opponent", "club": "next", "own": 1, "topic": "duran_top", "yon": "savunma"})


def test_yedek_sorusu_yedek_aracina_gider():
    assert karar("player_stats", v([5]), "yedekten girince katkisi", {}) == ("player_bench", {"player": 5})
    assert karar("player_stats", v([5]), "son 20 dakikada yedekten girdigi maclarda", {}) == \
        ("player_bench", {"player": 5, "son_dakika": 20})


class _Model:
    esik = 0.0

    def __init__(self, niyet):
        self.niyet = niyet

    def tahmin(self, masked, k=3):
        return [(self.niyet, 0.9), ("out_of_scope", 0.05), ("greeting_help", 0.05)]


@pytest.mark.db
def test_filtresiz_ve_anlasilmayan_oyuncu_aramasi_liste_dokmez(monkeypatch):
    import assistant.asistan as asistan

    monkeypatch.setattr(asistan, "tahminci", lambda: _Model("find_players"))
    monkeypatch.setattr(asistan, "calistir", lambda *a: pytest.fail("araç çağrılmamalı"))
    c = asistan.sor("yorgunluk puani yuksek olanlara mikro toparlanma antrenmani")
    assert c.intent == "out_of_scope" and c.tool is None


@pytest.mark.db
def test_filtresiz_ama_anlasilan_oyuncu_aramasi_calisir(monkeypatch):
    import assistant.asistan as asistan

    monkeypatch.setattr(asistan, "tahminci", lambda: _Model("find_players"))
    monkeypatch.setattr(asistan, "calistir", lambda *a: {"ok": True, "total": 0, "players": []})
    assert asistan.sor("bana iyi bir oyuncu bul").tool == "find_players"


@pytest.mark.db
def test_kapsanmayan_kelimeler_varliklarda(monkeypatch):
    import assistant.asistan as asistan

    monkeypatch.setattr(asistan, "tahminci", lambda: _Model("find_players"))
    monkeypatch.setattr(asistan, "calistir", lambda *a: {"ok": True, "total": 0, "players": []})
    c = asistan.sor("23 yaş altı stoper bul mikrotoparlanma")
    assert c.entities["uncovered_words"] == ["mikrotoparlanma"]


@pytest.mark.parametrize("metin", ["fizisel oyuncusnun", "atilan gol sayisi", "yapilan pas", "alinabilecek oyuncu",
                                   "ceza sahasinda bulusma", "potansiyelli oyuncu"])
def test_kapsanmayan_yazim_hatasi_ve_cekimi_saymaz(metin):
    from assistant.asistan import kapsanmayan_kelimeler

    assert kapsanmayan_kelimeler(metin) == []


@pytest.mark.parametrize("metin, kelime", [("kademe hatasi", "kademe"), ("efor dususu", "efor"), ("mikro antrenman", "mikro")])
def test_kapsanmayan_gercek_istegi_yakalar(metin, kelime):
    from assistant.asistan import kapsanmayan_kelimeler

    assert kelime in kapsanmayan_kelimeler(metin)


# ---------------- ölçüm katmanına yönlendirme ----------------

@pytest.mark.parametrize("soru, beklenen", [
    ("KULUPADI bu sene ligde kac mac sonradan gelip kazandi", {"metrics": ["comebacks"], "season": "current"}),
    ("KULUPADI onceki sezon kacinci bitirdi kac galibiyet", {"metrics": ["record", "rank"], "season": "previous"}),
    ("KULUPADI son 10 mac faul yuzdeleri", {"metrics": ["fouls"], "last": 10}),
    ("KULUPADI kendi evinde son 5 macta ne kadar sut cekti", {"metrics": ["shots"], "last": 5, "venue": "home"}),
    ("KULUPADI deplasmanda kac gol atti", {"metrics": ["record"], "venue": "away"}),
    ("KULUPADI evinde ve deplasmanda xg farki", {"metrics": ["xg"], "venue": "both"}),
    ("KULUPADI kacinci sirada", {"metrics": ["rank"], "season": "current"}),
    ("KULUPADI gecen sezon nasildi", {"metrics": ["record"], "season": "previous"}),
])
def test_takim_olcum_yonlendirme(soru, beklenen):
    x = v(kulupler=[7], last_n=(10 if "son 10" in soru else 5 if "son 5" in soru else None))
    arac, p = karar("team_analysis", x, soru, {})
    assert arac == "team_metrics" and p == {"club": 7, **beklenen}


@pytest.mark.parametrize("soru, kw", [
    ("KULUPADI nasil oynuyor", {}), ("KULUPADI evinde ve deplasmanda nasil", {"aspects": ["home_away"]}),
    ("KULUPADI bu sezon kadrosu", {"aspects": ["probable_xi"]}), ("KULUPADI bu sezon 75 dakikadan sonra", {"minute_from": 75}),
    ("KULUPADI hangi kanattan bu sezon", {}),
])
def test_olcum_olmayan_takim_sorulari_eski_yolda(soru, kw):
    arac, _ = karar("team_analysis", v(kulupler=[7], **kw), soru, {})
    assert arac in ("team_analysis", "opponent_play")


@pytest.mark.parametrize("niyet", ["out_of_scope", "player_stats", "player_profile"])
def test_yanlis_niyette_de_takim_olcumu_bulunur(niyet):
    assert karar(niyet, v(kulupler=[7]), "KULUPADI faul sayisi", {})[0] == "team_metrics"


def test_yanlis_niyette_olcut_yoksa_takim_olcumune_gitmez():
    assert karar("out_of_scope", v(kulupler=[7]), "KULUPADI stadi kac kisilik", {}) == (None, None)


@pytest.mark.parametrize("niyet", ["predict_match", "tactical_advice", "compare_players", "find_players"])
def test_baska_is_soran_niyet_olcume_kaymaz(niyet):
    assert karar(niyet, v(kulupler=[7], filters={}), "KULUPADI sut faul", {"my_club_id": 1})[0] != "team_metrics"


@pytest.mark.parametrize("soru, arac", [
    ("OYUNCUADI kac kirmizi kart gordu", "player_cards"), ("OYUNCUADI kac farkli pozisyonda oynadi", "player_positions"),
    ("OYUNCUADI kac milyon euroya transfer oldu", "player_transfers"),
])
@pytest.mark.parametrize("niyet", ["player_stats", "player_profile", "out_of_scope", "team_analysis"])
def test_oyuncu_olcum_yonlendirme(niyet, soru, arac):
    assert karar(niyet, v([5]), soru, {}) == (arac, {"player": 5})


def test_benzer_oyuncu_niyeti_transfer_kelimesiyle_kaymaz():
    assert karar("similar_players", v([5]), "OYUNCUADI yerine transfer bedeli dusuk", {})[0] == "similar_players"


def test_kapsam_disi_niyeti_olcum_bulununca_duzelir(monkeypatch):
    import assistant.asistan as asistan

    monkeypatch.setattr(asistan, "tahminci", lambda: _Model("out_of_scope"))
    monkeypatch.setattr(asistan, "calistir", lambda *a: {"ok": True})
    monkeypatch.setattr(asistan, "cikar", lambda m: v([5], masked="OYUNCUADI kac milyon euroya transfer oldu"))
    c = asistan.sor("x")
    assert c.tool == "player_transfers" and c.intent != "out_of_scope"


def test_olcum_kelimeleri_anlasilmayan_sayilmaz():
    from assistant.asistan import kapsanmayan_kelimeler

    assert kapsanmayan_kelimeler("faul yuzdeleri kart sayisi") == []


def test_soruda_takim_varken_baglamdaki_oyuncuya_gidilmez():
    arac, p = karar("team_analysis", v(kulupler=[7]), "KULUPADI transfer bedeli ne", {"player_id": 9})
    assert not (arac == "player_transfers" and p == {"player": 9})


@pytest.mark.parametrize("soru", ["KULUPADI en cok sut atan oyuncusu kim", "KULUPADI hangi oyuncu en cok faul yapiyor",
                                  "who has the most shots at KULUPADI"])
def test_takimda_oyuncu_soran_soru_takim_toplamina_gitmez(soru):
    assert karar("team_analysis", v(kulupler=[7]), soru, {})[0] != "team_metrics"
    assert karar("player_stats", v(kulupler=[7]), soru, {})[0] != "team_metrics"


# ---------------- kör sınav 4: yönlendirme ----------------

def test_sakatlik_kelimesi_oyuncuyu_sakatlik_aracina_gonderir():
    assert karar("player_stats", v([5]), "OYUNCUADI sakatlanma riski yuzdesi kac", {}) == ("player_injuries", {"player": 5})


def test_one_geciren_gol_gol_dokumune_gider():
    assert karar("player_stats", v([5]), "OYUNCUADI one geciren gol sayisi", {}) == ("player_goals", {"player": 5})
    assert karar("player_stats", v([5]), "OYUNCUADI bu sezon attigi gollerin kaci one geciren", {}) == \
        ("player_goals", {"player": 5, "current_season": True})


def test_kadro_ici_soru_dunyadan_listeye_gitmez():
    x = v(filters={"position": "Defender"})
    arac, p = karar("find_players", x, "mevcut kadrodaki hangi stoper sol bekte oynar", {"my_club_id": 1})
    assert arac == "tactics" and p["mode"] == "lineup" and p["own"] == 1


def _sor_sahte(monkeypatch, niyet, varlik, cagri=None):
    import assistant.asistan as asistan

    monkeypatch.setattr(asistan, "tahminci", lambda: _Model(niyet))
    monkeypatch.setattr(asistan, "cikar", lambda m: varlik)
    monkeypatch.setattr(asistan, "calistir", cagri or (lambda *a: pytest.fail("araç çağrılmamalı")))
    return asistan


def test_takip_edilmeyen_ligde_liste_verilmez(monkeypatch):
    x = v(filters={"age_max": 21}, takipsiz_lig="Eredivisie", masked="eredivisie 22 yas alti kanat")
    c = _sor_sahte(monkeypatch, "find_players", x).sor("x")
    assert c.status == "untracked_league" and c.tool is None and c.entities["untracked_league"] == "Eredivisie"


def test_takipsiz_lig_ve_takip_edilen_lig_birlikteyse_liste_verilir(monkeypatch):
    x = v(filters={"competitions": ["TUR1"]}, takipsiz_lig="Eredivisie", masked="super lig ve eredivisie oyunculari")
    a = _sor_sahte(monkeypatch, "find_players", x, lambda *k: {"ok": True, "total": 0, "players": []})
    assert a.sor("x").tool == "find_players"


def test_yalniz_mevki_ve_karsilanamayan_istekte_liste_verilmez(monkeypatch):
    x = v(filters={"position": "Attack", "sub_positions": ["Centre-Forward"]}, masked="gecise yatkin santrfor bul", kalan="gecise yatkin")
    a = _sor_sahte(monkeypatch, "find_players", x)
    monkeypatch.setattr(a, "kapsanmayan_kelimeler", lambda m: ["gecise", "yatkin"])
    c = a.sor("x")
    assert c.status == "list_refused" and c.tool is None and c.entities["uncovered_words"] == ["gecise", "yatkin"]


def test_yalniz_mevki_ve_istatistik_isteginde_liste_verilmez(monkeypatch):
    x = v(filters={"position": "Midfield"}, masked="kilit pas atan orta saha")
    c = _sor_sahte(monkeypatch, "find_players", x).sor("x")
    assert c.status == "list_refused"


def test_baska_filtre_varsa_karsilanamayan_istekte_de_liste_verilir(monkeypatch):
    x = v(filters={"competitions": ["TUR2"], "age_max": 20}, masked="en cok kilit pas atan genc")
    a = _sor_sahte(monkeypatch, "find_players", x, lambda *k: {"ok": True, "total": 0, "players": []})
    assert a.sor("x").tool == "find_players"


def test_kadro_ici_soruda_niyet_taktige_duzelir(monkeypatch):
    x = v(filters={"position": "Defender"}, masked="mevcut kadrodaki hangi stoper sol bekte oynar")
    a = _sor_sahte(monkeypatch, "find_players", x, lambda *k: {"ok": True, "mode": "lineup"})
    c = a.sor("x", {"my_club_id": 1})
    assert c.tool == "tactics" and c.intent == "tactical_advice"


# ---------------- kör sınav 5: ilgisiz taktik önerisi ----------------

def _taktik_v(masked, **kw):
    return v(masked=masked, **kw)


def test_senaryo_sorusunda_kural_yoksa_siradaki_rakip_onerileri_dokulmez(monkeypatch):
    x = _taktik_v("takimin geriden cikarken pas kayiplarini engellemek icin")
    a = _sor_sahte(monkeypatch, "tactical_advice", x)
    monkeypatch.setattr(a, "kapsanmayan_kelimeler", lambda m: ["kayiplarini"])
    c = a.sor("x", {"my_club_id": 1})
    assert c.status == "no_rule" and c.tool is None


@pytest.mark.parametrize("masked, kw, baglam", [
    ("rakibe karsi kayiplarini nasil", {}, {"my_club_id": 1}),
    ("next opponent kayiplarini", {}, {"my_club_id": 1}),
    ("baski nasil kayiplarini", {"tactic_topic": "baski"}, {"my_club_id": 1}),
    ("KULUPADI kayiplarini", {"kulupler": [7]}, {"my_club_id": 1}),
    ("nasil kayiplarini", {}, {"my_club_id": 1, "club_id": 7}),     # açık sayfadaki rakip
])
def test_rakip_ya_da_konu_belliyse_oneri_verilir(monkeypatch, masked, kw, baglam):
    x = _taktik_v(masked, **kw)
    a = _sor_sahte(monkeypatch, "tactical_advice", x, lambda *k: {"ok": True, "kisa_liste": []})
    monkeypatch.setattr(a, "kapsanmayan_kelimeler", lambda m: ["kayiplarini"])
    assert a.sor("x", baglam).tool == "tactics"


def test_anlasilmayan_kelime_yoksa_siradaki_rakip_onerileri_verilir(monkeypatch):
    a = _sor_sahte(monkeypatch, "tactical_advice", _taktik_v("nasil bir taktikle cikmaliyiz"), lambda *k: {"ok": True, "kisa_liste": []})
    monkeypatch.setattr(a, "kapsanmayan_kelimeler", lambda m: [])
    assert a.sor("x", {"my_club_id": 1}).tool == "tactics"


@pytest.mark.parametrize("metin", ["gol sansi yaratan", "rank by total aerial duels won per 90 minutes"])
def test_kapsanmayan_sik_kelimeler(metin):
    from assistant.asistan import kapsanmayan_kelimeler

    assert kapsanmayan_kelimeler(metin) == []
