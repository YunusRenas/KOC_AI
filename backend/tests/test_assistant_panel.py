from assistant.panel import baglam_kur, donen_baglam, sayfa_metni


def test_etiket_sohbet_baglaminin_yerine_gecer():
    b = baglam_kur({"lang": "en", "my_club_id": 140, "player_id": 9, "club_id": 7,
                    "page": {"type": "player", "id": 123, "label": "Vedat Muriqi"}})
    assert b == {"lang": "en", "my_club_id": 140, "player_id": 123, "club_id": 7}
    assert baglam_kur({"club_id": 7, "page": {"type": "club", "id": 140}})["club_id"] == 140


def test_etiket_yoksa_sohbet_baglami_ve_varsayilan_dil():
    assert baglam_kur({"player_id": 9}) == {"lang": "tr", "player_id": 9}


def test_karsilastirma_etiketi_iki_oyuncu():
    b = baglam_kur({"player_id": 9, "page": {"type": "players", "ids": [1, 2]}})
    assert b["player_ids"] == [1, 2] and b["player_id"] == 9


def test_resolve_gecer_bilinmeyen_tur_yok_sayilir():
    b = baglam_kur({"resolve": {"irfan can": 3986}, "page": {"type": "match", "id": 5}})
    assert b == {"lang": "tr", "resolve": {"irfan can": 3986}}


def test_sayfa_metni_ve_donen_baglam():
    assert sayfa_metni({"type": "player", "id": 123}) == "player:123"
    assert sayfa_metni({"type": "players", "ids": [1, 2]}) == "players:1,2"
    assert sayfa_metni(None) is None and sayfa_metni({"type": "x", "id": 1}) is None
    assert donen_baglam({"lang": "tr", "player_id": 5, "player_ids": [1, 2], "resolve": {}, "page": {}}) == \
        {"lang": "tr", "player_id": 5}
