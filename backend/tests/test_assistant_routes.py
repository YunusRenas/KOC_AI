import pytest

import assistant_routes


def sahte_cevap(status="ok"):
    from assistant.asistan import Cevap

    return Cevap("greeting_help", 0.99, status, context={"lang": "tr", "player_id": 123, "player_ids": [1, 2]})


def test_soru_cevaplanir_ve_kaydedilir(client, monkeypatch):
    gelen, yazilan = {}, {}
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: gelen.update(metin=m, baglam=b) or sahte_cevap())
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: yazilan.update(a=a, k=k) or 812)
    r = client.post("/api/v2/assistant/ask", json={"question": "merhaba", "context": {
        "lang": "tr", "player_id": 9, "page": {"type": "player", "id": 123, "label": "Vedat Muriqi"}}}).json()
    assert gelen["baglam"]["player_id"] == 123
    assert r["ok"] and r["log_id"] == 812 and r["status"] == "ok" and r["intent"] == "greeting_help"
    assert r["answer"]["text"] and r["context"] == {"lang": "tr", "player_id": 123}
    # kayda giden: owner (oturumdaki kullanıcının id'si), soru, dil, sayfa, niyet, güven, durum, araç, süre
    ben = client.get("/api/v2/auth/me").json()["user"]["id"]
    assert yazilan["a"][:8] == (ben, "merhaba", "tr", "player:123", "greeting_help", 0.99, "ok", None)
    assert isinstance(yazilan["a"][8], int)


def test_kayit_hatasinda_cevap_gelir(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: sahte_cevap())

    def patla(*a, **k):
        raise RuntimeError("db yok")
    monkeypatch.setattr(assistant_routes, "kaydet", patla)
    r = client.post("/api/v2/assistant/ask", json={"question": "merhaba"}).json()
    assert r["ok"] and r["log_id"] is None and r["answer"]["text"]


def test_beklenmedik_hata_iki_dilli_cevap(client, monkeypatch):
    def patla(m, b):
        raise ZeroDivisionError
    monkeypatch.setattr(assistant_routes, "sor", patla)
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: 1)
    r = client.post("/api/v2/assistant/ask", json={"question": "x", "context": {"lang": "en"}}).json()
    assert r["status"] == "error" and r["answer"]["text"] == "Something went wrong, could you try again?"


@pytest.mark.parametrize("govde", [{"question": ""}, {"question": "a" * 501}, {"question": "x", "context": {"lang": "de"}}])
def test_gecersiz_soru_422(client, govde):
    assert client.post("/api/v2/assistant/ask", json=govde).status_code == 422


def test_geri_bildirim_ucu(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "geri_bildirim", lambda o, i, r, n, t: i == 5)
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": -1, "reason": "incomplete"}).json() == {"ok": True}
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 6, "rating": 1}).status_code == 404
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": 2}).status_code == 422
    assert client.post("/api/v2/assistant/feedback", json={"log_id": 5, "rating": -1, "reason": "bad"}).status_code == 422


@pytest.mark.db
def test_istatistik_ucu(client):
    r = client.get("/api/v2/assistant/stats", params={"days": 7}).json()
    assert r["ok"] and r["days"] == 7 and set(r["summary"]) == {"questions", "understood_pct", "thumbs_up", "thumbs_down", "avg_ms"}
    assert client.get("/api/v2/assistant/stats", params={"days": 0}).status_code == 422


def test_kapsam_disi_ayri_durumla_kaydedilir(client, monkeypatch):
    from assistant.asistan import Cevap

    yazilan = {}
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: Cevap("out_of_scope", 0.62, "ok", context={"lang": "tr"}))
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: yazilan.update(a=a) or 1)
    r = client.post("/api/v2/assistant/ask", json={"question": "ısı haritasını çıkar"}).json()
    assert r["status"] == "out_of_scope" and r["answer"]["text"]
    assert yazilan["a"][6] == "out_of_scope"


def test_araclar_soranin_kimligini_gorur(client, monkeypatch):
    from assistant.araclar import KULLANICI

    gorulen = {}
    monkeypatch.setattr(assistant_routes, "sor", lambda m, b: gorulen.update(kim=KULLANICI.get()) or sahte_cevap())
    monkeypatch.setattr(assistant_routes, "kaydet", lambda *a, **k: 1)
    client.post("/api/v2/assistant/ask", json={"question": "izleme listem"})
    assert gorulen["kim"] == client.get("/api/v2/auth/me").json()["user"]["id"]
