from datetime import date, timedelta

import pytest

from assistant.cevap import _say, cevapla, ek, euro, sakatlik_adi, yuzde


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
    # Transfermarkt bölgesiz kayıtları "general" + "unknown" olarak gelir (arayüzdeki injuryName ile aynı)
    assert sakatlik_adi({"injury_raw": "unknown injury", "body_part": "general", "category": "unknown"},
                        "tr") == "Bilinmeyen sakatlık"
    assert sakatlik_adi({"injury_raw": "Neck injury", "body_part": "general", "category": "unknown"},
                        "tr") == "Neck injury"
    assert sakatlik_adi({"injury_raw": "Knee injury", "body_part": "knee", "category": "unknown"}, "tr") == "Diz"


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


def test_sakatlik_cevabi_son_uc_yilda_yoksa_eskileri_belirtir():
    eski = (date.today() - timedelta(days=5 * 365)).isoformat()
    r = {"ok": True, "player": OYUNCU, "current_injury": None, "injury_risk": None,
         "injuries": [{"date_from": eski, "injury_raw": "Knee injury", "body_part": "knee", "days_out": 90,
                       "games_missed": 15}]}
    tr = cevapla(c("player_injuries", r), "tr")["text"]
    assert tr == "Kerem Aktürkoğlu son 3 yılda sakatlanmadı; daha eski sakatlıkları aşağıda."
    en = cevapla(c("player_injuries", r), "en")["text"]
    assert en == "Kerem Aktürkoğlu has had no injuries in the last 3 years; older ones are listed below."
    hic = cevapla(c("player_injuries", {**r, "injuries": []}), "tr")["text"]
    assert hic == "Kerem Aktürkoğlu için kayıtlı sakatlık yok."


def test_bulunamayan_ad_cevapta_anilir():
    c = {"status": "need_entity", "intent": "player_injuries", "missing": "player", "confidence": 0.7,
         "alternatives": [], "entities": {"unknown_words": ["icardi"]}}
    assert cevapla(c, "tr")["text"].startswith("\"Icardi\" adında bir oyuncu bulamadım")
    assert cevapla(c, "en")["text"].startswith("I couldn't find a player called \"Icardi\"")
    # Bilinmeyen kelime yoksa eski soru
    assert cevapla({**c, "entities": {}}, "tr")["text"] == "Hangi oyuncuyu kastettiğini anlayamadım; adını yazar mısın?"


def test_ingilizce_tekil_cogul():
    assert _say(1, "game") == "1 game" and _say(3, "game") == "3 games" and _say(0, "goal") == "0 goals"
    assert _say(2, "penalty", "penalties") == "2 penalties" and _say(None, "game") == "? games"
    r = {"ok": True, "player": OYUNCU, "current_injury": None, "injury_risk": None,
         "injuries": [{"date_from": date.today().isoformat(), "injury_raw": "Knee injury", "body_part": "knee",
                       "category": "unknown", "days_out": 1, "games_missed": 1}]}
    en = cevapla(c("player_injuries", r), "en")
    assert "1 injury in the last 3 years, missing 1 day and 1 game." in en["text"]
    assert en["items"][0]["detail"] == "1 day, 1 game"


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


def test_taktik_cevabi():
    oneri = lambda i, durum="onayli": {"id": f"k{i}", "baslik": f"Başlık {i}", "oneri": f"Öneri {i}.",       # noqa: E731
                                       "neden": f"Gerekçe {i}.", "guven": {"seviye": "orta", "metin": "8 gole dayanıyor, orta güven"},
                                       "durum": durum, "kategori": "duran_top"}
    r = {"ok": True, "mode": "opponent", "club": {"id": 5, "name": "Beşiktaş"}, "kisa_liste": [oneri(1), oneri(2, "taslak"), oneri(3)],
         "toplam": 3, "calismayan": 2}
    cv = cevapla(c("tactics", r, intent="tactical_advice"), "tr")
    assert cv["text"].startswith("Beşiktaş'a karşı öne çıkan 3 öneri") and cv["link"] == "/rakip?rakip=5#taktik"
    assert [i["label"] for i in cv["items"]] == ["Başlık 1", "Başlık 2 (taslak)", "Başlık 3"]
    assert cv["items"][0]["detail"] == "Öneri 1. Neden: Gerekçe 1. (8 gole dayanıyor, orta güven)"
    en = cevapla(c("tactics", r, intent="tactical_advice"), "en")
    assert en["text"].startswith("3 key recommendations against Beşiktaş") and en["items"][1]["label"] == "Başlık 2 (draft)"
    bos = cevapla(c("tactics", {**r, "kisa_liste": [], "toplam": 0}, intent="tactical_advice"), "tr")
    assert "Belirgin bir örüntü bulamadım" in bos["text"] and "2 kural" in bos["text"]
    yok = cevapla(c("tactics", {**r, "kisa_liste": [], "neden": "mac_verisi_yok"}, intent="tactical_advice"), "tr")
    assert "maç verisi yok" in yok["text"]


def test_dizilis_cevabi():
    yuva = lambda kod, ad, zayif=False: {"kod": kod, "pozisyon": "Right-Back", "oyuncu": {"name": ad} if ad else None,   # noqa: E731
                                          "zayif": zayif, "uyum": 0.3 if zayif else 0.8}
    r = {"ok": True, "mode": "lineup", "club": {"id": 1, "name": "Fenerbahçe"}, "rakip": None,
         "oneriler": [{"dizilis": "4-2-3-1", "puan": 0.77, "yuvalar": [yuva("SĞB", "Semedo"), yuva("SF", None, True)]},
                      {"dizilis": "4-3-3", "puan": 0.75, "yuvalar": []}],
         "mevcut": {"dizilis": "4-2-3-1", "puan": 0.77}, "not": {"tr": "Not.", "en": "Note."}}
    cv = cevapla(c("tactics", r, intent="tactical_advice"), "tr")
    assert cv["text"].startswith("Kadrona en uygun diziliş 4-2-3-1") and "zayıf yuva: SF (oyuncu yok)" in cv["text"]
    assert cv["text"].endswith("Not.") and cv["items"][0]["label"] == "4-2-3-1"


def test_kart_cevabi():
    kart = {"id": "x", "dizilis": ["4-2-3-1"], "konu": "stoper", "metin": {"tr": "Biri öne çıkar.", "en": "One steps out."},
            "durum": "taslak"}
    r = {"ok": True, "mode": "card", "kart": kart, "oneriler_kart": []}
    assert cevapla(c("tactics", r, intent="tactical_advice"), "en")["text"] == "One steps out. (draft)"
    yok = cevapla(c("tactics", {"ok": True, "mode": "card", "kart": None, "oneriler_kart": ["4-2-3-1: pres", "4-2-3-1: stoper"]},
                    intent="tactical_advice"), "tr")
    assert yok["text"].startswith("Bu konuda bilgi kartım yok") and yok["suggestions"] == ["4-2-3-1: pres", "4-2-3-1: stoper"]


def test_taktik_ayni_takim_ve_kendi_takim_yok():
    assert cevapla(c("tactics", {"ok": False, "reason": "same_team"}, status="same_team"), "tr")["text"] == \
        "Kendi takımına karşı öneri veremem."
    assert "kendi takımını seç" in cevapla(c(None, None, status="need_entity", missing="own_team"), "tr")["text"]


def test_dizilis_cevabi_ingilizce_yuva_kodu():
    yuva = {"kod": "SF", "kod_en": "CF", "pozisyon": "Centre-Forward", "oyuncu": None, "zayif": True, "uyum": 0.3}
    r = {"ok": True, "mode": "lineup", "club": {"id": 1, "name": "Fenerbahçe"}, "rakip": None,
         "oneriler": [{"dizilis": "4-2-3-1", "puan": 0.77, "yuvalar": [yuva]}], "mevcut": None,
         "not": {"tr": "Not.", "en": "Note."}}
    assert "Weak slot in 4-2-3-1: CF (no player)" in cevapla(c("tactics", r, intent="tactical_advice"), "en")["text"]
    assert "SF (oyuncu yok)" in cevapla(c("tactics", r, intent="tactical_advice"), "tr")["text"]


def test_istatistik_cevabi_bu_sezonun_gol_ve_asistini_soyler():
    r = {"ok": True, "player": OYUNCU,
         "last_365": {"matches": 44, "minutes": 3563, "goals": 31, "assists": 11},
         "current_season": {"season": "2026/2027", "minutes": 406,
                            "stats": {"goals": {"value": 6.0, "per90": 1.33, "pct90": 92.9},
                                      "assists": {"value": 3.0, "per90": 0.67, "pct90": 100.0}}}}

    tr = cevapla(c("player_stats", r), "tr", "bu sezon kac golu var")
    en = cevapla(c("player_stats", r), "en", "how many goals this season")

    assert "Bu sezon (2026/2027) 406 dakikada 6 gol, 3 asist." in tr["text"]
    assert "This season (2026/2027): 6 goals and 3 assists in 406 minutes." in en["text"]


def test_istatistik_cevabi_sezon_golu_yoksa_sadece_dakika():
    r = {"ok": True, "player": OYUNCU,
         "last_365": {"matches": 10, "minutes": 800, "goals": 1, "assists": 0},
         "current_season": {"season": "2026/2027", "minutes": 120, "stats": {}}}

    assert "Bu sezon (2026/2027) 120 dakika." in cevapla(c("player_stats", r), "tr", "istatistikleri")["text"]


def test_sakatlik_olasiligi_yuzde_99_ustunu_kesinmis_gibi_gostermez():
    r = {"ok": True, "player": OYUNCU, "current_injury": None,
         "injury_risk": {"p_injury_365": 0.995, "percentile": 99.9}, "injuries": []}

    assert "%99+" in cevapla(c("player_injuries", r), "tr")["text"]
    assert "99%+" in cevapla(c("player_injuries", r), "en")["text"]
