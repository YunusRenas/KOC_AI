"""deploy/yukle.sh: adım sırası, geri alma ve hata kayıtları. docker ve flock sahte (çağrılar kaydedilir);
betik geçici bir sunucu kökünde (deploy/, kod/, veri/gelen/<ad>/) gerçek bash ile çalışır."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest


REPO = Path(__file__).resolve().parents[2]
AD = "20261128_0300"


def _bash():
    if sys.platform == "win32":
        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        return str(git_bash) if git_bash.exists() else None
    return shutil.which("bash")


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash yok")

SAHTE_DOCKER = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$CAGRILAR"
case "$*" in *"tar -xf -"*|*psql*) cat >/dev/null ;; esac
if [[ -n "${HATALI:-}" ]]; then
    while IFS= read -r desen; do
        if [[ -n "$desen" && "$*" == *"$desen"* ]]; then exit 1; fi
    done <<< "$HATALI"
fi
exit 0
"""


def _yaz(yol, metin):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)
    if metin.startswith("#!"):
        yol.chmod(0o755)          # Linux'ta sahte docker/flock ve betikler çalıştırılabilir olmalı


def _kod_arsivi():
    """Yeni kod: deploy betikleri (hazirla.sh zararsız), compose, migrations ve bir işaret dosyası."""

    dosyalar = {
        "deploy/yukle.sh": "#!/usr/bin/env bash\necho yeni-yukle\n",
        "deploy/hazirla.sh": "#!/usr/bin/env bash\nexit 0\n",
        "deploy/yedek.sh": "#!/usr/bin/env bash\necho yeni-yedek\n",
        "deploy/Caddyfile": "yeni-caddy\n",
        "compose.sunucu.yml": "yeni-compose\n",
        "backend/migrations/001_x.sql": "SELECT 1;\n",
        "SURUM": "YENI\n",
    }
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz") as tar:
        for ad, metin in dosyalar.items():
            veri = metin.encode()
            bilgi = tarfile.TarInfo(ad)
            bilgi.size = len(veri)
            tar.addfile(bilgi, io.BytesIO(veri))
    return tampon.getvalue()


@pytest.fixture
def sunucu(tmp_path):
    kok = tmp_path / "kocai"
    betik = (REPO / "deploy" / "yukle.sh").read_text(encoding="utf-8")
    _yaz(kok / "deploy" / "yukle.sh", betik)
    _yaz(kok / "deploy" / "hazirla.sh", "#!/usr/bin/env bash\nexit 0\n")
    _yaz(kok / "deploy" / "yedek.sh", "#!/usr/bin/env bash\necho eski-yedek\n")
    _yaz(kok / "deploy" / "Caddyfile", "eski-caddy\n")
    _yaz(kok / "compose.sunucu.yml", "eski-compose\n")
    _yaz(kok / "kod" / "SURUM", "ESKI\n")
    paket = kok / "veri" / "gelen" / AD
    _yaz(paket / "manifest.json", "{}")
    _yaz(paket / "core.dump", "DUMP")

    sahte = tmp_path / "sahte_bin"
    _yaz(sahte / "docker", SAHTE_DOCKER)
    _yaz(sahte / "flock", "#!/usr/bin/env bash\nexit 0\n")
    return {"kok": kok, "paket": paket, "sahte": sahte, "cagrilar": tmp_path / "cagrilar.txt"}


def _kodlu(s):
    veri = _kod_arsivi()
    (s["paket"] / "kod.tar.gz").write_bytes(veri)
    return hashlib.sha256(veri).hexdigest()


def _calistir(s, *argumanlar, hatali=()):
    ortam = {**os.environ, "CAGRILAR": str(s["cagrilar"]).replace("\\", "/"), "HATALI": "\n".join(hatali)}
    betik = str(s["kok"] / "deploy" / "yukle.sh").replace("\\", "/")
    sahte = str(s["sahte"]).replace("\\", "/")
    on = 'export PATH="$(cygpath -u "$1" 2>/dev/null || echo "$1"):$PATH"; shift; exec bash "$@"'
    sonuc = subprocess.run([BASH, "-c", on, "_", sahte, betik, *argumanlar], env=ortam,
                           capture_output=True, timeout=120)
    cagrilar = s["cagrilar"].read_text(encoding="utf-8").splitlines() if s["cagrilar"].exists() else []
    s["cagrilar"].unlink(missing_ok=True)
    return sonuc.returncode, sonuc.stdout.decode("utf-8", "replace"), cagrilar


def _sira(cagrilar, parca):
    for i, c in enumerate(cagrilar):
        if parca in c:
            return i
    raise AssertionError(f"çağrı yok: {parca!r}\n" + "\n".join(cagrilar))


def _var(cagrilar, parca):
    return any(parca in c for c in cagrilar)


SWAP = f"dagitim.yukle /veri/gelen/{AD} --migrations"


def _degisim_var(cagrilar):
    """core değişimi çağrıldı mı (kodlu ya da kodsuz)."""

    return any(SWAP in x or x.endswith(f"dagitim.yukle /veri/gelen/{AD}") for x in cagrilar)


def test_kodlu_paket_sirasi_ve_basari(sunucu):
    sha = _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD, sha)

    assert kod == 0, cikti
    # derleme değişimden önce; değişimden sonra backend yeniden oluşturulur, yedek -> hesap geçişi -> onay -> olay
    sira = [_sira(c, p) for p in ("build backend web", "tar -xf -", SWAP,
                                   "up -d --no-deps --force-recreate backend", "image prune -f",
                                   "yedek.sh --bir-kez", "migrate.py --iz hesap", "--kod-onayla", "dagitim.olay_sonrasi")]
    assert sira == sorted(sira)
    assert not _var(c, "--hata")
    assert (sunucu["kok"] / "kod" / "SURUM").read_text() == "YENI\n"
    assert (sunucu["kok"] / "compose.sunucu.yml").read_text() == "yeni-compose\n"
    assert not (sunucu["kok"] / "kod.gelen" / AD).exists()
    assert not list((sunucu["kok"] / "deploy").glob("*.eski"))
    # günlük ana makineye özel loglar/ içinde; çağırana da basılır
    assert "yükleme tamam" in (sunucu["kok"] / "loglar" / f"yukle_{AD}.log").read_text(encoding="utf-8")
    assert "yükleme tamam" in cikti
    # kod veri/ (konteynere bağlı) altında açılmaz
    assert not any(p.is_dir() for p in sunucu["paket"].iterdir())


def test_kodsuz_paket_backend_yeniden_baslar(sunucu):
    kod, cikti, c = _calistir(sunucu, AD)

    assert kod == 0, cikti
    assert _degisim_var(c)
    assert _sira(c, f"dagitim.yukle /veri/gelen/{AD}") < _sira(c, "restart backend") < _sira(c, "olay_sonrasi")
    assert not _var(c, "build") and not _var(c, "migrate.py") and not _var(c, "--kod-onayla")


def test_derleme_hatasinda_degisim_yok_kod_geri_konur(sunucu):
    sha = _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD, sha, hatali=["build backend web"])

    assert kod == 1
    assert not _degisim_var(c) and not _var(c, " up ") and not _var(c, "restart")
    assert (sunucu["kok"] / "kod" / "SURUM").read_text() == "ESKI\n"
    assert (sunucu["kok"] / "compose.sunucu.yml").read_text() == "eski-compose\n"
    assert (sunucu["kok"] / "deploy" / "Caddyfile").read_text() == "eski-caddy\n"
    hata = [x for x in c if "--hata" in x]
    assert len(hata) == 1 and "derleme" in hata[0] and "--degisim-sonrasi" not in hata[0]


def test_sha_uyusmazsa_kod_acilmaz(sunucu):
    _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD, "0" * 64)

    assert kod == 1
    assert not _var(c, "build") and not _degisim_var(c)
    assert (sunucu["kok"] / "kod" / "SURUM").read_text() == "ESKI\n"
    assert any("--hata" in x and "sha256" in x for x in c)


def test_kod_var_sha_yoksa_reddedilir(sunucu):
    _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD)

    assert kod == 1
    assert not _var(c, "build") and not _degisim_var(c)
    assert any("--hata" in x and "kod_denetimi" in x for x in c)


def test_degisim_hatasinda_kod_geri_konur_ikinci_kayit_yazilmaz(sunucu):
    sha = _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD, sha, hatali=[SWAP])

    assert kod == 1
    assert (sunucu["kok"] / "kod" / "SURUM").read_text() == "ESKI\n"
    # imaj etiketleri yeni koda aitti: önceki koddan yeniden derlenir; konteynerler değişmez
    assert len([x for x in c if "build backend web" in x]) == 2
    assert not _var(c, " up ") and not _var(c, "restart")
    assert not _var(c, "--hata")          # dagitim.yukle kendi kaydını yazar


def test_degisimden_sonraki_hata_partial_kaydi(sunucu):
    sha = _kodlu(sunucu)
    kod, cikti, c = _calistir(sunucu, AD, sha, hatali=["migrate.py --iz hesap"])

    assert kod == 1
    hata = [x for x in c if "--hata" in x]
    assert len(hata) == 1 and "hesap_gecisi" in hata[0] and "--degisim-sonrasi" in hata[0]
    assert not _var(c, "--kod-onayla") and not _var(c, "olay_sonrasi")
    # değişim yapıldı: kod geri alınmaz
    assert (sunucu["kok"] / "kod" / "SURUM").read_text() == "YENI\n"


def test_yedek_alinamazsa_gecis_uygulanmaz(sunucu):
    sha = _kodlu(sunucu)
    kod, _, c = _calistir(sunucu, AD, sha, hatali=["yedek.sh --bir-kez"])

    assert kod == 1
    assert not _var(c, "migrate.py") and any("hesap_yedegi" in x and "--degisim-sonrasi" in x for x in c)


def test_backend_hata_kaydi_yazamazsa_veritabanina_yazilir(sunucu):
    kod, _, c = _calistir(sunucu, AD, hatali=["olay_sonrasi", "--hata"])

    assert kod == 1
    assert any("exec -T" in x and " db " in x and "psql" in x and "DURUM=partial" in x for x in c)


def test_eksik_paket_failed_kaydi(sunucu):
    (sunucu["paket"] / "core.dump").unlink()
    kod, _, c = _calistir(sunucu, AD)

    assert kod == 1
    assert any("--hata" in x and "paket_eksik" in x for x in c)
    assert not _degisim_var(c)


def test_gecersiz_argumanlar(sunucu):
    assert _calistir(sunucu, "bozuk")[0] == 2
    assert _calistir(sunucu, AD, "ABC")[0] == 2
