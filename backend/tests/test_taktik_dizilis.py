import pytest

from taktik.dizilis import KOD_EN, kaliplar, oner, pozisyon_uyumu, yerlestir


# FotMob sezon istatistik anahtarları (core.player_season_stats.stats)
STAT_ANAHTARLARI = {
    "aerials_won", "aerials_won_percent", "assists", "big_chance_created_team_title", "blocked_shots", "chances_created",
    "clean_sheet_team_title", "clearances", "crosses_succeeeded", "crosses_succeeeded_accuracy", "defensive_actions",
    "dispossessed", "dribbled_past", "dribbles_succeeded", "duel_won", "duel_won_percent", "error_led_to_goal",
    "expected_assists", "expected_goals", "expected_goals_on_target", "fouls", "fouls_won", "goals", "goals_conceded",
    "goals_prevented", "headed_shots", "interceptions", "keeper_high_claim", "keeper_sweeper", "line_breaking_passes",
    "long_ball_succeeeded_accuracy", "long_balls_accurate", "matchstats.headers.tackles", "non_penalty_xg",
    "poss_won_att_3rd_team_title", "rating", "recoveries", "save_percentage", "saves", "shots", "ShotsOnTarget",
    "successful_passes", "successful_passes_accuracy", "touches", "touches_opp_box",
}

SUB = {"Goalkeeper": "Goalkeeper", "Centre-Back": "Defender", "Right-Back": "Defender", "Left-Back": "Defender",
       "Defensive Midfield": "Midfield", "Central Midfield": "Midfield", "Attacking Midfield": "Midfield",
       "Right Midfield": "Midfield", "Left Midfield": "Midfield", "Right Winger": "Attack", "Left Winger": "Attack",
       "Centre-Forward": "Attack", "Second Striker": "Attack"}


def aday(pid, sub, reyting=None, deger=1_000_000, **pct):
    stats = {k: {"pct90": v, "pct": v, "per90": 1.0, "value": 1.0} for k, v in pct.items()}
    if reyting is not None:
        stats["rating"] = {"pct90": reyting, "pct": reyting, "per90": 7.0, "value": 7.0}
    return {"player_id": pid, "name": f"O{pid}", "position": SUB.get(sub), "sub_position": sub,
            "market_value_eur": deger, "stats": stats}


def kadro_442(reyting=60):
    yerler = ["Goalkeeper", "Right-Back", "Centre-Back", "Centre-Back", "Left-Back", "Right Midfield",
              "Central Midfield", "Central Midfield", "Left Midfield", "Centre-Forward", "Centre-Forward"]
    return [aday(i + 1, s, reyting) for i, s in enumerate(yerler)]


def test_pozisyon_uyumu():
    assert pozisyon_uyumu(aday(1, "Right-Back"), "Right-Back") == 1.0
    assert pozisyon_uyumu(aday(1, "Right-Back"), "Right Midfield") == 0.6
    assert pozisyon_uyumu(aday(1, "Centre-Forward"), "Centre-Back") == 0.2
    assert pozisyon_uyumu({**aday(1, None), "position": "Defender"}, "Left-Back") == 0.6     # alt pozisyon bilinmiyor
    assert pozisyon_uyumu(aday(1, "Goalkeeper"), "Centre-Forward") == 0.0
    assert pozisyon_uyumu(aday(1, "Centre-Back"), "Goalkeeper") == 0.0


def test_kaliplar_gecerli():
    k = kaliplar()
    assert set(k) == {"4-4-2", "4-2-3-1", "4-3-3", "4-1-4-1", "3-5-2", "3-4-3", "5-3-2"}
    for ad, yuvalar in k.items():
        assert len(yuvalar) == 11, ad
        assert sum(y["pozisyon"] == "Goalkeeper" for y in yuvalar) == 1, ad
        assert len({y["kod"] for y in yuvalar}) == 11, ad
        assert all(isinstance(y["kod"], str) for y in yuvalar), ad          # YAML: ON → True olmasın
        for y in yuvalar:
            assert y["pozisyon"] in SUB and set(y["ozellikler"]) <= STAT_ANAHTARLARI, (ad, y)
            assert 0 <= y["x"] <= 1 and 0 <= y["y"] <= 1


def test_yerlestirme_en_iyi_eslesme():
    adaylar = kadro_442() + [aday(20, "Right-Back", reyting=95), aday(21, "Centre-Forward", reyting=10),
                             aday(22, "Central Midfield", reyting=30)]
    y = yerlestir(kaliplar()["4-4-2"], adaylar)
    sag_bek = next(s for s in y["yuvalar"] if s["pozisyon"] == "Right-Back")
    assert sag_bek["oyuncu"]["player_id"] == 20                 # daha kaliteli doğal sağ bek
    assert sag_bek["yedekler"] and len(sag_bek["yedekler"]) <= 2 and sag_bek["yedekler"][0]["player_id"] == 2
    assert all(s["oyuncu"] for s in y["yuvalar"]) and 0 < y["puan"] <= 1
    secilen = [s["oyuncu"]["player_id"] for s in y["yuvalar"]]
    assert len(set(secilen)) == 11 and 21 not in secilen


def test_zayif_yuva():
    adaylar = [a for a in kadro_442() if a["sub_position"] != "Right-Back"] + [aday(30, "Centre-Forward", 60)]
    y = yerlestir(kaliplar()["4-4-2"], adaylar)
    sag_bek = next(s for s in y["yuvalar"] if s["pozisyon"] == "Right-Back")
    assert sag_bek["zayif"] is True and sag_bek["uyum"] < 0.45
    assert not any(s["zayif"] for s in y["yuvalar"] if s["pozisyon"] == "Goalkeeper")


def test_eksik_kadroda_bos_yuva():
    y = yerlestir(kaliplar()["4-4-2"], kadro_442()[:9])
    bos = [s for s in y["yuvalar"] if s["oyuncu"] is None]
    assert len(bos) == 2 and all(s["zayif"] and s["uyum"] == 0 for s in bos)


def test_kural_etkisi_sirayi_degistirir():
    adaylar = kadro_442()
    k = {"4-4-2": kaliplar()["4-4-2"], "3-5-2": kaliplar()["3-5-2"]}
    duz = oner(adaylar, k, {}, "4-4-2")
    assert duz["oneriler"][0]["dizilis"] == "4-4-2" and duz["mevcut"]["dizilis"] == "4-4-2"
    fark = duz["oneriler"][0]["kadro_puani"] - duz["oneriler"][1]["kadro_puani"]
    etkili = oner(adaylar, k, {"3-5-2": fark + 0.05}, "4-4-2")
    assert etkili["oneriler"][0]["dizilis"] == "3-5-2"
    assert etkili["oneriler"][0]["kural_etkisi"] == pytest.approx(fark + 0.05)
    assert etkili["not"]["tr"] and etkili["not"]["en"]
    assert oner(adaylar, kaliplar(), {}, None, ilk=3)["mevcut"] is None
    assert len(oner(adaylar, kaliplar(), {}, None, ilk=3)["oneriler"]) == 3


@pytest.mark.db
def test_dizilis_ucu(client):
    kulupler = client.get("/api/v2/clubs/search", params={"q": "trabzon"}).json()["clubs"]
    rakipler = client.get("/api/v2/clubs/search", params={"q": "fenerbah"}).json()["clubs"]
    if not kulupler or not rakipler:
        pytest.skip("Kulüp verisi yok")
    kid, rid = kulupler[0]["id"], rakipler[0]["id"]
    c = client.get(f"/api/v2/tactics/lineup/{kid}", params={"vs": rid, "lang": "en"}).json()
    assert len(c["oneriler"]) == 3 and all(len(o["yuvalar"]) == 11 for o in c["oneriler"])
    assert c["not"]["en"] and isinstance(c["kurallar"], list)
    assert client.get(f"/api/v2/tactics/lineup/{kid}", params={"vs": kid}).status_code == 400


def test_yuva_kodlari_iki_dilli():
    y = yerlestir(kaliplar()["4-4-2"], kadro_442())
    assert [(s["kod"], s["kod_en"]) for s in y["yuvalar"]][:3] == [("KL", "GK"), ("SĞB", "RB"), ("STP1", "CB1")]
    for kalip in kaliplar().values():
        for s in yerlestir(kalip, [])["yuvalar"]:
            assert s["kod_en"] and s["kod_en"].isascii() and s["kod_en"].rstrip("0123456789") in KOD_EN.values(), s
