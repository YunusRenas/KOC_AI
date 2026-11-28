"""Aşama 10b: gönderim paketi ve gönderici. ssh/scp/pg_dump/git çağrıları sahte `calistir` ile."""

import hashlib
import json
import subprocess

import pytest

from dagitim import ayar, gonder, paket


def _sha(icerik: bytes):
    return hashlib.sha256(icerik).hexdigest()


class SahteKomutlar:
    """calistir yerine geçer: komutları kaydeder, pg_dump çıktısını yazar, git'i taklit eder."""

    def __init__(self, head="abc123", kirli="", hatali=None):
        self.cagrilar = []
        self.head = head
        self.kirli = kirli
        self.hatali = hatali or (lambda args: False)

    def __call__(self, args, **kw):
        self.cagrilar.append((list(args), kw))
        if self.hatali(args):
            raise subprocess.CalledProcessError(1, args)
        ad = str(args[0]).lower()
        cikti = ""
        if "pg_dump" in ad:
            with open(args[args.index("-f") + 1], "wb") as f:
                f.write(b"DUMP")
        elif ad == "git" and _git_alt(args) == "rev-parse":
            cikti = self.head + "\n"
        elif ad == "git" and _git_alt(args) == "status":
            cikti = self.kirli
        elif ad == "git" and _git_alt(args) == "archive":
            with open(args[args.index("-o") + 1], "wb") as f:
                f.write(b"TAR")
        return subprocess.CompletedProcess(args, 0, stdout=cikti, stderr="")

    def git_komutlari(self, alt):
        return [a for a, _ in self.cagrilar if str(a[0]) == "git" and _git_alt(a) == alt]


def _git_alt(args):
    """git alt komutu ('git -c a=b archive ...' -> 'archive')."""

    i = 1
    while args[i] == "-c":
        i += 2
    return args[i]


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    models = tmp_path / "models"
    (models / "intent_dl").mkdir(parents=True)
    (models / "a.json").write_bytes(b"A")
    (models / "b.txt").write_bytes(b"B")
    (models / "intent_dl" / "w.bin").write_bytes(b"W")
    (models / "gecici.tmp").write_bytes(b"X")  # girmemeli

    lake = tmp_path / "lake"
    for yol in ("parquet/kaggle_tm/competitions.parquet", "parquet/features/player_features_current.parquet"):
        (lake / yol).parent.mkdir(parents=True, exist_ok=True)
        (lake / yol).write_bytes(b"P")
    fiks = lake / "parquet/fotmob/fixtures/date=2026-11-01/EPL.parquet"
    fiks.parent.mkdir(parents=True)
    fiks.write_bytes(b"F")

    monkeypatch.setattr(paket, "MODEL_DIR", models)
    monkeypatch.setattr(paket, "DATA_LAKE", lake)
    monkeypatch.setattr(paket, "fikstur_dosyalari", lambda: [fiks])
    def sahte_anlik(dump_et):
        dump_et("00000003-1")
        return {"core_seviyesi": "023_x", "tarama_tarihi": None,
                "sayimlar": {"players": 1, "clubs": 2, "competitions": 3, "player_matches": 4}}

    monkeypatch.setattr(paket, "_db_anlik", sahte_anlik)
    return tmp_path


def _hazirla(ortam, onceki=None, sunucu_kod=None, komut=None, **kw):
    komut = komut or SahteKomutlar()
    yol = paket.hazirla(ortam / "cikti", onceki, sunucu_kod, calistir=komut, **kw)
    return yol, komut


def test_degisen_modeller_secilir(ortam):
    onceki = {"modeller": {"a.json": _sha(b"A"), "b.txt": _sha(b"eski")}}
    yol, _ = _hazirla(ortam, onceki)
    assert not (yol / "modeller" / "a.json").exists()      # sha aynı → girmez
    assert (yol / "modeller" / "b.txt").read_bytes() == b"B"
    assert (yol / "modeller" / "intent_dl" / "w.bin").exists()
    assert not (yol / "modeller" / "gecici.tmp").exists()
    m = json.loads((yol / "manifest.json").read_text(encoding="utf-8"))
    assert set(m["modeller"]) == {"a.json", "b.txt", "intent_dl/w.bin"}  # tam liste, sonraki fark için


def test_dosyalar_ve_dump(ortam):
    yol, komut = _hazirla(ortam)
    assert (yol / "core.dump").read_bytes() == b"DUMP"
    assert (yol / "dosyalar/parquet/kaggle_tm/competitions.parquet").exists()
    assert (yol / "dosyalar/parquet/fotmob/fixtures/date=2026-11-01/EPL.parquet").exists()
    pg, kw = [(a, k) for a, k in komut.cagrilar if "pg_dump" in str(a[0]).lower()][0]
    assert "-Fc" in pg and "-Z" in pg and "core" in pg
    assert not any("PGPASSWORD" in str(a) for a in pg)
    assert "PGPASSWORD" in kw["env"]
    assert "--snapshot=00000003-1" in pg


@pytest.mark.db
def test_snapshot_ayni_transaction_ve_bos_degil():
    gorulen = []
    bilgi = paket._db_anlik(gorulen.append)
    assert len(gorulen) == 1 and gorulen[0]
    assert set(bilgi["sayimlar"]) == {"players", "clubs", "competitions", "player_matches"}


def test_kod_ayni_commitse_eklenmez(ortam):
    yol, komut = _hazirla(ortam, sunucu_kod="abc123", komut=SahteKomutlar(head="abc123"))
    assert not (yol / "kod.tar.gz").exists()
    assert komut.git_komutlari("archive") == []
    assert json.loads((yol / "manifest.json").read_text(encoding="utf-8"))["kod_commit"] == "abc123"


def test_kod_farkliysa_eklenir(ortam):
    yol, komut = _hazirla(ortam, sunucu_kod="eski", komut=SahteKomutlar(head="yeni1"))
    assert (yol / "kod.tar.gz").read_bytes() == b"TAR"
    # Windows'ta autocrlf=true olsa da arşiv LF kalır
    assert komut.git_komutlari("archive")[0][1:3] == ["-c", "core.autocrlf=false"]
    assert json.loads((yol / "manifest.json").read_text(encoding="utf-8"))["kod_commit"] == "yeni1"


def test_kirli_agacta_kodsuz_ve_uyari(ortam, caplog):
    kirli = " M backend/api.py\n?? backend/data_lake/x\n?? .superpowers/y\n"
    with caplog.at_level("WARNING"):
        yol, _ = _hazirla(ortam, sunucu_kod="eski", komut=SahteKomutlar(head="yeni1", kirli=kirli))
    assert not (yol / "kod.tar.gz").exists()
    assert any("kirli" in k.message.lower() for k in caplog.records)
    assert json.loads((yol / "manifest.json").read_text(encoding="utf-8"))["kod_commit"] == "eski"


def test_yoksayilan_izsiz_dosyalar_kirli_sayilmaz(ortam):
    kirli = "?? backend/data_lake/x\n?? .superpowers/y\n"
    yol, _ = _hazirla(ortam, sunucu_kod="eski", komut=SahteKomutlar(head="yeni1", kirli=kirli))
    assert (yol / "kod.tar.gz").exists()


def test_kodsuz_bayragi(ortam):
    yol, _ = _hazirla(ortam, sunucu_kod=None, kod_dahil=False)
    assert not (yol / "kod.tar.gz").exists()


@pytest.mark.db
def test_manifest_alanlari(ortam, monkeypatch):
    monkeypatch.undo()  # gerçek _db_anlik; dosya yolları yine geçici
    monkeypatch.setattr(paket, "MODEL_DIR", ortam / "models")
    monkeypatch.setattr(paket, "DATA_LAKE", ortam / "lake")
    monkeypatch.setattr(paket, "fikstur_dosyalari", lambda: [])
    yol, _ = _hazirla(ortam, komut=SahteKomutlar())
    m = json.loads((yol / "manifest.json").read_text(encoding="utf-8"))
    assert set(m) == {"olusturma", "tarama_tarihi", "core_seviyesi", "kod_commit", "sayimlar", "dosyalar", "modeller"}
    assert set(m["sayimlar"]) == {"players", "clubs", "competitions", "player_matches"}
    assert all(isinstance(v, int) and v > 0 for v in m["sayimlar"].values())
    import migrate
    assert m["core_seviyesi"] == migrate.kod_core_seviyesi()


def test_eksik_ayar_hatasi(monkeypatch):
    monkeypatch.setenv("SUNUCU_SSH", "")
    with pytest.raises(ValueError, match="SUNUCU_SSH tanımlı değil"):
        ayar.oku()


def test_ayar_varsayilanlari(monkeypatch):
    monkeypatch.setenv("SUNUCU_SSH", "u@h")
    monkeypatch.setenv("SUNUCU_DIZIN", "")
    monkeypatch.setenv("SUNUCU_SSH_ANAHTAR", "")
    a = ayar.oku()
    assert a["dizin"] == "/srv/kocai" and a["anahtar"].endswith("kocai_ed25519")


# ---------------- gönderici ----------------

def _gonder_kur(tmp_path, monkeypatch, hatali, kod_arsivi=None):
    monkeypatch.setenv("SUNUCU_SSH", "u@h")
    monkeypatch.setattr(gonder, "CIKTI_KOK", tmp_path / "dagitim")
    monkeypatch.setattr(gonder, "YEDEK_YEREL", tmp_path / "yedek")
    monkeypatch.setattr(gonder, "LOG_DIZINI", tmp_path / "logs")

    def sahte_hazirla(kok, onceki, kod, calistir=None, kod_dahil=True):
        yol = kok / "20260101_0000"
        yol.mkdir(parents=True)
        (yol / "manifest.json").write_text("{}")
        if kod_arsivi is not None:
            (yol / "kod.tar.gz").write_bytes(kod_arsivi)
        return yol

    monkeypatch.setattr(gonder.paket, "hazirla", sahte_hazirla)
    return SahteKomutlar(hatali=hatali)


def _satirlar(komut):
    return [" ".join(map(str, a)) for a, _ in komut.cagrilar]


def test_ssh_hatasinda_cikis_1_ve_yedek_cekilmez(tmp_path, monkeypatch):
    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: "yukle.sh" in " ".join(map(str, a)))
    assert gonder.main([], calistir=komut) == 1
    tum = _satirlar(komut)
    assert any("yukle.sh" in t for t in tum)
    assert not any("yedek" in t for t in tum)


def test_basarili_akis_ve_ssh_secenekleri(tmp_path, monkeypatch):
    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: False)
    assert gonder.main([], calistir=komut) == 0
    for args, _ in komut.cagrilar:
        if args[0] in ("ssh", "scp"):
            t = " ".join(map(str, args))
            assert "BatchMode=yes" in t and "ConnectTimeout=20" in t and "-i" in args
    tum = _satirlar(komut)
    assert any(t.startswith("scp") and "gelen" in t for t in tum)
    assert any("yukle.sh 20260101_0000" in t for t in tum)


def test_sunucu_yerlesimi(tmp_path, monkeypatch):
    """Paket ve son_manifest konteynere bağlı veri/ altında; yükleme betiği ve yedekler onun dışında."""

    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: False)
    assert gonder.main([], calistir=komut) == 0
    tum = _satirlar(komut)
    assert any(t.startswith("scp -r") and t.endswith("u@h:/srv/kocai/veri/gelen/") for t in tum)
    assert any("/srv/kocai/veri/son_manifest.json" in t for t in tum)
    assert any("/srv/kocai/deploy/yukle.sh 20260101_0000" in t for t in tum)
    assert any("ls -1 /srv/kocai/yedek" in t for t in tum)
    assert ayar.uzak_yollar("/srv/kocai") == {
        "gelen": "/srv/kocai/veri/gelen", "son_manifest": "/srv/kocai/veri/son_manifest.json",
        "yedek": "/srv/kocai/yedek", "yukle": "/srv/kocai/deploy/yukle.sh"}


def test_kuru_gondermez(tmp_path, monkeypatch):
    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: False)
    monkeypatch.setenv("SUNUCU_SSH", "")
    assert gonder.main(["--kuru"], calistir=komut) == 0
    assert komut.cagrilar == []


def _yedek_kur(tmp_path, monkeypatch):
    monkeypatch.setattr(gonder, "YEDEK_YEREL", tmp_path / "yedek")
    return {"ssh": "u@h", "dizin": "/srv/kocai", "anahtar": "k"}


def test_yarim_yedek_yeniden_cekilir(tmp_path, monkeypatch):
    a = _yedek_kur(tmp_path, monkeypatch)

    def calistir(args, **kw):
        if args[0] == "ssh":
            return subprocess.CompletedProcess(args, 0, stdout="d1.dump\n", stderr="")
        (kw["cwd"] / args[-1]).write_bytes(b"YARIM")
        raise subprocess.CalledProcessError(1, args)

    with pytest.raises(subprocess.CalledProcessError):
        gonder._yedekleri_cek(a, calistir)
    assert not (tmp_path / "yedek" / "d1.dump").exists()

    def calistir2(args, **kw):
        if args[0] == "ssh":
            return subprocess.CompletedProcess(args, 0, stdout="d1.dump\n", stderr="")
        assert args[-1] == "d1.dump.part"
        (kw["cwd"] / args[-1]).write_bytes(b"TAM")
        return subprocess.CompletedProcess(args, 0)

    gonder._yedekleri_cek(a, calistir2)
    assert (tmp_path / "yedek" / "d1.dump").read_bytes() == b"TAM"
    assert not list((tmp_path / "yedek").glob("*.part"))


def test_bozuk_son_manifest_acik_hata():
    a = {"ssh": "u@h", "dizin": "/srv/kocai", "anahtar": "k"}

    def sahte(args, **kw):
        return subprocess.CompletedProcess(args, 0, stdout="{bozuk", stderr="")

    with pytest.raises(ValueError, match="son_manifest.json bozuk"):
        gonder._sunucu_manifesti(a, sahte)


def test_kod_arsivinin_sha256_si_yukleye_verilir(tmp_path, monkeypatch):
    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: False, kod_arsivi=b"KOD")
    assert gonder.main([], calistir=komut) == 0
    assert any(t.endswith(f"/srv/kocai/deploy/yukle.sh 20260101_0000 {_sha(b'KOD')}") for t in _satirlar(komut))

    komut = _gonder_kur(tmp_path / "kodsuz", monkeypatch, lambda a: False)
    assert gonder.main([], calistir=komut) == 0
    assert any(t.endswith("/srv/kocai/deploy/yukle.sh 20260101_0000") for t in _satirlar(komut))


def test_scp_hatasinda_sunucudaki_yarim_paket_silinir(tmp_path, monkeypatch):
    komut = _gonder_kur(tmp_path, monkeypatch, lambda a: str(a[0]) == "scp")
    assert gonder.main([], calistir=komut) == 1
    tum = _satirlar(komut)
    assert any(t.startswith("ssh") and t.endswith("rm -rf -- /srv/kocai/veri/gelen/20260101_0000") for t in tum)
    assert not any("yukle.sh" in t for t in tum)


class CiktiliKomutlar(SahteKomutlar):
    """yukle.sh çağrısına sunucu çıktısı döndürür; hata=True ise çıktılı CalledProcessError fırlatır."""

    def __init__(self, hata):
        super().__init__()
        self.hata = hata

    def __call__(self, args, **kw):
        if "yukle.sh" in " ".join(map(str, args)):
            self.cagrilar.append((list(args), kw))
            if self.hata:
                raise subprocess.CalledProcessError(1, args, output="SUNUCU-CIKTISI derleme", stderr="SUNUCU-HATASI")
            return subprocess.CompletedProcess(args, 0, stdout="SUNUCU-CIKTISI tamam", stderr="")
        return super().__call__(args, **kw)


@pytest.mark.parametrize("hata", [False, True])
def test_sunucu_ciktisi_gunluge_yazilir(tmp_path, monkeypatch, hata):
    _gonder_kur(tmp_path, monkeypatch, lambda a: False)
    komut = CiktiliKomutlar(hata)
    assert gonder.main([], calistir=komut) == (1 if hata else 0)
    gunluk = next((tmp_path / "logs").glob("gonderim_*.log")).read_text(encoding="utf-8")
    if hata:
        assert "SUNUCU-CIKTISI derleme" in gunluk and "SUNUCU-HATASI" in gunluk
    else:
        assert "SUNUCU-CIKTISI tamam" in gunluk
