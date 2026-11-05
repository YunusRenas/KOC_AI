"""Kör sınav betiği (8.8): sorular çalışır, niyet karşılaştırılır, rapor kullanıcının puanlayacağı biçimde çıkar."""

import json
from pathlib import Path
from types import SimpleNamespace

from assistant.sinav import SONUC_DOSYASI, SORU_DOSYASI, calistir, rapor, yollar
from assistant.veri_uret import NIYETLER


def test_soru_ve_sonuc_dosyasi_argumanla_secilir():
    assert yollar(["a.json", "b.md"]) == (Path("a.json"), Path("b.md"))
    assert yollar([]) == (SORU_DOSYASI, SONUC_DOSYASI)


def test_ikinci_sinav_dosyasi_gecerli():
    veri = json.loads((SORU_DOSYASI.parent / "asistan_kor_sinav_2.json").read_text(encoding="utf-8"))
    assert [s["no"] for s in veri["sorular"]] == list(range(16, 32))
    assert all(s["niyet"] in NIYETLER for s in veri["sorular"])
    assert not any("..." in s["metin"] for s in veri["sorular"])


SINAV_DOSYASI = Path(__file__).resolve().parents[2] / "docs" / "asistan_kor_sinav.json"


def _sorular():
    return [{"no": 1, "metin": "Arda kaç yaşında", "niyet": "player_profile", "kapsam": "tam"},
            {"no": 2, "metin": "puan durumu", "niyet": "team_analysis", "kapsam": "yok"}]


def _sor(metin, baglam):
    niyet = "player_profile" if "Arda" in metin else "out_of_scope"
    return SimpleNamespace(intent=niyet, confidence=0.9, status="ok", tool="player_profile" if "Arda" in metin else None, params={},
                           to_dict=lambda: {"metin": metin})


def _cevapla(sozluk, dil, soru):
    return {"text": f"cevap: {sozluk['metin']}"}


def test_niyet_beklenenle_karsilastirilir():
    sonuc = calistir(_sorular(), {"lang": "tr"}, _sor, _cevapla)
    assert [s["niyet_dogru"] for s in sonuc] == [True, False]
    assert sonuc[0]["cevap"] == "cevap: Arda kaç yaşında"
    assert sonuc[0]["arac"] == "player_profile"


def test_panelle_ayni_kapsam_disi_durumu():
    sonuc = calistir(_sorular(), {"lang": "tr"}, _sor, _cevapla)
    assert [s["durum"] for s in sonuc] == ["ok", "out_of_scope"]


def test_hata_veren_soru_sinavi_durdurmaz():
    def sor(metin, baglam):
        if "Arda" in metin:
            raise ValueError("patladı")
        return _sor(metin, baglam)

    sonuc = calistir(_sorular(), {"lang": "tr"}, sor, _cevapla)
    assert sonuc[0]["durum"] == "hata"
    assert sonuc[0]["niyet_dogru"] is False
    assert "patladı" in sonuc[0]["cevap"]
    assert sonuc[1]["durum"] == "out_of_scope"


def test_sorular_birbirinin_baglamini_gormez():
    gorulen = []

    def sor(metin, baglam):
        gorulen.append(dict(baglam))
        baglam["player_id"] = 99
        return _sor(metin, baglam)

    calistir(_sorular(), {"lang": "tr", "my_club_id": 141}, sor, _cevapla)
    assert gorulen == [{"lang": "tr", "my_club_id": 141}, {"lang": "tr", "my_club_id": 141}]


def test_rapor_ozet_ve_puan_alani_icerir():
    metin = rapor(calistir(_sorular(), {"lang": "tr"}, _sor, _cevapla))
    assert "Niyet doğru: 1/2" in metin
    assert "## 2. puan durumu" in metin
    assert "Beklenen: team_analysis (kapsam: yok)" in metin
    assert "Bulunan: out_of_scope, güven 0.90, durum out_of_scope, araç yok" in metin
    assert metin.count("**Puan:** işe yarar / kısmen / işe yaramaz") == 2


def test_gercek_sinav_dosyasi_gecerli():
    veri = json.loads(SINAV_DOSYASI.read_text(encoding="utf-8"))
    sorular = veri["sorular"]
    assert [s["no"] for s in sorular] == list(range(1, 16))
    assert all(s["niyet"] in NIYETLER for s in sorular)
    assert not any("..." in s["metin"] for s in sorular)
    assert veri["baglam"]["lang"] == "tr"


def test_rapor_cevabin_listesini_ve_arac_parametresini_yazar():
    def cevapla(sozluk, dil, soru):
        return {"text": "ilk 2:", "items": [{"label": "Pedri", "detail": "23, Barcelona", "link": "/oyuncular/1"},
                                            {"label": "Gavi", "link": "/oyuncular/2"}]}

    def sor(metin, baglam):
        return SimpleNamespace(intent="find_players", confidence=0.7, status="ok", tool="find_players",
                               params={"competitions": ["ESP1"]}, to_dict=lambda: {})

    metin = rapor(calistir(_sorular()[:1], {"lang": "tr"}, sor, cevapla))
    assert "ilk 2:\n\n- Pedri: 23, Barcelona\n- Gavi\n" in metin
    assert 'Parametre: {"competitions": ["ESP1"]}' in metin
