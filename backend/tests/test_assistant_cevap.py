from datetime import date, timedelta

import pytest

from assistant.cevap import cevapla, ek, euro, sakatlik_adi, yuzde


def c(tool, result, intent=None, status="ok", **kw):
    return {"intent": intent or tool, "confidence": 0.9, "status": status, "tool": tool, "result": result,
            "alternatives": [("player_stats", 0.05), ("player_injuries", 0.03)], "entities": kw.pop("entities", {}),
            "missing": kw.pop("missing", None)}


OYUNCU = {"id": 7, "name": "Kerem Aktürkoğlu", "age": 27, "club": "Fenerbahçe", "position": "Attack",
          "sub_position": "Left Winger", "market_value_eur": 22_000_000, "contract_until": "2029-06-30"}


@pytest.mark.parametrize("ad, tur, beklenen", [
    ("Fenerbahçe", "de", "Fenerbahçe'de"), ("Galatasaray", "de", "Galatasaray'da"), ("Ajax", "de", "Ajax'ta"),
    ("Beşiktaş", "de", "Beşiktaş'ta"), ("Salah", "in", "Salah'ın"), ("Asensio", "in", "Asensio'nun"),
    ("Mbappé", "in", "Mbappé'nin"), ("Kerem Aktürkoğlu", "in", "Kerem Aktürkoğlu'nun"),
    ("Icardi", "e", "Icardi'ye"), ("Osimhen", "e", "Osimhen'e"), ("Szymański", "e", "Szymański'ye"),
    (40, "si", "40'ı"), (50, "si", "50'si"), (25, "si", "25'i"), (100, "si", "100'ü"), (6, "si", "6'sı"),
])
def test_turkce_ekler(ad, tur, beklenen):
    assert ek(ad, tur) == beklenen


def test_bicimler():
    assert euro(22_000_000, "tr") == "22,0 mn €" and euro(22_000_000, "en") == "€22.0m"
    assert euro(750_000, "tr") == "750 bin €" and euro(None, "tr") == "—"
    assert yuzde(0.31, "tr") == "%31" and yuzde(0.31, "en") == "31%"


def test_sakatlik_adi_iki_dilli():
    i = {"injury_raw": "Hamstring injury", "body_part": "hamstring", "category": "muscle"}
    assert sakatlik_adi(i, "tr") == "Arka adale (kas)" and sakatlik_adi(i, "en") == "Hamstring (muscle)"
    assert sakatlik_adi({"injury_raw": "Achilles tendon rupture", "body_part": "achilles", "category": "tendon"},
                        "tr") == "Aşil tendonu"
    assert sakatlik_adi({"injury_raw": "Flu", "category": "illness"}, "tr") == "Hastalık"
    assert sakatlik_adi({"injury_raw": "Fitness"}, "tr") == "Fitness"     # sınıflandırılamadı → ham metin


def test_profil_cumlesi_ve_kulupsuz_oyuncu():
    r = {"ok": True, "player": OYUNCU}
    tr = cevapla(c("player_profile", r), "tr")
    assert tr["text"].startswith("Kerem Aktürkoğlu 27 yaşında, Fenerbahçe'de sol kanat olarak oynuyor.")
    assert "22,0 mn €" in tr["text"] and "2029" in tr["text"] and tr["link"] == "/oyuncular/7"

    bos = cevapla(c("player_profile", {"ok": True, "player": {**OYUNCU, "club": None}}), "tr")
    assert "şu an kulüpsüz (sol kanat)" in bos["text"] and "'da" not in bos["text"]
    assert "without a club" in cevapla(c("player_profile", {"ok": True, "player": {**OYUNCU, "club": None}}), "en")["text"]


def test_sakatlik_cevabi_son_uc_yil_ve_risk():
    yakin = (date.today() - timedelta(days=200)).isoformat()
    eski = (date.today() - timedelta(days=5 * 365)).isoformat()
    r = {"ok": True, "player": OYUNCU, "current_injury": None,
         "injury_risk": {"p_injury_365": 0.42, "percentile": 80.4},
         "injuries": [{"date_from": yakin, "injury_raw": "Hamstring injury", "body_part": "hamstring",
                       "category": "muscle", "days_out": 21, "games_missed": 4},
                      {"date_from": eski, "injury_raw": "Knee injury", "body_part": "knee", "days_out": 90,
                       "games_missed": 15}]}
    tr = cevapla(c("player_injuries", r), "tr")
    assert "son 3 yılda 1 kez sakatlandı; toplam 21 gün ve 4 maç" in tr["text"]
    assert "%42" in tr["text"] and "80. diliminde" in tr["text"]
    assert tr["items"][0]["label"].endswith("Arka adale (kas)")
    assert "Hamstring (muscle)" in cevapla(c("player_injuries", r), "en")["items"][0]["label"]


def test_karsilastirma_ve_benzer_ekleri():
    r = {"ok": True, "players": [OYUNCU, {**OYUNCU, "id": 8, "name": "Asensio"}], "same_league": True,
         "pros_cons": {"basis": "pct", "pros": [{"key": "goals"}], "cons": [{"key": "assists"}]}}
    assert cevapla(c("compare_players", r), "tr")["text"].startswith(
        "Kerem Aktürkoğlu'nun Asensio'ya göre artıları: gol. Eksileri: asist.")

    b = {"ok": True, "player": {"name": "Icardi"}, "max_value": None,
         "players": [{"player_id": 3, "name": "X", "age": 24, "club": "Y", "market_value_eur": 1e6}]}
    cv = cevapla(c("similar_players", b), "tr")
    assert cv["text"].startswith("Icardi'ye oyun profili") and cv["items"][0]["link"] == "/oyuncular/3"


def test_gol_dakikalari_yuzde_eki():
    analiz = {"summary": {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 10, "goals_against": 8},
              "formations": [], "key_players": [], "goal_timing": {
                  "bins": [[0, 15], [16, 30], [31, 45], [46, 60], [61, 75], [76, 90]],
                  "scored": [1, 1, 1, 1, 2, 4], "conceded": [2, 1, 1, 1, 1, 2]}}
    r = {"ok": True, "club": {"id": 4, "name": "Trabzonspor"}, "analysis": analiz}
    cv = cevapla(c("team_analysis", r, entities={"minute_from": 75}), "tr")
    assert "76-90+. dakikalarda 4 gol attı (toplam 10 golün %40'ı), 2 gol yedi." in cv["text"]


def test_durumlar_iki_dilde_cevap_verir():
    unclear = cevapla(c(None, None, intent="player_profile", status="unclear"), "tr")
    assert "oyuncu bilgisi ya da oyuncu istatistikleri" in unclear["text"]
    assert cevapla(c(None, None, status="need_entity", missing="two_clubs"), "en")["text"].startswith("I need two teams")
    amb = cevapla(c(None, None, status="ambiguous", entities={"problems": [
        {"reason": "ambiguous", "query": "irfancan", "candidates": [{"id": 1, "name": "İrfan Can Kahveci", "club": "FB"},
                                                                    {"id": 2, "name": "İrfan Can Eğribayat", "club": "FB"}]}]}), "tr")
    assert [x["id"] for x in amb["choices"]] == [1, 2]
    assert "Fikstür verisi" in cevapla(c("next_match", {"detail": "fixtures_not_collected"}, status="no_data"), "tr")["text"]
    assert cevapla(c("x", {}, status="tool_error"), "xx")["text"].startswith("Bir sorun oluştu")   # bilinmeyen dil → tr
