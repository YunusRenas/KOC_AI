import json
from datetime import datetime, timedelta

import pytest

import sistem
from db import get_connection
from hesap import calisma

ONEK = "/api/v2/admin"


def _satir(zaman, seviye, mesaj):
    return f"{zaman.strftime('%Y-%m-%d %H:%M:%S')},123 {seviye} koc.test: {mesaj}\n"


def _log_yaz(dizin, satirlar, ad="api.log"):
    (dizin / ad).write_text("".join(satirlar), encoding="utf-8")


def test_hata_sayimi_24_saat_siniri(tmp_path):
    simdi = datetime.now()
    _log_yaz(tmp_path, [
        _satir(simdi - timedelta(hours=30), "ERROR", "eski"),
        _satir(simdi - timedelta(hours=2), "INFO", "bilgi"),
        _satir(simdi - timedelta(hours=3), "ERROR", "yeni-1"),
        _satir(simdi - timedelta(hours=1), "CRITICAL", "yeni-2"),
    ])
    _log_yaz(tmp_path, [_satir(simdi - timedelta(hours=5), "ERROR", "donmus")], ad="api.log.1")

    sayi, son = sistem.hatalar(tmp_path)

    assert sayi == 3
    assert ["yeni-2" in son[0], "yeni-1" in son[1], "donmus" in son[2]] == [True, True, True]
    assert not any("eski" in s for s in son)


def test_son_hatalar_en_cok_20_ve_500_karakter(tmp_path):
    simdi = datetime.now()
    satirlar = [_satir(simdi - timedelta(minutes=60 - i), "ERROR", "x" * 800 if i == 29 else f"h{i}") for i in range(30)]
    _log_yaz(tmp_path, satirlar)

    sayi, son = sistem.hatalar(tmp_path)

    assert sayi == 30 and len(son) == 20
    assert all(len(s) <= 500 for s in son)
    assert len(son[0]) == 500 and son[1].endswith("h28")


def test_log_yok_ve_bozuk_bayt(tmp_path):
    assert sistem.hatalar(tmp_path / "yok") == (0, [])
    simdi = datetime.now()
    (tmp_path / "api.log").write_bytes(_satir(simdi, "ERROR", "a").encode() + b"\xff\xfe bozuk\n")
    assert sistem.hatalar(tmp_path)[0] == 1


def test_manifest_ve_diski_okur(tmp_path, monkeypatch):
    (tmp_path / "son_manifest.json").write_text(json.dumps({"tarama_tarihi": "2026-11-27", "kod_commit": "abc123"}), encoding="utf-8")
    assert sistem.manifest(tmp_path)["kod_commit"] == "abc123"
    assert sistem.manifest(tmp_path / "yok") is None
    d = sistem.disk(tmp_path)
    assert d["toplam"] > 0 and 0 <= d["yuzde"] <= 100


@pytest.mark.db
def test_kart_alanlari(tmp_path, monkeypatch):
    simdi = datetime.now()
    kayitlar = {
        "gonderim": {"durum": "failed", "basladi": simdi - timedelta(hours=3), "bitti": simdi - timedelta(hours=2),
                     "mesaj": "core_seviyesi_uyumsuz: core_yeni=030 manifest=030 kod=029"},
        "hafif": {"durum": "failed", "basladi": simdi - timedelta(hours=1), "bitti": None, "mesaj": None},
        "yedek": None,
    }
    basarili = {"gonderim": {"durum": "ok", "basladi": simdi - timedelta(days=7), "bitti": simdi - timedelta(days=7)}}

    def son(cur, tur, sadece_basarili=False):
        return basarili.get(tur) if sadece_basarili else kayitlar[tur]

    monkeypatch.setattr(sistem.calisma, "son", son)
    (tmp_path / "son_manifest.json").write_text(json.dumps({"tarama_tarihi": "2026-11-27", "kod_commit": "abc"}), encoding="utf-8")

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            o = sistem.ozet(cur, tmp_path, tmp_path)
    finally:
        conn.close()

    assert o["gonderim"]["durum"] == "failed" and o["gonderim"]["at"] == kayitlar["gonderim"]["bitti"].isoformat()
    assert o["gonderim"]["mesaj"].startswith("core_seviyesi_uyumsuz")
    assert o["gonderim"]["son_basarili"] == basarili["gonderim"]["bitti"].isoformat()
    assert o["hafif"]["mesaj"] is None and "son_basarili" not in o["hafif"]
    assert o["gonderim"]["tarama_tarihi"] == "2026-11-27" and o["gonderim"]["kod_commit"] == "abc"
    assert o["hafif"]["durum"] == "failed" and o["hafif"]["at"] == kayitlar["hafif"]["basladi"].isoformat()
    assert o["yedek"] is None
    assert o["hatalar_24s"] == 0 and o["son_hatalar"] == []
    assert set(o["disk"]) == {"toplam", "bos", "yuzde"}
    assert isinstance(o["aktif_hesap"], int)


@pytest.mark.db
def test_uc_nokta_yonetici_ve_koc_403(client, koc_client_yap):
    yanit = client.get(f"{ONEK}/system")
    assert yanit.status_code == 200
    assert {"gonderim", "hafif", "yedek", "hatalar_24s", "son_hatalar", "disk", "aktif_hesap"} <= set(yanit.json())
    koc, _ = koc_client_yap()
    assert koc.get(f"{ONEK}/system").status_code == 403
