import os

import app_config


def test_liste_virgulle_ayirir_ve_bosluklari_temizler():
    assert app_config._liste(" http://a.com , http://b.com,, ") == [
        "http://a.com",
        "http://b.com",
    ]


def test_env_dosyasi_mevcut_ortam_degiskenini_ezmez(tmp_path, monkeypatch):
    env_dosyasi = tmp_path / ".env"
    env_dosyasi.write_text(
        '# yorum\nKOC_TEST_A="dosyadan"\nKOC_TEST_B=dosyadan\nbozuk_satir\n',
        encoding="utf-8",
    )

    monkeypatch.setattr(app_config, "ENV_PATH", env_dosyasi)
    monkeypatch.setenv("KOC_TEST_A", "ortamdan")
    monkeypatch.delenv("KOC_TEST_B", raising=False)

    app_config.load_env_file()

    assert os.environ["KOC_TEST_A"] == "ortamdan"
    assert os.environ["KOC_TEST_B"] == "dosyadan"

    monkeypatch.delenv("KOC_TEST_B")


def test_cors_varsayilan_olarak_herkese_acik_degil():
    assert "*" not in app_config.AppConfig.CORS_ORIGINS
