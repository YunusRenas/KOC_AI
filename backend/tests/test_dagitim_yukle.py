"""Aşama 10b: sunucuda paket yükleme ve core şema değişimi.

Gerçek `core`'a dokunulmaz: değişim fonksiyonları şema adlarını parametre alır, testler kendi
`pytest_core_<uuid>` şemalarıyla çalışır; pg_restore/pg_dump sahte `calistir` ile taklit edilir.
"""

import hashlib
import json
import subprocess
from datetime import date, datetime
from pathlib import Path
from uuid import uuid4

import pytest

import migrate
from dagitim import olay_sonrasi, yukle


TABLOLAR = ("players", "clubs", "competitions", "player_matches")


def _sha(icerik: bytes):
    return hashlib.sha256(icerik).hexdigest()


# ---------------------------------------------------------------- şema yardımcıları

@pytest.fixture
def semalar():
    """Canlı/yeni/eski/dış deneme şema adları; test sonunda hepsi silinir (dış önce: canlıya bağlı)."""

    from db import get_connection

    kok = f"pytest_core_{uuid4().hex[:10]}"
    adlar = type("Semalar", (), {"canli": kok, "yeni": f"{kok}_yeni", "eski": f"{kok}_eski",
                                 "dis": f"{kok}_dis"})
    conn = get_connection()
    try:
        yield adlar, conn
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            for ad in (adlar.dis, adlar.canli, adlar.yeni, adlar.eski):
                cur.execute(f'DROP SCHEMA IF EXISTS "{ad}" CASCADE;')
        conn.commit()
        conn.close()


def _sema_kur(conn, sema, etiket, sayim=1, seviye=None):
    """Küçük deneme core şeması: sayım tabloları, etiket tablosu, schema_migrations."""

    seviye = migrate.kod_core_seviyesi() if seviye is None else seviye
    with conn.cursor() as cur:
        cur.execute(f'CREATE SCHEMA "{sema}";')
        for tablo in TABLOLAR:
            cur.execute(f'CREATE TABLE "{sema}".{tablo} (id int);')
            cur.execute(f'INSERT INTO "{sema}".{tablo} SELECT generate_series(1, %s);', (sayim,))
        cur.execute(f'CREATE TABLE "{sema}".etiket (deger text);')
        cur.execute(f'INSERT INTO "{sema}".etiket VALUES (%s);', (etiket,))
        cur.execute(f'CREATE TABLE "{sema}".schema_migrations (version text PRIMARY KEY);')
        cur.execute(f'INSERT INTO "{sema}".schema_migrations VALUES (%s);', (seviye,))
    conn.commit()


def _var_mi(conn, sema):
    with conn.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = %s);", (sema,))
        return cur.fetchone()[0]


def _etiket(conn, sema):
    with conn.cursor() as cur:
        cur.execute(f'SELECT deger FROM "{sema}".etiket;')
        sonuc = cur.fetchone()[0]
    conn.rollback()
    return sonuc


def _manifest(sayim=1, seviye=None, dosyalar=None, modeller=None, kod_commit="abc"):
    return {
        "olusturma": "2026-11-28T03:00:00+03:00",
        "tarama_tarihi": "2026-11-27T22:00:00+03:00",
        "core_seviyesi": migrate.kod_core_seviyesi() if seviye is None else seviye,
        "kod_commit": kod_commit,
        "sayimlar": {t: sayim for t in TABLOLAR},
        "dosyalar": dosyalar or {},
        "modeller": modeller or {},
    }


# ---------------------------------------------------------------- değişim

@pytest.mark.db
def test_degisim_tek_islemde(semalar):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    _sema_kur(conn, s.yeni, "yeni")

    yukle._degistir(conn, canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "yeni"
    assert not _var_mi(conn, s.yeni) and not _var_mi(conn, s.eski)


@pytest.mark.db
def test_degisim_ikinci_adim_basarisizsa_ilki_geri_alinir(semalar):
    """İki yeniden adlandırma tek işlemde: yeni şema yoksa canlı şema eski adıyla kalır."""

    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")

    with pytest.raises(Exception):
        yukle._degistir(conn, canli=s.canli, yeni=s.yeni)

    conn.rollback()
    assert _etiket(conn, s.canli) == "eski" and not _var_mi(conn, s.eski)


class SahteRestore:
    """pg_restore/pg_dump yerine geçer. Canlı veritabanına restore çağrısında `yeni` şemayı kurar."""

    def __init__(self, conn, yeni, sayim=1, seviye=None, hatali=None):
        self.conn, self.yeni, self.sayim, self.seviye = conn, yeni, sayim, seviye
        self.hatali = hatali or (lambda args: False)
        self.cagrilar = []

    def __call__(self, args, **kw):
        args = [str(a) for a in args]
        self.cagrilar.append((args, kw))
        if self.hatali(args):
            raise subprocess.CalledProcessError(1, args)
        ad = Path(args[0]).name.lower()
        hedef_db = args[args.index("-d") + 1]
        canli_db = self.conn.get_dsn_parameters()["dbname"]
        if "pg_dump" in ad:
            Path(args[args.index("-f") + 1]).write_bytes(b"DUMP")
        elif "pg_restore" in ad and hedef_db == canli_db:
            _sema_kur(self.conn, self.yeni, "yeni", self.sayim, self.seviye)
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")


@pytest.fixture
def paket_ortami(tmp_path, monkeypatch):
    """Geçici DATA_LAKE / MODEL_DIR / veri dizini; scratch veritabanı adımları kayda alınır (DB açılmaz)."""

    lake, modeller, veri = tmp_path / "lake", tmp_path / "models", tmp_path / "veri"
    for d in (lake, modeller, veri):
        d.mkdir()
    monkeypatch.setattr(yukle, "DATA_LAKE", lake)
    monkeypatch.setattr(yukle, "MODEL_DIR", modeller)
    monkeypatch.setenv("KOC_VERI_DIR", str(veri))

    scratch = []
    monkeypatch.setattr(yukle, "_scratch_hazirla", lambda dsn, yeni, uzantilar: scratch.append(("hazirla", dsn)))
    monkeypatch.setattr(yukle, "_scratch_adlandir", lambda dsn, yeni: scratch.append(("adlandir", yeni)))
    monkeypatch.setattr(yukle, "_scratch_temizle", lambda dsn, yeni: scratch.append(("temizle", dsn)))

    def paket(manifest, dosyalar=None, modeller_=None, kod=False):
        yol = tmp_path / "gelen" / "20261128_0300"
        yol.mkdir(parents=True)
        (yol / "core.dump").write_bytes(b"DUMP")
        for rel, icerik in (dosyalar or {}).items():
            (yol / "dosyalar" / rel).parent.mkdir(parents=True, exist_ok=True)
            (yol / "dosyalar" / rel).write_bytes(icerik)
        for rel, icerik in (modeller_ or {}).items():
            (yol / "modeller" / rel).parent.mkdir(parents=True, exist_ok=True)
            (yol / "modeller" / rel).write_bytes(icerik)
        if kod:
            (yol / "kod.tar.gz").write_bytes(b"TAR")
        (yol / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return yol

    return type("PaketOrtami", (), {"lake": lake, "modeller": modeller, "veri": veri, "scratch": scratch,
                                    "paket": staticmethod(paket)})


SCRATCH_DSN = "host=127.0.0.1 port=5434 dbname=koc_yukleme_pytest user=postgres"


@pytest.mark.db
def test_degisim_basarisizsa_eski_core_kalir(semalar, paket_ortami):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    yol = paket_ortami.paket(_manifest(sayim=2))          # yeni şemada 1'er satır olacak

    with pytest.raises(ValueError, match="sayim"):
        yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni), canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "eski"
    assert not _var_mi(conn, s.yeni) and not _var_mi(conn, s.eski)
    assert ("temizle", SCRATCH_DSN) in paket_ortami.scratch
    assert not (paket_ortami.veri / "son_manifest.json").exists()
    assert not (yol / "core_yeni.dump").exists()


@pytest.mark.db
def test_restore_hatasinda_eski_core_kalir(semalar, paket_ortami):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    yol = paket_ortami.paket(_manifest())
    canli_db = conn.get_dsn_parameters()["dbname"]

    def hatali(args):          # canlıya restore yarıda kalır: yeni şema yarım kurulmuş olsun
        if "pg_restore" in Path(args[0]).name.lower() and args[args.index("-d") + 1] == canli_db:
            _sema_kur(conn, s.yeni, "yarim")
            return True
        return False

    with pytest.raises(subprocess.CalledProcessError):
        yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni, hatali=hatali),
                    canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "eski" and not _var_mi(conn, s.yeni)
    assert ("temizle", SCRATCH_DSN) in paket_ortami.scratch


@pytest.mark.db
def test_yukle_uctan_uca(semalar, paket_ortami):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    dosyalar = {"parquet/kaggle_tm/competitions.parquet": b"YENI-P"}
    modeller = {"intent_dl/w.bin": b"W2"}
    (paket_ortami.lake / "parquet/kaggle_tm").mkdir(parents=True)
    (paket_ortami.lake / "parquet/kaggle_tm/competitions.parquet").write_bytes(b"ESKI-P")
    manifest = _manifest(dosyalar={k: _sha(v) for k, v in dosyalar.items()},
                         modeller={"intent_dl/w.bin": _sha(b"W2"), "a.json": _sha(b"A")})
    yol = paket_ortami.paket(manifest, dosyalar, modeller)
    sahte = SahteRestore(conn, s.yeni)

    rapor = yukle.yukle(yol, conn, SCRATCH_DSN, calistir=sahte, canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "yeni" and not _var_mi(conn, s.eski) and not _var_mi(conn, s.yeni)
    assert (paket_ortami.lake / "parquet/kaggle_tm/competitions.parquet").read_bytes() == b"YENI-P"
    assert (paket_ortami.modeller / "intent_dl/w.bin").read_bytes() == b"W2"
    son = json.loads((paket_ortami.veri / "son_manifest.json").read_text(encoding="utf-8"))
    assert son["modeller"] == manifest["modeller"] and son["kod_commit"] == "abc"
    assert rapor["sayimlar"] == manifest["sayimlar"] and rapor["dosya"] == 1 and rapor["model"] == 1

    # Sıra: scratch hazırla -> scratch'e restore -> adlandır -> scratch'ten dump -> canlıya restore
    komutlar = [Path(a[0]).name.lower().split(".")[0] for a, _ in sahte.cagrilar]
    assert komutlar == ["pg_restore", "pg_dump", "pg_restore"]
    ilk, dump, son_restore = (a for a, _ in sahte.cagrilar)
    assert ilk[ilk.index("-d") + 1] == "koc_yukleme_pytest" and ilk[-1] == str(yol / "core.dump")
    assert "--no-owner" in ilk and "--no-owner" in son_restore
    assert dump[dump.index("-n") + 1] == s.yeni
    assert son_restore[son_restore.index("-d") + 1] == conn.get_dsn_parameters()["dbname"]
    assert [k for k, _ in paket_ortami.scratch] == ["hazirla", "adlandir", "temizle"]
    # Şifre komut satırına girmez, ortamdan geçer
    assert all("PGPASSWORD" in kw["env"] for _, kw in sahte.cagrilar)
    assert not (yol / "core_yeni.dump").exists()


@pytest.mark.db
def test_hazirlama_hatasinda_degisim_yok_dosyalar_aynen(semalar, paket_ortami, monkeypatch):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    rel = "parquet/kaggle_tm/competitions.parquet"
    (paket_ortami.lake / rel).parent.mkdir(parents=True)
    (paket_ortami.lake / rel).write_bytes(b"ESKI-P")
    dosyalar = {rel: b"YENI-P"}
    yol = paket_ortami.paket(_manifest(dosyalar={rel: _sha(b"YENI-P")}, modeller={"a.json": _sha(b"A2")}),
                             dosyalar, {"a.json": b"A2"})
    (paket_ortami.modeller / "a.json").write_bytes(b"A1")

    gercek = yukle._kopyala

    def bozuk_kopya(kaynak, hedef):          # model kopyası diskte bozuluyor
        gercek(kaynak, hedef)
        if Path(hedef).name.startswith("a.json"):
            Path(hedef).write_bytes(b"BOZUK")

    monkeypatch.setattr(yukle, "_kopyala", bozuk_kopya)

    with pytest.raises(ValueError, match="sha256"):
        yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni), canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "eski" and not _var_mi(conn, s.yeni) and not _var_mi(conn, s.eski)
    assert (paket_ortami.lake / rel).read_bytes() == b"ESKI-P"
    assert (paket_ortami.modeller / "a.json").read_bytes() == b"A1"
    kalan = [p.name for p in list(paket_ortami.lake.rglob("*")) + list(paket_ortami.modeller.rglob("*"))
             if p.is_file()]
    assert sorted(kalan) == ["a.json", "competitions.parquet"]            # hazırlanan '.yeni' kalmadı
    assert not (paket_ortami.veri / "son_manifest.json").exists()


@pytest.mark.db
def test_kod_paketinde_kod_commit_onaya_kadar_eski_kalir(semalar, paket_ortami):
    """Kod arşivi varsa kod henüz kurulmadı: son_manifest eski kod_commit'i taşır, onaydan sonra yenisini."""

    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    (paket_ortami.veri / "son_manifest.json").write_text(json.dumps({"kod_commit": "eski1"}), encoding="utf-8")
    yol = paket_ortami.paket(_manifest(kod_commit="yeni2"), kod=True)

    yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni), canli=s.canli, yeni=s.yeni)
    son = lambda: json.loads((paket_ortami.veri / "son_manifest.json").read_text(encoding="utf-8"))  # noqa: E731
    assert son()["kod_commit"] == "eski1"

    yukle.kod_onayla(yol)
    assert son()["kod_commit"] == "yeni2"


@pytest.mark.db
def test_seviye_uyumsuz(semalar):
    s, conn = semalar
    _sema_kur(conn, s.yeni, "yeni", seviye="001_eski")

    with conn.cursor() as cur:
        with pytest.raises(ValueError, match="core_seviyesi_uyumsuz") as hata:
            yukle._denetle(cur, _manifest(seviye="001_eski"), canli=s.canli, yeni=s.yeni)
    assert migrate.kod_core_seviyesi() in str(hata.value)
    conn.rollback()

    # Manifest ile şema aynı değilse de reddedilir
    with conn.cursor() as cur:
        cur.execute(f'UPDATE "{s.yeni}".schema_migrations SET version = %s;', (migrate.kod_core_seviyesi(),))
        with pytest.raises(ValueError, match="core_seviyesi_uyumsuz"):
            yukle._denetle(cur, _manifest(seviye="001_eski"), canli=s.canli, yeni=s.yeni)
    conn.rollback()


@pytest.mark.db
def test_seviye_yeni_kodun_migrationlarina_gore(semalar, tmp_path):
    """Pakette yeni bir core migration'ı ve onu bekleyen kod varsa: çalışan (eski) kodun klasörü reddeder,
    kurulacak kodun klasörü kabul eder."""

    s, conn = semalar
    yeni_seviye = "999_pytest_yeni"
    klasor = tmp_path / "kod_acik" / "backend" / "migrations"
    klasor.mkdir(parents=True)
    for dosya in migrate.migration_dosyalari():
        (klasor / dosya.name).write_bytes(dosya.read_bytes())
    (klasor / f"{yeni_seviye}.sql").write_text("SELECT 1;\n", encoding="utf-8")
    _sema_kur(conn, s.yeni, "yeni", seviye=yeni_seviye)

    with conn.cursor() as cur:
        with pytest.raises(ValueError, match="core_seviyesi_uyumsuz"):
            yukle._denetle(cur, _manifest(seviye=yeni_seviye), canli=s.canli, yeni=s.yeni)
        rapor = yukle._denetle(cur, _manifest(seviye=yeni_seviye), canli=s.canli, yeni=s.yeni, migrations=klasor)
    conn.rollback()
    assert rapor["core_seviyesi"] == yeni_seviye


@pytest.mark.db
def test_yukle_migrations_klasorunu_kullanir(semalar, paket_ortami, tmp_path):
    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    klasor = tmp_path / "mig"
    klasor.mkdir()
    (klasor / "999_pytest_yeni.sql").write_text("SELECT 1;\n", encoding="utf-8")
    yol = paket_ortami.paket(_manifest(seviye="999_pytest_yeni"))

    with pytest.raises(ValueError, match="migrations klasörü yok"):
        yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni, seviye="999_pytest_yeni"),
                    canli=s.canli, yeni=s.yeni, migrations=tmp_path / "olmayan")
    yukle.yukle(yol, conn, SCRATCH_DSN, calistir=SahteRestore(conn, s.yeni, seviye="999_pytest_yeni"),
                canli=s.canli, yeni=s.yeni, migrations=klasor)
    assert _etiket(conn, s.canli) == "yeni"


@pytest.mark.db
def test_denetim_bos_tablo_ve_sema_adi_gecen_fonksiyon(semalar):
    s, conn = semalar
    _sema_kur(conn, s.yeni, "yeni", sayim=0)
    with conn.cursor() as cur:
        with pytest.raises(ValueError, match="sayim"):
            yukle._denetle(cur, _manifest(sayim=0), canli=s.canli, yeni=s.yeni)
    conn.rollback()

    with conn.cursor() as cur:
        for tablo in TABLOLAR:
            cur.execute(f'INSERT INTO "{s.yeni}".{tablo} VALUES (1);')
        # Gövdesinde geçici (yeni) şema adı geçen fonksiyon, değişimden sonra var olmayan şemaya bakar
        cur.execute(f'CREATE FUNCTION "{s.yeni}".bozuk() RETURNS bigint LANGUAGE sql '
                    f'AS $$ SELECT count(*) FROM {s.yeni}.players $$;')
        with pytest.raises(ValueError, match="fonksiyon"):
            yukle._denetle(cur, _manifest(sayim=1), canli=s.canli, yeni=s.yeni)
    conn.rollback()


@pytest.mark.db
@pytest.mark.parametrize("nesne", [
    "CREATE VIEW {dis}.gorunum AS SELECT id FROM {canli}.players",
    "CREATE TABLE {dis}.t (x int DEFAULT {canli}.bir())",
    "CREATE TABLE {dis}.t (x bigint DEFAULT nextval('{canli}.sayac'))",
    "CREATE TABLE {dis}.t (x int REFERENCES {canli}.anahtarli (id))",
    "CREATE FUNCTION {dis}.f({canli}.players) RETURNS int LANGUAGE sql AS $$ SELECT 1 $$",
])
def test_degisim_canliya_disaridan_bagli_nesneyi_reddeder(semalar, nesne):
    """Canlı şemaya başka şemadan bağlı nesne, eski şema CASCADE silinirken kaybolurdu: değişim yapılmaz."""

    s, conn = semalar
    _sema_kur(conn, s.canli, "eski")
    _sema_kur(conn, s.yeni, "yeni")
    with conn.cursor() as cur:
        cur.execute(f'CREATE FUNCTION "{s.canli}".bir() RETURNS int LANGUAGE sql AS $$ SELECT 1 $$;')
        cur.execute(f'CREATE SEQUENCE "{s.canli}".sayac;')
        cur.execute(f'CREATE TABLE "{s.canli}".anahtarli (id int PRIMARY KEY, '
                    f'x bigint DEFAULT nextval(\'"{s.canli}".sayac\'));')
        assert yukle._dis_bagimlilar(cur, s.canli) == []      # kendi içindeki bağlar (varsayılan, dizi) serbest
        cur.execute(f'CREATE SCHEMA "{s.dis}";')
        cur.execute(nesne.format(dis=f'"{s.dis}"', canli=f'"{s.canli}"') + ";")
    conn.commit()

    with pytest.raises(ValueError, match="dis_bagimlilik"):
        yukle._degistir(conn, canli=s.canli, yeni=s.yeni)

    assert _etiket(conn, s.canli) == "eski" and _etiket(conn, s.yeni) == "yeni" and not _var_mi(conn, s.eski)


@pytest.mark.db
def test_dis_bagimlilik_denetimi_gercek_core_temiz(semalar):
    """Salt okuma: gerçek core'un kendi bağları (varsayılanlar, diziler, search_norm) dışarıda sayılmaz."""

    _, conn = semalar
    with conn.cursor() as cur:
        assert yukle._dis_bagimlilar(cur, "core") == []
    conn.rollback()


# ---------------------------------------------------------------- dosyalar

def test_dosyalar_atomik_yazilir(tmp_path, monkeypatch):
    paket_dizini, lake, models = tmp_path / "paket", tmp_path / "lake", tmp_path / "models"
    rel = "parquet/features/player_features_current.parquet"
    (paket_dizini / "dosyalar" / rel).parent.mkdir(parents=True)
    (paket_dizini / "dosyalar" / rel).write_bytes(b"YENI")
    (paket_dizini / "modeller").mkdir()
    (paket_dizini / "modeller" / "a.json").write_bytes(b"A2")
    (lake / rel).parent.mkdir(parents=True)
    (lake / rel).write_bytes(b"ESKI")
    manifest = _manifest(dosyalar={rel: _sha(b"YENI")}, modeller={"a.json": _sha(b"A2"), "b.txt": _sha(b"B")})

    # Hazırlık hedefe dokunmaz: kopyalar hedefin yanında '<ad>.yeni'
    hazir = yukle._dosyalari_hazirla(paket_dizini, manifest, lake, models)
    assert (lake / rel).read_bytes() == b"ESKI" and not (models / "a.json").exists()
    assert sorted(p.name for p, _ in hazir) == ["a.json.yeni", Path(rel).name + ".yeni"]
    assert all(p.parent == h.parent and p.read_bytes() for p, h in hazir)

    gercek_replace = yukle.os.replace
    gorulen = []

    def izle(kaynak, hedef):
        kaynak, hedef = Path(kaynak), Path(hedef)
        # Geçici dosya hedefle aynı klasörde ve tam yazılmış; hedef bu anda hâlâ eski (ya da yok)
        assert kaynak.parent == hedef.parent and kaynak != hedef
        gorulen.append((kaynak.read_bytes(), hedef.read_bytes() if hedef.exists() else None))
        gercek_replace(kaynak, hedef)

    monkeypatch.setattr(yukle.os, "replace", izle)
    yukle._dosyalari_uygula(hazir)

    assert (lake / rel).read_bytes() == b"YENI" and (models / "a.json").read_bytes() == b"A2"
    assert sorted(gorulen) == [(b"A2", None), (b"YENI", b"ESKI")]
    assert sorted(p.name for p in (lake / rel).parent.iterdir()) == [Path(rel).name]   # geçici dosya kalmadı


def test_paket_dogrulama_bozuk_dosyayi_reddeder(tmp_path):
    paket_dizini = tmp_path / "paket"
    rel = "parquet/kaggle_tm/competitions.parquet"
    (paket_dizini / "dosyalar" / rel).parent.mkdir(parents=True)
    (paket_dizini / "dosyalar" / rel).write_bytes(b"BOZUK")
    (paket_dizini / "core.dump").write_bytes(b"D")

    with pytest.raises(ValueError, match="sha256"):
        yukle._paketi_dogrula(paket_dizini, _manifest(dosyalar={rel: _sha(b"DOGRU")}))

    # Paket dışına yazmaya çalışan yol reddedilir
    with pytest.raises(ValueError, match="yol"):
        yukle._paketi_dogrula(paket_dizini, _manifest(dosyalar={"../disari.txt": _sha(b"X")}))


# ---------------------------------------------------------------- CLI ve olay sonrası

@pytest.mark.db
def test_main_hata_calisma_kaydina_yazilir(monkeypatch, tmp_path):
    from db import get_connection

    def patla(*a, **kw):
        raise ValueError("core_seviyesi_uyumsuz: deneme")

    monkeypatch.setattr(yukle, "yukle", patla)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT coalesce(max(id), 0) FROM hesap.calisma;")
            once = cur.fetchone()[0]
        conn.commit()

        assert yukle.main([str(tmp_path)]) == 1

        with conn.cursor() as cur:
            cur.execute("SELECT tur, durum, mesaj FROM hesap.calisma WHERE id > %s AND tur = 'gonderim';", (once,))
            satirlar = cur.fetchall()
        assert len(satirlar) == 1
        assert satirlar[0][1] == "failed" and "core_seviyesi_uyumsuz" in satirlar[0][2]
    finally:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM hesap.calisma WHERE id > %s AND tur = 'gonderim';", (once,))
        conn.commit()
        conn.close()


@pytest.mark.db
def test_yukle_sh_adim_hatasi_kaydi(tmp_path):
    """--hata: değişimden önce yeni 'failed' kaydı; --degisim-sonrasi: bu paketin ok kaydı 'partial' + ileti."""

    from db import get_connection
    from hesap import calisma
    from psycopg2.extras import Json

    paket_dizini = tmp_path / "20991231_2359"
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT coalesce(max(id), 0) FROM hesap.calisma;")
            once = cur.fetchone()[0]
        conn.commit()

        assert yukle.main([str(paket_dizini), "--hata", "derleme: imajlar derlenemedi"]) == 0
        with conn.cursor() as cur:
            son = calisma.son(cur, "gonderim")
        assert son["id"] > once and son["durum"] == "failed" and son["mesaj"] == "derleme: imajlar derlenemedi"
        assert son["ayrinti"] == {"paket": "20991231_2359"} and son["bitti"] is not None

        with conn.cursor() as cur:
            cur.execute("INSERT INTO hesap.calisma (tur, durum, bitti, mesaj, ayrinti) "
                        "VALUES ('gonderim', 'ok', now(), '20991231_2359 yüklendi', %s) RETURNING id;",
                        (Json({"paket": "20991231_2359", "sayimlar": {}}),))
            ok_id = cur.fetchone()[0]
        conn.commit()

        assert yukle.main([str(paket_dizini), "--hata", "hesap_gecisi: başarısız", "--degisim-sonrasi"]) == 0
        with conn.cursor() as cur:
            son = calisma.son(cur, "gonderim")
            basarili = calisma.son(cur, "gonderim", sadece_basarili=True)
        assert son["id"] == ok_id and son["durum"] == "partial"
        assert son["mesaj"] == "20991231_2359 yüklendi | hesap_gecisi: başarısız"
        assert basarili["id"] == ok_id

        # paketin değişim kaydı yoksa (ör. kayıt silinmiş) yeni 'partial' kaydı açılır
        assert yukle.main([str(tmp_path / "20991231_2358"), "--hata", "olay_uretimi: x", "--degisim-sonrasi"]) == 0
        with conn.cursor() as cur:
            son = calisma.son(cur, "gonderim")
        assert son["id"] > ok_id and son["durum"] == "partial" and son["ayrinti"] == {"paket": "20991231_2358"}
    finally:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM hesap.calisma WHERE id > %s AND tur = 'gonderim';", (once,))
        conn.commit()
        conn.close()


def test_olay_sonrasi_secimi(monkeypatch):
    cagrilar = []
    hafif = lambda: cagrilar.append(("hafif",)) or {"hedef": 1}            # noqa: E731
    uret = lambda conn, **kw: cagrilar.append(("uret", kw)) or {"olay": 0, "atlanan_turler": []}  # noqa: E731
    manifest = {"tarama_tarihi": "2026-11-27T22:00:00+03:00"}

    monkeypatch.delenv("GUNLUK_SUNUCUDA", raising=False)
    olay_sonrasi.calistir(None, manifest, hafif=hafif, uret=uret)
    assert cagrilar == [("uret", {"atla_yeni_tarih": datetime.fromisoformat("2026-11-27T22:00:00+03:00")})]

    cagrilar.clear()
    olay_sonrasi.calistir(None, {"tarama_tarihi": None}, hafif=hafif, uret=uret)
    assert cagrilar == [("uret", {})]

    cagrilar.clear()
    monkeypatch.setenv("GUNLUK_SUNUCUDA", "1")
    rapor = olay_sonrasi.calistir(None, manifest, hafif=hafif, uret=uret)
    # Günlük güncelleme sunucudayken de koruma uygulanır (bugün tazelenenler zaten atlanır)
    assert cagrilar == [("hafif",),
                        ("uret", {"atla_yeni_tarih": datetime.fromisoformat("2026-11-27T22:00:00+03:00")})]
    assert rapor["kip"] == "hafif+koruma"

    cagrilar.clear()
    olay_sonrasi.calistir(None, {"tarama_tarihi": None}, hafif=hafif, uret=uret)
    assert cagrilar == [("hafif",), ("uret", {})]

    # Sunucudaki erişim denemesi başarısızsa koruma kipine düşülür
    def hafif_patlar():
        raise RuntimeError("ağ yok")

    cagrilar.clear()
    olay_sonrasi.calistir(None, manifest, hafif=hafif_patlar, uret=uret)
    assert cagrilar == [("uret", {"atla_yeni_tarih": datetime.fromisoformat("2026-11-27T22:00:00+03:00")})]


# ---------------------------------------------------------------- uret(atla_yeni_tarih)

@pytest.fixture
def oyuncular():
    from db import get_connection

    conn = get_connection()
    idler, kulup = [], None
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO core.clubs (name) VALUES ('Pytest Yukle FK') RETURNING id;")
            kulup = cur.fetchone()[0]
            for i in range(2):
                cur.execute(
                    "INSERT INTO core.players (name, current_club_id, contract_until, market_value_eur, is_active) "
                    "VALUES (%s, %s, %s, 10000000, true) RETURNING id;",
                    (f"Pytest Yukle {i}", kulup, date(2028, 6, 30)),
                )
                idler.append(cur.fetchone()[0])
        conn.commit()
        yield conn, idler
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM hesap.player_events WHERE player_id = ANY(%s);", (idler,))
            cur.execute("DELETE FROM hesap.player_snapshot WHERE player_id = ANY(%s);", (idler,))
            cur.execute("DELETE FROM core.players WHERE id = ANY(%s);", (idler,))
            if kulup:
                cur.execute("DELETE FROM core.clubs WHERE id = %s;", (kulup,))
        conn.commit()
        conn.close()


@pytest.mark.db
def test_uret_yeni_fotografi_atlar(oyuncular):
    from briefing.uretici import uret

    conn, (eski_foto, yeni_foto) = oyuncular
    tarama = datetime(2026, 11, 27, 22, 0)
    uret(conn, [eski_foto], date(2026, 11, 25))          # haftalık taramadan önceki fotoğraf
    uret(conn, [yeni_foto], date(2026, 11, 28))          # sunucudaki günlük güncellemeden: taramadan yeni

    with conn.cursor() as cur:
        cur.execute("UPDATE core.players SET market_value_eur = 15000000 WHERE id = ANY(%s);",
                    ([eski_foto, yeni_foto],))
    conn.commit()

    rapor = uret(conn, [eski_foto, yeni_foto], date(2026, 11, 29), atla_yeni_tarih=tarama)

    with conn.cursor() as cur:
        cur.execute("SELECT player_id, type FROM hesap.player_events WHERE player_id = ANY(%s);",
                    ([eski_foto, yeni_foto],))
        olaylar = cur.fetchall()
        cur.execute("SELECT player_id, taken_on, market_value_eur FROM hesap.player_snapshot "
                    "WHERE player_id = ANY(%s) ORDER BY player_id;", ([eski_foto, yeni_foto],))
        fotolar = {r[0]: r[1:] for r in cur.fetchall()}
    conn.commit()

    assert olaylar == [(eski_foto, "value_change")]
    assert fotolar[eski_foto] == (date(2026, 11, 29), 15000000)
    assert fotolar[yeni_foto] == (date(2026, 11, 28), 10000000)      # fotoğrafı bu turda güncellenmedi
    assert rapor["karsilastirilan"] == 1 and rapor["atlanan_oyuncu"] == 1


@pytest.mark.db
def test_uret_ayni_gun_fotografi_de_atlar(oyuncular):
    """Tarama günüyle aynı gün çekilmiş fotoğraf da atlanır (hangisi önce bilinmez; güvenli taraf)."""

    from briefing.uretici import uret

    conn, (pid, _) = oyuncular
    uret(conn, [pid], date(2026, 11, 27))
    with conn.cursor() as cur:
        cur.execute("UPDATE core.players SET market_value_eur = 15000000 WHERE id = %s;", (pid,))
    conn.commit()

    rapor = uret(conn, [pid], date(2026, 11, 29), atla_yeni_tarih=datetime(2026, 11, 27, 22, 0))
    assert rapor["olay"] == 0 and rapor["atlanan_oyuncu"] == 1


@pytest.mark.db
def test_uret_tarama_gunu_istanbul_saatiyle(oyuncular):
    """Tarama 27 Kasım 01:30 (İstanbul) bitti = 26 Kasım 22:30 UTC. Gün İstanbul'a göre 27'dir:
    26'sında çekilmiş fotoğraf karşılaştırılır, 27'sinde çekilmiş atlanır."""

    from briefing.uretici import uret

    conn, (onceki_gun, ayni_gun) = oyuncular
    uret(conn, [onceki_gun], date(2026, 11, 26))
    uret(conn, [ayni_gun], date(2026, 11, 27))
    with conn.cursor() as cur:
        cur.execute("UPDATE core.players SET market_value_eur = 15000000 WHERE id = ANY(%s);",
                    ([onceki_gun, ayni_gun],))
    conn.commit()

    utc = datetime.fromisoformat("2026-11-26T22:30:00+00:00")
    assert utc == datetime.fromisoformat("2026-11-27T01:30:00+03:00")
    rapor = uret(conn, [onceki_gun, ayni_gun], date(2026, 11, 29), atla_yeni_tarih=utc)

    with conn.cursor() as cur:
        cur.execute("SELECT player_id FROM hesap.player_events WHERE player_id = ANY(%s);",
                    ([onceki_gun, ayni_gun],))
        olaylar = [r[0] for r in cur.fetchall()]
    conn.commit()
    assert olaylar == [onceki_gun] and rapor["atlanan_oyuncu"] == 1
