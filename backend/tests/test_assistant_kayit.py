from uuid import uuid4

import pytest

from assistant.kayit import geri_bildirim, istatistik, kaydet


pytestmark = pytest.mark.db


@pytest.fixture
def sahip():
    from db import get_connection

    owner = f"pytest-{uuid4().hex[:8]}"
    yield owner

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM core.assistant_log WHERE owner = %s;", (owner,))
    conn.commit()
    conn.close()


def test_kaydet_ve_istatistik(sahip):
    a = kaydet(sahip, "vedat muriqi kaç gol attı", "tr", "player:1", "player_goals", 0.97, "ok", "player_goals", 120)
    kaydet(sahip, "asdfgh", "tr", None, "player_info", 0.31, "unclear", None, 40)
    kaydet(sahip, "sakatlıkları ne", "tr", None, "injury_history", 0.95, "need_entity", None, 60)
    kaydet(sahip, "hangisi daha iyi", "tr", None, "out_of_scope", 0.5, "out_of_scope", None, 60)
    assert isinstance(a, int)
    s = istatistik(sahip, 30)
    assert s["days"] == 30
    # Kapsam dışı da anlaşılmayan sayılır (koç cevap alamadı); eksik ad anlaşılmış sayılır
    assert s["summary"] == {"questions": 4, "understood_pct": pytest.approx(2 / 4), "thumbs_up": 0,
                            "thumbs_down": 0, "avg_ms": 70}
    assert [(u["question"], u["kind"]) for u in s["unclear"]] == [
        ("hangisi daha iyi", "out_of_scope"), ("sakatlıkları ne", "need_entity"), ("asdfgh", "unclear")]
    assert s["unclear"][2]["confidence"] == pytest.approx(0.31) and s["unclear"][2]["intent"] == "player_info"


def test_geri_bildirim_gunceller_ve_temizler(sahip):
    a = kaydet(sahip, "soru", "en", None, "player_info", 0.9, "ok", "player_info", 10)
    assert geri_bildirim(sahip, a, -1, "wrong_number", "12 olmalı")
    s = istatistik(sahip, 30)
    assert s["summary"]["thumbs_down"] == 1
    assert s["thumbs_down"][0] | {"at": None} == {"question": "soru", "at": None, "intent": "player_info",
                                                  "reason": "wrong_number", "note": "12 olmalı"}
    assert geri_bildirim(sahip, a, 1, "wrong_number", "x")          # fikir değiştirdi
    s = istatistik(sahip, 30)
    assert s["summary"]["thumbs_up"] == 1 and s["summary"]["thumbs_down"] == 0 and s["thumbs_down"] == []


def test_olmayan_kayit_ve_bos_istatistik(sahip):
    assert geri_bildirim(sahip, 10**12, 1, None, None) is False
    s = istatistik(sahip, 7)
    assert s["summary"]["questions"] == 0 and s["summary"]["understood_pct"] is None and s["summary"]["avg_ms"] is None


def test_gun_filtresi_ve_liste_siniri(sahip):
    from db import get_connection

    for i in range(25):
        kaydet(sahip, f"q{i}", "tr", None, "x", 0.2, "unclear", None, 5)
    eski = kaydet(sahip, "eski", "tr", None, "x", 0.2, "unclear", None, 5)
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("UPDATE core.assistant_log SET created_at = now() - interval '40 days' WHERE id = %s;", (eski,))
    conn.commit()
    conn.close()

    s = istatistik(sahip, 30)
    assert s["summary"]["questions"] == 25 and len(s["unclear"]) == 20 and s["unclear"][0]["question"] == "q24"


def test_kapsam_disi_anlasilmayanlarda_listelenir(sahip):
    kaydet(sahip, "ısı haritasını çıkar", "tr", None, "out_of_scope", 0.62, "out_of_scope", None, 20)
    s = istatistik(sahip, 30)
    assert [(u["question"], u["kind"]) for u in s["unclear"]] == [("ısı haritasını çıkar", "out_of_scope")]
