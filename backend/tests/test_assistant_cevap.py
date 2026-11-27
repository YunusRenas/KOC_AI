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



# ---------------- 8.7c: rakip oyunu ve oyuncu maç profili ----------------

def oyun(dokunus=10, lanes=(46, 30, 24), thirds=(20, 45, 35), pasorler=None, zayif=None):
    return {"ok": True, "club": {"id": 177, "name": "Bursaspor"},
            "coverage": {"stats": True, "touches": dokunus > 0},
            "based_on": {"stats": 10, "touches": dokunus, "requested": 10},
            "average_shape": {"formation": "4-2-3-1", "players": [], "notes": []} if dokunus else None,
            "zones": ({"lanes": dict(zip(("left", "center", "right"), lanes)),
                       "thirds": dict(zip(("own", "middle", "final"), thirds)), "grid": []} if dokunus else None),
            "playmakers": pasorler if pasorler is not None else [
                {"player_id": 3, "name": "Amine Boutrah", "pass_share": 8, "chances_created": 2.67},
                {"player_id": 9, "name": "Juergen Elitim", "pass_share": 14, "chances_created": 1.51},
                {"player_id": 4, "name": "Lincoln", "pass_share": 9, "chances_created": 2.57}],
            "weak_links": zayif if zayif is not None else [
                {"player_id": 5, "name": "Eyüp Akcan", "position_group": "MID", "signal": "aerial_lost", "percentile": 1},
                {"player_id": 6, "name": "Barış Gök", "position_group": "DEF", "signal": "dispossessed", "percentile": 4}]}


def ct(tool, result, topic, **kw):
    return {**c(tool, result, **kw), "params": {"topic": topic}}


def test_rakip_kanat_tr_en():
    tr = cevapla(ct("opponent_play", oyun(), "kanat"), "tr")["text"]
    assert tr == "Bursaspor son 10 maçta en çok sol kanattan oynuyor: dokunuşların %46'sı solda, %30'u ortada, %24'ü sağda."
    en = cevapla(ct("opponent_play", oyun(), "kanat"), "en")["text"]
    assert en == ("Bursaspor mostly play down the left in the last 10 matches: 46% of touches on the left, "
                  "30% in the centre, 24% on the right.")
    dengeli = cevapla(ct("opponent_play", oyun(lanes=(35, 32, 33)), "kanat"), "tr")["text"]
    assert dengeli.startswith("Bursaspor son 10 maçta kanatlara dengeli dağılıyor")


def test_rakip_blok():
    assert cevapla(ct("opponent_play", oyun(thirds=(20, 45, 35)), "blok"), "tr")["text"] == \
        "Bursaspor önde oynuyor: dokunuşların %35'i hücum üçte birinde, %20'si kendi üçte birinde."
    assert cevapla(ct("opponent_play", oyun(thirds=(40, 35, 25)), "blok"), "en")["text"] == \
        "Bursaspor sit in a deep block: 25% of touches in the final third, 40% in their own third."
    assert "orta blokta" in cevapla(ct("opponent_play", oyun(thirds=(30, 40, 30)), "blok"), "tr")["text"]


def test_rakip_oyun_kurucu_en_buyuk_pas_payi():
    tr = cevapla(ct("opponent_play", oyun(dokunus=0), "oyun_kurucu"), "tr")
    assert tr["text"] == ("Bursaspor oyununu Juergen Elitim kuruyor: pasların %14'ü, 90 dakikada 1,5 pozisyon. "
                          "Sonra: Lincoln, Amine Boutrah.")
    assert tr["link"] == "/rakip?rakip=177"
    en = cevapla(ct("opponent_play", oyun(dokunus=0), "oyun_kurucu"), "en")["text"]
    assert en.startswith("Juergen Elitim runs Bursaspor's game: 14% of passes, 1.5 chances created per 90.")


def test_rakip_oyun_kurucu_belirgin_degil():
    # en büyük pay taktik kuralının eşiğinin (%12) altında: "kuruyor" denmez (kabul 2026-11-02, Trabzonspor %7)
    dar = [{"player_id": 3, "name": "Mohamed Salah", "pass_share": 7, "chances_created": 3.7},
           {"player_id": 4, "name": "Wagner Pina", "pass_share": 6, "chances_created": 0.8}]
    tr = cevapla(ct("opponent_play", oyun(dokunus=0, pasorler=dar), "oyun_kurucu"), "tr")["text"]
    assert tr == ("Bursaspor'da belirgin bir oyun kurucu yok; pas en çok Mohamed Salah'tan geçiyor "
                  "(pasların %7'si, 90 dakikada 3,7 pozisyon). Sonra: Wagner Pina.")
    en = cevapla(ct("opponent_play", oyun(dokunus=0, pasorler=dar), "oyun_kurucu"), "en")["text"]
    assert en == ("Bursaspor have no clear playmaker; most passes go through Mohamed Salah "
                  "(7% of passes, 3.7 chances created per 90). Next: Wagner Pina.")
    # eşik dahil: %12 kuruyor sayılır
    sinir = [{"player_id": 3, "name": "Mohamed Salah", "pass_share": 12, "chances_created": 3.7}]
    assert "oyununu Mohamed Salah kuruyor" in cevapla(ct("opponent_play", oyun(dokunus=0, pasorler=sinir),
                                                         "oyun_kurucu"), "tr")["text"]


def test_oyun_ozeti_belirgin_kurucu_yoksa_yazmaz():
    dar = [{"player_id": 3, "name": "Mohamed Salah", "pass_share": 7, "chances_created": 3.7}]
    r = {"club": {"id": 177, "name": "Bursaspor"},
         "analysis": {"summary": {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 15, "goals_against": 9,
                                  "coach": None}, "formations": [], "probable_xi": None, "key_players": [],
                      "goal_timing": {"bins": [], "scored": [], "conceded": []}, "goal_types": {}},
         "unavailable": [], "play": oyun(pasorler=dar)}
    assert cevapla(c("team_analysis", r), "tr")["text"].endswith(
        "Oyun yapısı: sol kanat ağırlıklı, önde oynuyor, belirgin oyun kurucu yok.")
    assert cevapla(c("team_analysis", r), "en")["text"].endswith(
        "Playing style: left-leaning, plays high, no clear playmaker.")


def test_rakip_zayif_halka():
    assert cevapla(ct("opponent_play", oyun(), "zayif_halka"), "tr")["text"] == \
        ("Bursaspor'un zayıf halkaları: Eyüp Akcan (hava topu, yüzdelik 1), "
         "Barış Gök (topa dokunuşuna göre top kaybı, yüzdelik 4).")
    bos = cevapla(ct("opponent_play", oyun(zayif=[]), "zayif_halka"), "en")["text"]
    assert bos == "No clear weak link at Bursaspor compared with same-position players in their league."


def test_kanat_dokunus_yok_notu():
    assert cevapla(ct("opponent_play", oyun(dokunus=0), "kanat"), "tr")["text"] == \
        "Bu ligde ısı haritası verisi yok; Bursaspor için kanat ve blok bilgisi çıkarılamıyor."


def test_oyun_yapisi_hesaplanamadi():
    r = {"ok": False, "reason": "no_data", "detail": "play_failed"}
    assert cevapla(c("opponent_play", r, status="no_data"), "tr")["text"] == "Oyun yapısı şu an hesaplanamadı."


def profil(isi=True, dakika=760, recent=True):
    izgara = {"lanes": {"left": 10, "center": 35, "right": 55}, "thirds": {"own": 15, "middle": 45, "final": 40}}
    return {"ok": True, "player": {"id": 1297, "name": "Bukayo Saka"},
            "profile": {"coverage": {"stats": True, "heatmap": isi}, "competition_name": "Premier League",
                        "season_label": "2026/27", "minutes": dakika, "min_minutes": 450,
                        "groups": [{"key": "passing", "stats": [
                            {"key": "passes", "p90": 31.2, "pct": 80, "percentile": 40},
                            {"key": "chances_created", "p90": 2.1, "pct": None, "percentile": 88}]},
                            {"key": "attack", "stats": [{"key": "total_shots", "p90": 2.9, "pct": None, "percentile": 75}]}]},
            "recent": [{"date": "2026-10-26", "competition": "ENG1", "minutes": 90, "rating": 7.44, "goals": 1,
                        "assists": 0, "xg": 0.4},
                       {"date": "2026-10-19", "competition": "ENG1", "minutes": 75, "rating": 6.8, "goals": 0,
                        "assists": 1, "xg": 0.1}] if recent else [],
            "heat_summary": izgara if isi else None, "heat_window": "season" if isi else None}


def test_mac_profili_form():
    tr = cevapla(ct("player_match_profile", profil(), "form"), "tr")["text"]
    assert tr == ("Bukayo Saka'nın son 2 maçı: 26 Ekim 2026 · 90 dk · reyting 7,4 · 1 gol; "
                  "19 Ekim 2026 · 75 dk · reyting 6,8 · 1 asist.")
    assert cevapla(ct("player_match_profile", profil(recent=False), "form"), "en")["text"] == \
        "No per-match stats for Bukayo Saka."


def test_mac_profili_yuzdelik_istenen_ve_esik():
    tr = cevapla(ct("player_match_profile", profil(), "yuzdelik"), "tr", soru="oyuncuadi 90 dakikada kac pas atiyor")["text"]
    assert tr == "Bukayo Saka (Premier League, 2026/27): Pas: 90 dk'da 31,2 (liginde aynı mevkide yüzdelik 40)."
    # istenen yoksa en yüksek yüzdelikler
    genel = cevapla(ct("player_match_profile", profil(), "yuzdelik"), "en", soru="what is his percentile")["text"]
    assert genel.startswith("Bukayo Saka (Premier League, 2026/27): Chances created: 2.1 per 90 (percentile 88")
    az = cevapla(ct("player_match_profile", profil(dakika=300), "yuzdelik"), "tr", soru="liginde kacinci")["text"]
    assert az.endswith("Yüzdelik için en az 450 dakika gerekiyor (şu an 300 dk).")


def test_mac_profili_saha():
    cv = cevapla(ct("player_match_profile", profil(), "saha"), "tr")
    assert cv["text"] == "Bukayo Saka bu sezon sağ kanat ağırlıklı oynuyor (%55); dokunuşlarının %40'ı hücum üçte birinde."
    assert cv["link"] == "/oyuncular/1297"


def test_saha_isi_haritasi_yok_notu():
    assert cevapla(ct("player_match_profile", profil(isi=False), "saha"), "tr")["text"] == \
        "Bu ligde FotMob ısı haritası yayınlamıyor; Bukayo Saka için saha bölgesi çıkarılamıyor."


def test_takim_cevabina_oyun_ozeti_eklenir():
    r = {"club": {"id": 177, "name": "Bursaspor"},
         "analysis": {"summary": {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 15, "goals_against": 9,
                                  "coach": None}, "formations": [], "probable_xi": None, "key_players": [],
                      "goal_timing": {"bins": [], "scored": [], "conceded": []}, "goal_types": {}},
         "unavailable": [], "play": oyun()}
    tr = cevapla(c("team_analysis", r), "tr")["text"]
    assert tr.endswith("Oyun yapısı: sol kanat ağırlıklı, önde oynuyor, oyunu Juergen Elitim kuruyor.")
    en = cevapla(c("team_analysis", r), "en")["text"]
    assert en.endswith("Playing style: left-leaning, plays high, Juergen Elitim runs the game.")


def test_oyun_kurucu_esigi_kuralla_ayni():
    import re
    from pathlib import Path

    import yaml

    from assistant.cevap import OYUN_KURUCU_PAY

    kurallar = yaml.safe_load((Path(__file__).resolve().parents[1] / "taktik/kurallar/oyun_yapisi.yaml")
                              .read_text(encoding="utf-8"))
    kosul = next(k["kosul"] for k in kurallar if k["id"] == "oyun-kurucuyu-kapat")
    assert float(re.search(r"oyun_kurucu_pas_payi >= ([\d.]+)", kosul).group(1)) * 100 == OYUN_KURUCU_PAY


def test_ek_ayrilma():
    assert ek("Mohamed Salah", "den") == "Mohamed Salah'tan"
    assert ek("Juergen Elitim", "den") == "Juergen Elitim'den"
    assert ek("Lincoln", "den") == "Lincoln'dan"


@pytest.mark.parametrize("soru, beklenen", [
    ("oyuncuadi 90 dakikada ortalama kac sut atiyor", "Şut"),
    ("oyuncuadi orta saha olarak 90 dakikada kac pas atiyor", "Pas"),
])
def test_mac_profili_ortalama_orta_degil(soru, beklenen):
    # "ortalama" ve "orta saha" orta (cross) sayılmaz (inceleme I2)
    tr = cevapla(ct("player_match_profile", profil(), "yuzdelik"), "tr", soru=soru)["text"]
    assert f"): {beklenen}:" in tr and "Orta:" not in tr


def test_mac_profili_orta_istenirse():
    p = profil()
    p["profile"]["groups"][0]["stats"].append({"key": "crosses", "p90": 3.1, "pct": None, "percentile": 70})
    tr = cevapla(ct("player_match_profile", p, "yuzdelik"), "tr", soru="oyuncuadi 90 dakikada kac orta yapiyor")["text"]
    assert "): Orta:" in tr


def test_esikler_kurallarla_ayni():
    import re
    from pathlib import Path

    import yaml

    from assistant.cevap import BLOK_DERIN, BLOK_ONDE, KANAT_FARK

    kosullar = {k["id"]: k["kosul"] for k in yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "taktik/kurallar/oyun_yapisi.yaml").read_text(encoding="utf-8"))}

    def esik(kural, desen):
        return round(float(re.search(desen, kosullar[kural]).group(1)) * 100)

    assert esik("rakip-sol-kanat-agirlikli", r"kanat_farki >= ([\d.]+)") == KANAT_FARK
    assert -esik("rakip-sag-kanat-agirlikli", r"kanat_farki <= -([\d.]+)") == -KANAT_FARK
    assert esik("rakip-onde-oynuyor", r"blok_farki >= ([\d.]+)") == BLOK_ONDE
    assert -esik("rakip-derin-blok", r"blok_farki <= -([\d.]+)") == BLOK_DERIN


def test_mac_profili_birden_fazla_istatistik():
    # "pas ve şut": ikisi de (inceleme c); "kilit pas" ayrıca pas sayılmaz
    tr = cevapla(ct("player_match_profile", profil(), "yuzdelik"), "tr", soru="oyuncuadi 90 dakikada pas ve sut sayisi")["text"]
    assert "Pas:" in tr and "Şut:" in tr
    tr = cevapla(ct("player_match_profile", profil(), "yuzdelik"), "tr", soru="oyuncuadi 90 dakikada kac kilit pas")["text"]
    assert "Yaratılan şans:" in tr and "Pas:" not in tr



def test_istatistik_ozel_pas_sorusu_genel_pas_analizini_eklemez():
    # "hatlar arası pas": yalnız hat kıran pas; "pas" kelimesi ayrıca 6 satırlık pas analizini getirmesin
    ist = {k: {"value": 1.0, "per90": 1.0, "pct90": 50.0} for k in
           ("line_breaking_passes", "successful_passes", "successful_passes_accuracy", "long_balls_accurate",
            "chances_created", "expected_assists")}
    r = {"ok": True, "player": OYUNCU, "last_365": {"matches": 10, "minutes": 900, "goals": 1, "assists": 1},
         "current_season": {"season": "2026/2027", "minutes": 400, "stats": ist}}
    sat = cevapla(c("player_stats", r), "tr", "oyuncuadi hatlar arasi pas liginde kacinci")["items"]
    assert [x["label"] for x in sat] == ["hatlar arası (hat kıran) pas"]
    sat = cevapla(c("player_stats", r), "tr", "oyuncuadi pas analizini yap")["items"]
    assert len(sat) == 6


def _analiz(**kw):
    a = {"summary": {"matches": 10, "w": 5, "d": 2, "l": 3, "goals_for": 20, "goals_against": 12, "xg_for_avg": 1.74,
                     "xg_against_avg": 0.85, "xg_matches": 9},
         "formations": [], "probable_xi": None, "key_players": [],
         "goal_timing": {"bins": [], "scored": [], "conceded": []},
         "goal_types": {"scored": {"open_play": 15, "corner": 5}, "scored_total": 20, "scored_classified": 20,
                        "conceded": {"penalty": 2}, "conceded_total": 12, "conceded_classified": 2}}
    return {**a, **kw}


def _takim_cevabi(aspects, dil="tr", **sonuc):
    r = {"ok": True, "club": {"id": 7, "name": "Arsenal"}, "analysis": _analiz(), **sonuc}
    return cevapla({"status": "ok", "intent": "team_analysis", "tool": "team_analysis", "result": r,
                    "entities": {"aspects": aspects}, "alternatives": [], "params": {}}, dil)["text"]


def test_takim_xg_sorusu_sayiyi_soyler():
    metin = _takim_cevabi(["xg"])
    assert "maç başına xG 1,74" in metin and "rakipleri 0,85" in metin and "9 maç" in metin
    assert "xG 1.74 per match" in _takim_cevabi(["xg"], "en")


def test_gol_turu_yuzde_ve_siniflanmayan_not():
    metin = _takim_cevabi(["goal_types"])
    assert "akan oyun 15 (%75), korner 5 (%25)" in metin
    assert "12 golün yalnız 2'sinin türü biliniyor" in metin


def test_takim_kutu_sayisi():
    metin = _takim_cevabi(["box_touches"], box_touches={"ok": True, "matches": 9, "against_avg": 15.6, "own_avg": 20.1})
    assert "rakipleri maç başına 15,6 kez" in metin and "Arsenal 20,1 kez" in metin and "son 9 maç" in metin


def test_gol_yememe_cevabi():
    r = {"ok": True, "player": {"id": 1, "name": "Thibaut Courtois"},
         "seasons": [{"season": 2026, "matches": 9, "clean_sheets": 2}, {"season": 2025, "matches": 32, "clean_sheets": 13}]}
    metin = cevapla({"status": "ok", "intent": "player_stats", "tool": "player_clean_sheets", "result": r,
                     "entities": {}, "alternatives": [], "params": {}}, "tr")["text"]
    assert "2025 sezonu: 32 maçta 13" in metin and "2026 sezonu: 9 maçta 2" in metin


def test_liste_yasi_tam_sayi():
    r = {"ok": True, "total": 1, "players": [{"player_id": 1, "name": "Pedri", "age": 23.0, "club": "Barcelona",
                                              "market_value_eur": 1_000_000, "position": "Midfield"}]}
    cevap = cevapla({"status": "ok", "intent": "find_players", "tool": "find_players", "result": r,
                     "entities": {}, "alternatives": [], "params": {}}, "tr")
    assert cevap["items"][0]["detail"].startswith("23,")


def _profil_cevabi(soru, intent="player_stats", dil="tr", minutes=900, position_group="GK"):
    stat = lambda k, p: {"key": k, "p90": 1.0, "percentile": p}
    gruplar = [{"key": "goalkeeping", "stats": [stat("saves", 3), stat("goals_prevented", 36), stat("high_claims", 44), stat("sweeper_actions", 92)]},
               {"key": "passing", "stats": [stat("xa", 97), stat("long_balls", 2), stat("crosses", 1)]},
               {"key": "defending", "stats": [stat("tackles", 40), stat("recoveries", 60)]}]
    r = {"ok": True, "player": {"id": 1, "name": "Uğurcan Çakır"},
         "profile": {"coverage": {"stats": True}, "groups": gruplar, "minutes": minutes, "min_minutes": 450,
                     "position_group": position_group, "competition_name": "Süper Lig", "season_label": "2026/27"}}
    return cevapla({"status": "ok", "intent": intent, "tool": "player_match_profile", "result": r, "entities": {},
                    "alternatives": [], "params": {"topic": "yuzdelik"}}, dil, soru)["text"]


def test_zayif_nokta_en_dusukleri_gosterir_kalecide_kaleci_grubundan():
    metin = _profil_cevabi("zayif noktalari")
    assert "en zayıf olduğu alanlar" in metin
    assert "Kurtarış" in metin and "yüzdelik 3" in metin
    assert "yüzdelik 92" not in metin and "yüzdelik 97" not in metin and "Orta" not in metin


def test_zayif_nokta_saha_oyuncusunda_tum_gruplar():
    metin = _profil_cevabi("zayif yonleri", position_group="ATT")
    assert "Orta" in metin and "yüzdelik 1)" in metin


def test_dakika_yetersizse_zayif_diye_iddia_edilmez():
    metin = _profil_cevabi("zayif noktalari", minutes=69)
    assert "en zayıf olduğu alanlar" not in metin and "en az 450 dakika" in metin


def test_genel_soru_en_guclu_yonleri_gosterir():
    assert "yüzdelik 97" in _profil_cevabi("nasil")


def test_bek_takibi_savunma_istatistiklerini_gosterir():
    metin = _profil_cevabi("bek takibi nasil", position_group="ATT")
    assert "Top çalma" in metin and "yüzdelik 97" not in metin


def test_oyuncuya_karsi_taktik_sorusunda_kural_olmadigi_soylenir():
    assert _profil_cevabi("onlem", intent="tactical_advice").startswith("Oyuncuya özel plan kuralım yok")
    assert _profil_cevabi("how do we stop him", intent="tactical_advice", dil="en").startswith("I have no player-specific plan")


def test_duran_top_savunmasinda_tehdit_yoksa_bunu_soyler():
    r = {"ok": True, "mode": "opponent", "club": {"id": 5, "name": "Çorum FK"}, "kisa_liste": [], "toplam": 0,
         "calismayan": 0, "yon": "savunma"}
    tr = cevapla(c("tactics", r, intent="tactical_advice"), "tr")["text"]
    assert "Çorum FK" in tr and "korner" in tr and "özel bir savunma önerim yok" in tr
    assert "corners" in cevapla(c("tactics", r, intent="tactical_advice"), "en")["text"]
    # Kural veri yokluğundan çalışmadıysa "tehdit yok" denemez
    eksik = cevapla(c("tactics", {**r, "calismayan": 1}, intent="tactical_advice"), "tr")["text"]
    assert "özel bir savunma önerim yok" not in eksik and "1 kural" in eksik


# ---------------- dürüstlük notu ----------------

NOT_TR, NOT_EN = "Sorduğun ölçümü tam olarak veremiyorum; elimdeki en yakın veri bu.", "I can't give the exact measure you asked for"
OYUNCU_ISTAT = {"ok": True, "player": OYUNCU, "current_season": {}, "seasons": [],
                "last_365": {"matches": 10, "minutes": 900, "goals": 2, "assists": 1, "squad_without_playing": 0, "source": "fotmob"}}
BUL = {"ok": True, "total": 1, "players": [{"player_id": 1, "name": "Ali", "age": 20, "club": "X", "market_value_eur": 1000}]}


def test_anlasilmayan_kelime_varsa_genel_cevaba_not_eklenir():
    k = c("player_stats", OYUNCU_ISTAT, entities={"uncovered_words": ["maaliyeti"]})
    assert cevapla(k, "tr", "istatistikleri")["text"].startswith(NOT_TR)
    assert cevapla(k, "en", "stats")["text"].startswith(NOT_EN)


def test_tum_kelimeler_anlasildiysa_not_yok():
    assert NOT_TR not in cevapla(c("find_players", BUL, entities={"uncovered_words": []}), "tr", "santrafor bul")["text"]


def test_oyuncu_listesi_istatistige_gore_siralanamaz_notu():
    k = c("find_players", BUL, entities={"uncovered_words": []})
    t = cevapla(k, "tr", "en cok kilit pas atan genc oyuncular")["text"]
    assert "Uygulayamadığım: gol şansı yaratma" in t and NOT_TR not in t


def test_ozel_arac_cevabina_not_eklenmez():
    r = {"ok": True, "player": OYUNCU, "season": "2026", "matches": 3, "minutes": 60, "goals": 1, "assists": 0,
         "son_dakika": None, "filtered": None}
    assert NOT_TR not in cevapla(c("player_bench", r, entities={"uncovered_words": ["girdigi"]}), "tr", "yedekten")["text"]


# ---------------- ev-deplasman ve yedekten katkı ----------------

def test_yedek_cevabi():
    r = {"ok": True, "player": OYUNCU, "season": "2026/2027", "matches": 4, "minutes": 82, "goals": 1, "assists": 2,
         "son_dakika": 20, "filtered": {"matches": 2, "minutes": 25, "goals": 1, "assists": 0}}
    tr = cevapla(c("player_bench", r), "tr", "")["text"]
    assert "4 maça" in tr and "1 gol" in tr and "2 asist" in tr and "son 20 dakikada" in tr and "2 maçta" in tr
    en = cevapla(c("player_bench", r), "en", "")["text"]
    assert "off the bench" in en and "last 20 minutes" in en


def test_yedek_cevabi_mac_yoksa():
    r = {"ok": True, "player": OYUNCU, "season": "2026/2027", "matches": 0, "minutes": 0, "goals": 0, "assists": 0,
         "son_dakika": None, "filtered": None}
    assert "yedekten oyuna girdiği maç yok" in cevapla(c("player_bench", r), "tr", "")["text"]


def _takim_sonuc(ev, dep):
    return {"ok": True, "club": {"id": 1, "name": "Trabzonspor"}, "analysis": {
        "summary": {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 15, "goals_against": 9, "home": ev, "away": dep},
        "formations": [], "probable_xi": None, "key_players": [],
        "goal_timing": {"bins": [], "scored": [], "conceded": []}, "unavailable": [], "goal_types": {}}}


def test_ev_deplasman_xg_farki():
    ev = {"matches": 5, "gf_avg": 2.2, "ga_avg": 0.8, "xg_for_avg": 2.17, "xg_matches": 5}
    dep = {"matches": 5, "gf_avg": 1.2, "ga_avg": 1.0, "xg_for_avg": 1.48, "xg_matches": 5}
    k = c("team_analysis", _takim_sonuc(ev, dep), entities={"aspects": ["home_away"]})
    tr = cevapla(k, "tr", "")["text"]
    assert "Evde 5 maçta" in tr and "2,17" in tr and "deplasmanda 5 maçta" in tr and "1,48" in tr and "0,69" in tr
    assert "away" in cevapla(k, "en", "")["text"]


def test_ev_deplasman_xg_yoksa_yalniz_gol():
    ev = {"matches": 5, "gf_avg": 2.2, "ga_avg": 0.8, "xg_for_avg": None, "xg_matches": 0}
    dep = {"matches": 5, "gf_avg": 1.2, "ga_avg": 1.0, "xg_for_avg": None, "xg_matches": 0}
    tr = cevapla(c("team_analysis", _takim_sonuc(ev, dep), entities={"aspects": ["home_away"]}), "tr", "")["text"]
    assert "2,2" in tr and "xG" not in tr


# ---------------- ölçüm cevapları ----------------

def _olcum(metrics, scope=None, **ozet):
    taban = {"matches": 10, "w": 5, "d": 3, "l": 2, "goals_for": 15, "goals_against": 9, "points": 18,
             "xg_for_avg": None, "xg_against_avg": None, "xg_matches": 0, "shots_for_total": None, "shots_for_avg": None,
             "shots_against_avg": None, "shots_matches": 0, "possession_avg": None, "fouls_total": None, "fouls_avg": None,
             "fouls_against_avg": None, "foul_share": None, "foul_matches": 0, "yellow_cards": 0, "red_cards": 0,
             "comeback_wins": 0, "comeback_matches": 0}
    return {"ok": True, "club": {"id": 1, "name": "Konyaspor"}, "metrics": metrics,
            "scope": scope or {"last": 10, "season": None, "season_label": None, "venue": None},
            "totals": {**taban, **ozet}, "rank": None}


def _olcum_metni(r, dil="tr", soru="", **kw):
    return cevapla(c("team_metrics", r, intent="team_analysis", **kw), dil, soru)["text"]


def test_olcum_kayit_ve_son_maclar():
    t = _olcum_metni(_olcum(["record"]))
    assert "Konyaspor son 10 maçta" in t and "5 galibiyet, 3 beraberlik, 2 mağlubiyet" in t and "15 attı, 9 yedi" in t


def test_olcum_gecen_sezon_ve_sira():
    r = _olcum(["record", "rank"], {"last": None, "season": 2025, "season_label": "2025/26", "competition": "Süper Lig", "venue": None})
    r["rank"] = {"rank": 11, "teams": 18, "points": 40, "played": 34}
    t = _olcum_metni(r)
    assert "2025/26" in t and "11. sırada" in t and "18 takım" in t and "40 puan" in t and "hesapladım" in t
    assert "11th" in _olcum_metni(r, "en")


def test_olcum_sut_ev_son_mac():
    r = _olcum(["shots"], {"last": 5, "season": None, "season_label": None, "venue": "home"},
               matches=5, shots_for_total=60, shots_for_avg=12.0, shots_against_avg=9.0, shots_matches=5)
    t = _olcum_metni(r)
    assert "evindeki son 5 maçta" in t and "Maç başına 12,0 şut" in t and "toplam 60" in t and "rakipleri 9,0" in t


def test_olcum_sut_verisi_yoksa_soyler():
    assert "Şut verisi yok" in _olcum_metni(_olcum(["shots"]))


def test_olcum_faul_payi():
    t = _olcum_metni(_olcum(["fouls"], fouls_total=120, fouls_avg=12.0, fouls_against_avg=14.0, foul_share=46, foul_matches=10))
    assert "Maç başına 12,0 faul" in t and "rakipleri 14,0" in t and "%46'sı" in t


def test_olcum_faul_verisi_az_macta_ise_soyler():
    t = _olcum_metni(_olcum(["fouls"], fouls_total=24, fouls_avg=12.0, fouls_against_avg=14.0, foul_share=46, foul_matches=2))
    assert "2 maç" in t


def test_olcum_geriden_gelme():
    t = _olcum_metni(_olcum(["comebacks"], comeback_wins=2, comeback_matches=9))
    assert "Geriye düşüp kazandığı maç: 2" in t and "9 maç" in t


def test_olcum_geriden_gelme_verisi_yok():
    assert "gol sırası" in _olcum_metni(_olcum(["comebacks"], comeback_matches=0))


def test_olcum_kart_ve_xg():
    t = _olcum_metni(_olcum(["cards", "xg"], yellow_cards=20, red_cards=1, xg_for_avg=1.5, xg_against_avg=1.1, xg_matches=8))
    assert "20 sarı, 1 kırmızı" in t and "1,50" in t and "8 maç" in t


def test_olcum_ev_deplasman_ayrimi():
    r = _olcum(["xg"], {"last": 10, "season": None, "season_label": None, "venue": "both"})
    r["home"] = {**r["totals"], "matches": 5, "xg_for_avg": 2.17, "xg_against_avg": 1.0, "xg_matches": 5}
    r["away"] = {**r["totals"], "matches": 5, "xg_for_avg": 1.48, "xg_against_avg": 1.2, "xg_matches": 5}
    t = _olcum_metni(r)
    assert "Evde" in t and "Deplasmanda" in t and "2,17" in t and "1,48" in t and "0,69" in t


def test_olcum_cevabinda_olculmeyen_baski_icin_not():
    assert _olcum_metni(_olcum(["shots"]), soru="kac sut cekti ve baskili oynadi").startswith(NOT_TR)
    assert not _olcum_metni(_olcum(["shots"]), soru="kac sut cekti").startswith(NOT_TR)


def test_oyuncu_kart_cevabi():
    r = {"ok": True, "player": OYUNCU, "red": 2, "yellow": 9, "matches": 64, "since": "2025-10-21", "until": "2026-10-18"}
    t = cevapla(c("player_cards", r), "tr", "")["text"]
    assert "2 kırmızı" in t and "9 sarı" in t and "64 maç" in t and "2025" in t
    assert "2 red" in cevapla(c("player_cards", r), "en", "")["text"]


def test_oyuncu_kart_verisi_yok():
    r = {"ok": True, "player": OYUNCU, "red": 0, "yellow": 0, "matches": 0, "since": None, "until": None}
    assert "kart verisi yok" in cevapla(c("player_cards", r), "tr", "")["text"]


def test_oyuncu_mevki_cevabi():
    r = {"ok": True, "player": OYUNCU, "positions": [{"label": "Attacking Midfielder", "matches": 21}, {"label": "Right Winger", "matches": 7}]}
    k = cevapla(c("player_positions", r), "tr", "gecen sene kac farkli pozisyonda")
    assert "2 farklı mevkide" in k["text"] and "sezona göre ayıramıyorum" in k["text"]
    assert {"label": "on numara", "detail": "21 maç"} in k["items"] and {"label": "sağ kanat", "detail": "7 maç"} in k["items"]
    assert "Attacking Midfielder" in str(cevapla(c("player_positions", r), "en", "")["items"])


def test_oyuncu_mevki_verisi_yok():
    r = {"ok": True, "player": OYUNCU, "positions": []}
    assert "mevki verisi yok" in cevapla(c("player_positions", r), "tr", "")["text"]


def test_transfer_cevabi_son_bedelli_ve_gecmis():
    r = {"ok": True, "player": OYUNCU, "transfers": [
        {"date": "2025-06-30", "from": "Galatasaray", "to": "Napoli", "fee_eur": 0},
        {"date": "2020-09-01", "from": "Lille", "to": "Napoli", "fee_eur": 78_900_000},
        {"date": "2019-08-01", "from": "Charleroi", "to": "Lille", "fee_eur": None}]}
    k = cevapla(c("player_transfers", r), "tr", "")
    assert "Lille" in k["text"] and "78,9 mn €" in k["text"] and "2020" in k["text"] and "kayıt" in k["text"]
    assert any("bedel yok" in s["detail"] for s in k["items"]) and any("bilinmiyor" in s["detail"] for s in k["items"])


def test_transfer_hic_bedelli_yoksa_uydurmaz():
    r = {"ok": True, "player": OYUNCU, "transfers": [{"date": "2025-06-30", "from": "A", "to": "B", "fee_eur": 0}]}
    assert "bedelli transfer kaydı yok" in cevapla(c("player_transfers", r), "tr", "")["text"]


def test_transfer_kaydi_yok():
    assert "transfer kaydı yok" in cevapla(c("player_transfers", {"ok": True, "player": OYUNCU, "transfers": []}), "tr", "")["text"]


# ---------------- not: sayı istendi ama genel özete düştü ----------------

def _takim_genel():
    return _takim_sonuc({"matches": 5}, {"matches": 5})


@pytest.mark.parametrize("soru", ["kac orta yapti", "yuzde kac isabet", "how many crosses"])
def test_sayi_isteyen_soru_genel_takim_ozetine_dustuyse_not(soru):
    assert cevapla(c("team_analysis", _takim_genel(), entities={"aspects": []}), "tr", soru)["text"].startswith(NOT_TR)


@pytest.mark.parametrize("soru", ["nasil oynuyor", "kac gol atti", "son maclarda kac mac kazandi"])
def test_genel_ozetin_cevapladigi_takim_sorusuna_not_yok(soru):
    assert NOT_TR not in cevapla(c("team_analysis", _takim_genel(), entities={"aspects": []}), "tr", soru)["text"]


def test_konu_cevaplandiysa_takim_sorusuna_not_yok():
    r = _takim_sonuc({"matches": 5}, {"matches": 5})
    r["analysis"]["summary"]["xg_for_avg"] = None
    assert NOT_TR not in cevapla(c("team_analysis", r, entities={"aspects": ["xg"]}), "tr", "xg kac")["text"]


def test_sayi_isteyen_soru_genel_oyuncu_ozetine_dustuyse_not():
    assert cevapla(c("player_stats", OYUNCU_ISTAT, entities={}), "tr", "kac korner kullandi")["text"].startswith(NOT_TR)


@pytest.mark.parametrize("soru", ["kac gol atti", "kac maca cikti", "istatistikleri", "kac sut atiyor"])
def test_genel_oyuncu_ozetinin_cevapladigi_soruya_not_yok(soru):
    assert NOT_TR not in cevapla(c("player_stats", OYUNCU_ISTAT, entities={}), "tr", soru)["text"]


def test_takimda_oyuncu_soran_soruya_genel_ozette_not():
    k = c("team_analysis", _takim_genel(), entities={"aspects": []})
    assert cevapla(k, "tr", "en cok sut atan oyuncusu kim")["text"].startswith(NOT_TR)
    assert NOT_TR not in cevapla(k, "tr", "takimin hocasi kim")["text"]


# ---------------- kör sınav 4: dürüst liste ----------------

def _bul_k(params, kelime=(), soru="", dil="tr"):
    k = c("find_players", BUL, entities={"uncovered_words": list(kelime)})
    k["params"] = params
    return cevapla(k, dil, soru)["text"]


def test_liste_uygulanan_filtreleri_soyler():
    t = _bul_k({"competitions": ["TUR2"], "age_max": 20, "max_value": 5_000_000, "position": "Attack",
                "sub_positions": ["Left Winger", "Right Winger"], "regions": ["balkans"]})
    assert "Uyguladığım filtreler:" in t and "TFF 1. Lig" in t and "20 yaş ve altı" in t and "5,0 mn €" in t
    assert "sol kanat" in t and "sağ kanat" in t and "Balkan" in t and "Uygulayamadığım" not in t


def test_liste_uygulanamayan_istegi_soyler():
    t = _bul_k({"position": "Attack"}, ["maaliyeti", "dusuk"], "kilit pas atan")
    assert "Uygulayamadığım: gol şansı yaratma, maaliyeti, dusuk" in t


def test_liste_ingilizce_filtreler():
    t = _bul_k({"age_max": 20, "competitions": ["TUR1"]}, ["xyz"], "", "en")
    assert "Filters applied:" in t and "aged 20 or under" in t and "Not applied: xyz" in t


def test_filtre_yoksa_uygulanan_satiri_yazilmaz():
    assert "Uyguladığım" not in _bul_k({})


def test_takip_edilmeyen_lig_cevabi():
    k = {"status": "untracked_league", "intent": "find_players", "confidence": 0.9, "alternatives": [],
         "entities": {"untracked_league": "Eredivisie"}, "tool": None, "result": None}
    t = cevapla(k, "tr", "")["text"]
    assert "Eredivisie takip ettiğimiz ligler arasında değil" in t and "liste" in t and "Süper Lig" in t
    assert "Eredivisie isn't" in cevapla(k, "en", "")["text"]


def test_liste_reddi_cevabi_nedenini_ve_cikisi_soyler():
    k = {"status": "list_refused", "intent": "find_players", "confidence": 0.9, "alternatives": [], "tool": None, "result": None,
         "entities": {"uncovered_words": ["gecise"], "filters": {"position": "Attack"}}}
    t = cevapla(k, "tr", "en cok kilit pas atan")["text"]
    assert "gol şansı yaratma" in t and "gecise" in t and "lig, yaş ya da bütçe" in t
    assert "league, age or budget" in cevapla(k, "en", "")["text"]


# ---------------- kör sınav 4: karşılaştırmada istenen sayı ----------------

def _kiyas():
    ist = lambda d: {"season": {"stats": {"recoveries": {"per90": d, "pct90": 80}}}}
    return {"ok": True, "same_league": True, "pros_cons": {"pros": [], "cons": [], "basis": "percentile"},
            "players": [{"id": 1, "name": "Rice", **ist(6.5)}, {"id": 2, "name": "Guendouzi", **ist(5.2)}]}


def test_karsilastirma_sorulan_istatistigi_gosterir():
    k = cevapla(c("compare_players", _kiyas(), entities={"uncovered_words": []}), "tr", "top kazanma sayilarini kiyasla")
    assert {"label": "top kazanma", "detail": "Rice 6,50, Guendouzi 5,20 / 90 dk"} in k["items"] and NOT_TR not in k["text"]


def test_karsilastirma_sorulan_istatistik_yoksa_not():
    r = _kiyas()
    r["players"][1]["season"] = None
    assert cevapla(c("compare_players", r, entities={"uncovered_words": []}), "tr", "top kazanma kiyasla")["text"].startswith(NOT_TR)


def test_olculemeyen_nitelik_varsa_not():
    k = c("compare_players", _kiyas(), entities={"uncovered_words": []})
    assert cevapla(k, "tr", "3 bolgede top kazanma kiyasla")["text"].startswith(NOT_TR)
    assert cevapla(c("player_stats", OYUNCU_ISTAT, entities={}), "tr", "baski altinda pas istatistikleri")["text"].startswith(NOT_TR)


def test_uzun_top_istatistigi_taninir():
    from assistant.cevap import ISTENEN_STAT, istenenler

    assert ["long_balls_accurate"] in istenenler("uzun degajlari", ISTENEN_STAT)
    assert ["long_balls_accurate"] in istenenler("long balls", ISTENEN_STAT)


# ---------------- kör sınav 4: sakatlıkta türe özel istek ----------------

SAKAT = {"ok": True, "player": OYUNCU, "injuries": [], "current_injury": None, "injury_risk": None}


@pytest.mark.parametrize("soru", ["yogun fikstur sakatlanma riski", "kacinci dakikadan sonra fiziksel dusus", "tekrarlama riski"])
def test_sakatlik_ozel_istegine_not(soru):
    assert cevapla(c("player_injuries", SAKAT, entities={}), "tr", soru)["text"].startswith(NOT_TR)


def test_sakatlik_genel_sorusuna_not_yok():
    assert NOT_TR not in cevapla(c("player_injuries", SAKAT, entities={}), "tr", "sakatlik riski ne")["text"]


def test_gol_dokumu_bu_sezon_diye_yazar():
    s = {"goals": 4, "non_penalty": 3, "penalty": 1, "first_team_goal": 1, "second_team_goal": 1, "score_changing": 2,
         "equalizers": 1, "go_ahead": 1, "winners": 1, "unordered": 0}
    r = {"ok": True, "player": OYUNCU, "since": "2026-08-01", "summary": s, "goals": [], "matches": 4, "current_season": True}
    t = cevapla(c("player_goals", r), "tr", "")["text"]
    # Maç olayları yalnız ligde: kupa ve milli maç golleri bu sayıya dahil değil, "bu sezon" tek başına yanıltır
    assert "bu sezon ligde 4 gol" in t and "1 öne geçiren" in t
    assert "in the league this season" in cevapla(c("player_goals", r), "en", "")["text"]


def test_liste_takipsiz_ligi_uygulanamayan_sayar():
    k = c("find_players", BUL, entities={"uncovered_words": [], "untracked_league": "Eredivisie"})
    k["params"] = {"competitions": ["TUR1"]}
    assert "Uygulayamadığım: Eredivisie" in cevapla(k, "tr", "")["text"]


# ---------------- kör sınav 5 ----------------

def test_kural_yok_cevabi_cikis_yolu_verir():
    k = {"status": "no_rule", "intent": "tactical_advice", "confidence": 0.9, "alternatives": [], "tool": None, "result": None, "entities": {}}
    t = cevapla(k, "tr", "")["text"]
    assert "bu senaryoya özel kuralım yok" in t and "Rakip takımı" in t
    assert "no rule for this scenario" in cevapla(k, "en", "")["text"]


@pytest.mark.parametrize("soru, parametre, beklenen", [
    ("bonservisi elinde genc sol kanat", {"position": "Attack"}, "sözleşme durumu"),
    ("sozlesmesi bitmeyen stoper", {"position": "Defender", "age_max": 21}, "sözleşme durumu"),
    ("bonservis maaliyeti dusuk santrfor", {"position": "Attack", "age_max": 21}, "fiyat"),
    ("ucuz stoper", {"position": "Defender", "age_max": 21}, "fiyat"),
])
def test_karsilanmayan_sozlesme_ve_fiyat_yazilir(soru, parametre, beklenen):
    assert beklenen in _bul_k(parametre, soru=soru).split("Uygulayamadığım:")[1].split(".")[0]


@pytest.mark.parametrize("soru, parametre", [
    ("bonservisi elinde sol kanat", {"contract_until_max": "2027-06-30"}), ("5 milyon altinda ucuz stoper", {"max_value": 5_000_000}),
])
def test_karsilanan_sozlesme_ve_fiyat_uygulanamayan_degil(soru, parametre):
    assert "Uygulayamadığım" not in _bul_k(parametre, soru=soru)


@pytest.mark.parametrize("soru, anahtar", [
    ("en cok gol sansi yaratan", "chances_created"), ("xga kiyasla", "expected_assists"), ("beklenen asist", "expected_assists"),
    ("rakip ceza sahasinda topla bulusma", "touches_opp_box"), ("touches in the box", "touches_opp_box"),
])
def test_yeni_istatistik_kaliplari(soru, anahtar):
    from assistant.cevap import ISTENEN_STAT, istenenler

    assert any(anahtar in grup for grup in istenenler(soru, ISTENEN_STAT))


def test_aerial_duels_tek_istatistik():
    from assistant.cevap import ISTENEN_STAT, istenenler

    assert istenenler("aerial duels won", ISTENEN_STAT) == [["aerials_won_percent"]]


def test_karsilastirma_xa_ve_kutu_dokunusu():
    ist = lambda x, b: {"season": {"stats": {"expected_assists": {"per90": x}, "touches_opp_box": {"per90": b}}}}
    r = {"ok": True, "same_league": True, "pros_cons": {"pros": [], "cons": [], "basis": "percentile"},
         "players": [{"id": 1, "name": "Kerem", **ist(0.37, 5.74)}, {"id": 2, "name": "Barış", **ist(0.20, 6.49)}]}
    k = cevapla(c("compare_players", r, entities={"uncovered_words": []}), "tr", "90 dakika basina xga ve rakip ceza sahasinda topla bulusma kiyasla")
    assert {"label": "beklenen asist (xA)", "detail": "Kerem 0,37, Barış 0,20 / 90 dk"} in k["items"]
    assert {"label": "rakip ceza sahasında topla buluşma", "detail": "Kerem 5,74, Barış 6,49 / 90 dk"} in k["items"]


def test_gol_dokumunde_tanimsiz_istege_not():
    s = {"goals": 4, "non_penalty": 3, "penalty": 1, "first_team_goal": 1, "second_team_goal": 1, "score_changing": 2,
         "equalizers": 1, "go_ahead": 1, "winners": 1, "unordered": 0}
    r = {"ok": True, "player": OYUNCU, "since": "2026-08-01", "summary": s, "goals": [], "matches": 4, "current_season": True}
    assert cevapla(c("player_goals", r, entities={"uncovered_words": ["kilitleyen"]}), "tr", "")["text"].startswith(NOT_TR)
    assert NOT_TR not in cevapla(c("player_goals", r, entities={"uncovered_words": []}), "tr", "")["text"]


def test_kart_yoksa_konular_metinde_yazar():
    r = {"ok": True, "mode": "card", "kart": None, "oneriler_kart": ["4-1-4-1: ön libero", "4-1-4-1: pres"]}
    k = cevapla(c("tactics", r, intent="tactical_advice"), "tr", "")
    assert "4-1-4-1: ön libero" in k["text"] and "4-1-4-1: pres" in k["text"] and not k["text"].endswith(":")


def test_dizilis_icin_hic_kart_yoksa_liste_vaat_edilmez():
    r = {"ok": True, "mode": "card", "kart": None, "oneriler_kart": []}
    t = cevapla(c("tactics", r, intent="tactical_advice"), "tr", "")["text"]
    assert "şunlar var" not in t and "kartım yok" in t
    assert not cevapla(c("tactics", r, intent="tactical_advice"), "en", "")["text"].endswith(":")


def test_izleme_listesinde_veride_olmayan_oyuncu():
    r = {"ok": True, "players": [
        {**OYUNCU, "missing": False, "alerts": []},
        {"id": 99, "missing": True, "name": None, "market_value_eur": None, "alerts": []},
    ]}
    tr = cevapla(c("watchlist", r), "tr")
    assert tr["items"][0]["link"] == "/oyuncular/7"
    assert tr["items"][1] == {"label": "Bu oyuncu artık veride yok", "detail": None}
    en = cevapla(c("watchlist", r), "en")
    assert en["items"][1]["label"] == "This player is no longer in the data" and "link" not in en["items"][1]
