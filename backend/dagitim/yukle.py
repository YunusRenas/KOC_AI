"""Haftalık paketi sunucuda yükler (backend konteynerinde, deploy/yukle.sh çağırır).

Kullanım:  python -m dagitim.yukle <paket_dizini> [--migrations <klasör>]   paketi yükle
           python -m dagitim.yukle --kod-onayla <paket_dizini>    kod kurulduktan sonra son_manifest'e kod_commit yaz
           python -m dagitim.yukle --hata "<adım: ileti>" [--degisim-sonrasi] <paket_dizini>
                                                                  yukle.sh'in bir adımı başarısız: gönderim kaydı

--migrations: pakette kod.tar.gz varsa yukle.sh arşivi ana makinede (konteynere bağlı olmayan bir klasörde)
açar ve yalnız migrations klasörünü konteynerin içine (/tmp) kopyalayıp verir; seviye denetimi çalışan (eski)
konteynerin değil, kurulacak kodun seviyesiyle yapılır (yoksa yeni bir core migration'ı ve onu bekleyen kod
hiç yüklenemezdi).

--hata: yukle.sh'in değişimden önceki (derleme vb.) ya da sonraki (konteyner başlatma, hesap geçişi, kod onayı,
olay üretimi) adımlarından biri başarısız olursa Sistem sayfasında görünsün diye hesap.calisma'ya yazar.
Değişimden önce: yeni 'failed' kaydı (canlı veri değişmedi). --degisim-sonrasi: bu paketin değişim kaydı
'partial' olur ve ileti mesajına eklenir (veri yüklendi, sonraki adım eksik kaldı).

Adımlar:
  0. paket denetimi: manifest, core.dump, dosyaların ve modellerin sha256'sı, yolların paket dışına çıkmaması
  1. ara veritabanı (koc_yukleme; yoksa oluşturulur): pg_restore core.dump -> core'u core_yeni'ye adlandır ->
     pg_dump -n core_yeni -> canlıda pg_restore (canlı core'a dokunulmaz)
  2. denetim: core_yeni sayımları = manifest sayımları (> 0); core_seviyesi(core_yeni) = manifest = kod;
     gövdesinde core_yeni adı geçen fonksiyon yok
  3. dosyalar ve modeller hedef klasörlerinde '<ad>.yeni' adına kopyalanır ve sha256'ları denetlenir
  4. tek işlemde core -> core_eski, core_yeni -> core (lock_timeout 10s); aynı işlemde eski core'a başka
     şemadan bağlı nesne var mı denetlenir (varsa geri alınır); sonra core_eski silinir
  5. hazırlanan dosyalar yalnız os.replace ile yerine konur
  6. son_manifest.json güncellenir (ev tarafı gonder.py sonraki gönderimde okur)
Herhangi bir adım (1–4) hatasında core_yeni, '.yeni' dosyaları ve ara veritabanı temizlenir, canlı core
ve canlı dosyalar aynen kalır. CLI hesap.calisma'ya tur='gonderim' kaydı yazar; hata olursa 'failed' +
mesaj, çıkış kodu 1.

core şemasındaki fonksiyon denetimi (2026-11-28): tek fonksiyon core.search_norm(text). Gövdesi yalnız
public.unaccent'e açıkça bakar, core'a bakmaz; core.players.search_name üretilmiş sütunu ona OID ile
bağlıdır. Şema adlandırma gövde metnini değiştirmez, OID bağlarını korur: değişimden sonra doğru çalışır
(CREATE OR REPLACE gerekmez). Gövdesinde 'core.' geçen bir fonksiyon eklenirse o da doğru kalır
(değişimden sonra 'core' yine yeni şemadır); yalnız gövdede 'core_yeni.' geçmesi bozar -> denetim reddeder.
Sütun varsayılanları dizilere (nextval(...::regclass)) OID ile bağlı, dizi sahipliği de restore ile
gelir; adlandırma ikisini de etkilemez.
"""

import argparse
import json
import logging
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import parse_dsn

import migrate
from dagitim import ayar, paket
from ingest.paths import DATA_LAKE
from ml.common import MODEL_DIR


logger = logging.getLogger(__name__)

SAYIM_TABLOLARI = ("players", "clubs", "competitions", "player_matches")
DUMP_SEMASI = "core"                 # evde alınan dump'taki şema adı
ARA_DUMP = "core_yeni.dump"
HAZIRLIK_EKI = ".yeni"               # yerine konmayı bekleyen dosyalar: <ad>.yeni (aynı klasörde)
KILIT_SURESI = "10s"                 # canlı sorguları bundan uzun bekletmez; dolarsa temiz hata
ESKI_SILME_KILIT_SURESI = "60s"
ZAMAN_ASIMI_PG = 3600
BAGIMLILIK_SERBEST = ("pg_toast", "pg_catalog")

# Değişimden sonra bilinen fonksiyon doğru çalışıyor mu: (fonksiyon, girdi, beklenen)
ISLEV_DENEMELERI = (("search_norm", "Đorđe Ilıç", "djordje ilic"),)


def _ad(ad):
    return sql.Identifier(ad)


def _sifreli_ortam():
    from app_config import AppConfig

    return {**os.environ, "PGPASSWORD": AppConfig.DB_PASSWORD or ""}   # şifre komut satırına/loga girmez


def _baglan(dsn, **degisen):
    from app_config import AppConfig

    return psycopg2.connect(dsn, password=AppConfig.DB_PASSWORD or "", **degisen)


def _hedef(parametreler):
    return ["-h", parametreler["host"], "-p", str(parametreler["port"]), "-U", parametreler["user"],
            "-d", parametreler["dbname"]]


# ---------------------------------------------------------------- paket denetimi

def _guvenli_yol(kok, gorece):
    """Manifest'teki göreli yolu köke bağlar; mutlak yol, '..' ya da ters bölü reddedilir."""

    parcalar = PurePosixPath(gorece).parts if gorece else ()
    if not parcalar or "\\" in gorece or gorece.startswith("/") or ".." in parcalar or ":" in parcalar[0]:
        raise ValueError(f"geçersiz yol: {gorece!r}")
    return Path(kok).joinpath(*parcalar)


def _model_dosyalari(paket_dizini):
    """Paketteki (değişmiş) modeller: [(model klasörüne göre posix yol, Path)]."""

    kok = paket_dizini / "modeller"
    if not kok.is_dir():
        return []
    return [(y.relative_to(kok).as_posix(), y) for y in sorted(kok.rglob("*")) if y.is_file()]


def _paketi_dogrula(paket_dizini, manifest):
    eksik = [a for a in ("core_seviyesi", "sayimlar", "dosyalar", "modeller") if a not in manifest]
    if eksik:
        raise ValueError(f"manifest eksik alan: {', '.join(eksik)}")
    if not (paket_dizini / "core.dump").is_file():
        raise ValueError("pakette core.dump yok")

    for gorece, beklenen in manifest["dosyalar"].items():
        yol = _guvenli_yol(paket_dizini / "dosyalar", gorece)
        if not yol.is_file() or paket.sha256(yol) != beklenen:
            raise ValueError(f"sha256 uyuşmuyor ya da dosya yok: dosyalar/{gorece}")

    for gorece, yol in _model_dosyalari(paket_dizini):
        _guvenli_yol(paket_dizini / "modeller", gorece)
        if manifest["modeller"].get(gorece) != paket.sha256(yol):
            raise ValueError(f"sha256 uyuşmuyor ya da manifest'te yok: modeller/{gorece}")


# ---------------------------------------------------------------- ara veritabanı

def _scratch_hazirla(scratch_dsn, yeni, uzantilar):
    """Ara veritabanını yoksa oluşturur, eski kalıntıları siler, canlıdaki uzantıları kurar
    (dump yalnız core şemasıdır; unaccent / pg_trgm gibi uzantılar ona dahil değil)."""

    ad = parse_dsn(scratch_dsn)["dbname"]
    yonetim = _baglan(scratch_dsn, dbname="postgres")
    try:
        yonetim.autocommit = True
        with yonetim.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (ad,))
            if not cur.fetchone():
                cur.execute(sql.SQL("CREATE DATABASE {};").format(_ad(ad)))
                logger.info("Ara veritabanı oluşturuldu: %s", ad)
    finally:
        yonetim.close()

    conn = _baglan(scratch_dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {}, {} CASCADE;").format(_ad(DUMP_SEMASI), _ad(yeni)))
            for uzanti, sema in uzantilar:
                cur.execute(sql.SQL("CREATE EXTENSION IF NOT EXISTS {} SCHEMA {};").format(_ad(uzanti), _ad(sema)))
        conn.commit()
    finally:
        conn.close()


def _scratch_adlandir(scratch_dsn, yeni):
    conn = _baglan(scratch_dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {};").format(_ad(DUMP_SEMASI), _ad(yeni)))
        conn.commit()
    finally:
        conn.close()


def _scratch_temizle(scratch_dsn, yeni):
    """Ara veritabanındaki şemaları siler; hata asıl hatayı örtmesin diye yalnız uyarı yazar."""

    try:
        conn = _baglan(scratch_dsn)
    except psycopg2.Error as hata:
        logger.warning("Ara veritabanına bağlanılamadı, temizlenmedi: %s", hata)
        return
    try:
        with conn.cursor() as cur:
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {}, {} CASCADE;").format(_ad(DUMP_SEMASI), _ad(yeni)))
        conn.commit()
    except psycopg2.Error as hata:
        logger.warning("Ara veritabanı temizlenemedi: %s", hata)
    finally:
        conn.close()


# ---------------------------------------------------------------- denetim ve değişim

def _sema_sil(conn, sema, kilit=KILIT_SURESI):
    """Kilit beklemesi sınırlı: şemayı kullanan uzun bir sorgu varsa asılı kalmak yerine hata verir."""

    with conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = %s;", (kilit,))
        cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE;").format(_ad(sema)))
    conn.commit()


def _dis_bagimlilar(cur, sema):
    """Şemadaki nesnelere (tablo, dizi, fonksiyon, tip, şemanın kendisi) bağlı olup şema dışında kalan
    nesneler (pg_toast / pg_catalog hariç). Değişimden sonra bunlar eski şemaya bağlı kalır ve
    'DROP SCHEMA ... CASCADE' onları sessizce silerdi. Varsayılan değer, kural (görünüm), tetikleyici ve
    politikanın kendi şeması olmadığından bağlı oldukları tablonun şeması alınır; şeması bulunamayan
    nesne de dışarıda sayılır."""

    cur.execute(
        """
        WITH bagli AS (
            SELECT d.classid, d.objid, d.objsubid FROM pg_depend d
            WHERE (d.refclassid = 'pg_class'::regclass
                   AND d.refobjid IN (SELECT oid FROM pg_class WHERE relnamespace = %(s)s::regnamespace))
               OR (d.refclassid = 'pg_proc'::regclass
                   AND d.refobjid IN (SELECT oid FROM pg_proc WHERE pronamespace = %(s)s::regnamespace))
               OR (d.refclassid = 'pg_type'::regclass
                   AND d.refobjid IN (SELECT oid FROM pg_type WHERE typnamespace = %(s)s::regnamespace))
               OR (d.refclassid = 'pg_namespace'::regclass AND d.refobjid = %(s)s::regnamespace)
        )
        SELECT DISTINCT o.type || ' ' || o.identity FROM bagli b
        CROSS JOIN LATERAL pg_identify_object(b.classid, b.objid, b.objsubid) o
        CROSS JOIN LATERAL (SELECT COALESCE(
            o.schema,
            (SELECT c.relnamespace::regnamespace::text FROM pg_attrdef a JOIN pg_class c ON c.oid = a.adrelid
             WHERE b.classid = 'pg_attrdef'::regclass AND a.oid = b.objid),
            (SELECT c.relnamespace::regnamespace::text FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class
             WHERE b.classid = 'pg_rewrite'::regclass AND r.oid = b.objid),
            (SELECT c.relnamespace::regnamespace::text FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
             WHERE b.classid = 'pg_trigger'::regclass AND t.oid = b.objid),
            (SELECT c.relnamespace::regnamespace::text FROM pg_policy p JOIN pg_class c ON c.oid = p.polrelid
             WHERE b.classid = 'pg_policy'::regclass AND p.oid = b.objid)
        ) AS ad) n
        WHERE n.ad IS DISTINCT FROM %(s)s AND COALESCE(n.ad, '') NOT IN %(serbest)s
        ORDER BY 1;
        """,
        {"s": sema, "serbest": BAGIMLILIK_SERBEST},
    )
    return [r[0] for r in cur.fetchall()]


def _denetle(cur, manifest, canli="core", yeni="core_yeni", migrations=None):
    """Yeni şema değişime hazır mı; değilse ValueError. migrations: kurulacak kodun migration klasörü."""

    sayimlar = {}
    for tablo in SAYIM_TABLOLARI:
        cur.execute(sql.SQL("SELECT count(*) FROM {}.{};").format(_ad(yeni), _ad(tablo)))
        sayimlar[tablo] = cur.fetchone()[0]
    beklenen = {t: (manifest.get("sayimlar") or {}).get(t) for t in SAYIM_TABLOLARI}
    if sayimlar != beklenen:
        raise ValueError(f"sayim_uyumsuz: {yeni}={sayimlar} manifest={beklenen}")
    if min(sayimlar.values()) <= 0:
        raise ValueError(f"sayim_bos: {yeni}={sayimlar}")

    sema_seviyesi = migrate.core_seviyesi(cur, yeni)
    manifest_seviyesi = manifest.get("core_seviyesi")
    kod_seviyesi = migrate.kod_core_seviyesi(Path(migrations)) if migrations else migrate.kod_core_seviyesi()
    if sema_seviyesi is None or not sema_seviyesi == manifest_seviyesi == kod_seviyesi:
        raise ValueError(f"core_seviyesi_uyumsuz: {yeni}={sema_seviyesi} manifest={manifest_seviyesi} "
                         f"kod={kod_seviyesi}")

    cur.execute("SELECT p.proname, p.prosrc FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = %s ORDER BY 1;", (yeni,))
    islevler = cur.fetchall()
    gecici_ada_bakan = [ad for ad, govde in islevler
                        if re.search(rf'(?<!\w)"?{re.escape(yeni)}"?\s*\.', govde or "", re.IGNORECASE)]
    if gecici_ada_bakan:
        raise ValueError(f"fonksiyon_sema_adi: gövdesinde '{yeni}.' geçen fonksiyonlar değişimden sonra "
                         f"var olmayan şemaya bakar: {', '.join(gecici_ada_bakan)}")

    return {"sayimlar": sayimlar, "core_seviyesi": sema_seviyesi, "fonksiyon": [ad for ad, _ in islevler]}


def _islevleri_dene(cur, sema):
    """Değişim işleminin içinde (commit'ten önce) bilinen fonksiyonları yeni adıyla çağırır."""

    for islev, girdi, beklenen in ISLEV_DENEMELERI:
        cur.execute("SELECT to_regprocedure(%s) IS NOT NULL;", (f'"{sema}".{islev}(text)',))
        if not cur.fetchone()[0]:
            continue
        cur.execute(sql.SQL("SELECT {}.{}(%s);").format(_ad(sema), _ad(islev)), (girdi,))
        sonuc = cur.fetchone()[0]
        if sonuc != beklenen:
            raise ValueError(f"fonksiyon_denemesi: {sema}.{islev}({girdi!r}) = {sonuc!r}, beklenen {beklenen!r}")


def _degistir(conn, canli="core", yeni="core_yeni"):
    """Tek işlemde canli -> canli_eski, yeni -> canli; ardından canli_eski silinir.

    Dış bağımlılık denetimi aynı işlemin içinde (adlandırmalardan sonra, commit'ten önce) yapılır;
    denetimle değişim arasında araya girecek nesne kalmaz. İşlem başarısız olursa geri alınır: canlı
    şema eski adıyla ve içeriğiyle kalır."""

    eski = f"{canli}_eski"
    try:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL lock_timeout = %s;", (KILIT_SURESI,))
            cur.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {};").format(_ad(canli), _ad(eski)))
            cur.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {};").format(_ad(yeni), _ad(canli)))
            dis = _dis_bagimlilar(cur, eski)
            if dis:
                raise ValueError(f"dis_bagimlilik: {canli} şemasına başka şemadan bağlı nesneler var "
                                 f"(eski şemayla silinirlerdi): {', '.join(dis)}")
            _islevleri_dene(cur, canli)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    logger.info("Şema değişimi tamam: %s -> %s, %s -> %s", canli, eski, yeni, canli)

    # Değişim kalıcı: eski şemanın silinmesi başarısızsa yalnız uyarı (sonraki yükleme baştan siler)
    try:
        _sema_sil(conn, eski, ESKI_SILME_KILIT_SURESI)
    except psycopg2.Error as hata:
        conn.rollback()
        logger.warning("%s silinemedi (sonraki yüklemede silinir): %s", eski, hata)


# ---------------------------------------------------------------- dosyalar ve son manifest

def _kopyala(kaynak, hedef):
    shutil.copyfile(kaynak, hedef)


def _hazirlananlari_sil(hazir):
    for gecici, _ in hazir:
        Path(gecici).unlink(missing_ok=True)


def _dosyalari_hazirla(paket_dizini, manifest, data_lake, model_dir):
    """Dosyaları data_lake'te, pakette olan (değişmiş) modelleri model klasöründe hedefin yanına
    '<ad>.yeni' olarak kopyalar ve kopyanın sha256'sını manifest'le denetler. [(geçici, hedef)] döner;
    hata olursa o ana kadar hazırlananları siler."""

    isler = [(_guvenli_yol(paket_dizini / "dosyalar", g), _guvenli_yol(data_lake, g), manifest["dosyalar"][g])
             for g in manifest.get("dosyalar", {})]
    isler += [(kaynak, _guvenli_yol(model_dir, g), manifest["modeller"].get(g))
              for g, kaynak in _model_dosyalari(paket_dizini)]

    hazir = []
    try:
        for kaynak, hedef, beklenen in isler:
            gecici = hedef.with_name(hedef.name + HAZIRLIK_EKI)
            hazir.append((gecici, hedef))
            hedef.parent.mkdir(parents=True, exist_ok=True)
            _kopyala(kaynak, gecici)
            if paket.sha256(gecici) != beklenen:
                raise ValueError(f"sha256 uyuşmuyor (hazırlanan kopya): {gecici}")
    except BaseException:
        _hazirlananlari_sil(hazir)
        raise
    return hazir


def _dosyalari_uygula(hazir):
    """Değişimden sonra: yalnız yeniden adlandırma (aynı klasör, atomik)."""

    for gecici, hedef in hazir:
        os.replace(gecici, hedef)


def _atomik_yaz(hedef, metin):
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(f".{hedef.name}.{os.getpid()}{HAZIRLIK_EKI}")
    try:
        gecici.write_text(metin, encoding="utf-8")
        os.replace(gecici, hedef)
    except BaseException:
        gecici.unlink(missing_ok=True)
        raise


def _json_oku(yol):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _son_manifesti_yaz(manifest, kod_bekliyor):
    """Pakette kod varsa kod henüz kurulmadı: kod_commit sunucuda çalışan sürüm olarak kalır,
    kod kurulunca --kod-onayla yenisini yazar (yoksa ev tarafı kodu bir daha göndermezdi)."""

    yol = ayar.son_manifest_yolu()
    icerik = {**manifest, "yuklendi": datetime.now().astimezone().isoformat(timespec="seconds")}
    if kod_bekliyor:
        icerik["kod_commit"] = (_json_oku(yol) or {}).get("kod_commit")
        icerik["kod_bekleyen"] = manifest.get("kod_commit")
    _atomik_yaz(yol, json.dumps(icerik, indent=2, ensure_ascii=False))


def kod_onayla(paket_dizini):
    manifest = json.loads((Path(paket_dizini) / "manifest.json").read_text(encoding="utf-8"))
    yol = ayar.son_manifest_yolu()
    son = _json_oku(yol)
    if not son or son.get("olusturma") != manifest.get("olusturma"):
        raise ValueError("son_manifest.json bu pakete ait değil; kod onaylanmadı")
    son["kod_commit"] = manifest.get("kod_commit")
    son.pop("kod_bekleyen", None)
    _atomik_yaz(yol, json.dumps(son, indent=2, ensure_ascii=False))
    logger.info("Kod onaylandı: %s", son["kod_commit"])


# ---------------------------------------------------------------- yukle.sh adım hataları

def hata_kaydet(conn, paket_adi, ileti, degisim_sonrasi=False):
    """yukle.sh adım hatasını gönderim kaydına yazar; yazılan/güncellenen kaydın id'sini döndürür."""

    from psycopg2.extras import Json

    ileti = (ileti or "bilinmeyen adım hatası").strip()[:1000]
    with conn.cursor() as cur:
        if degisim_sonrasi:
            cur.execute(
                """
                UPDATE hesap.calisma SET durum = 'partial', bitti = now(),
                       mesaj = left(coalesce(mesaj || ' | ', '') || %s, 1000)
                WHERE id = (SELECT id FROM hesap.calisma
                            WHERE tur = 'gonderim' AND ayrinti->>'paket' = %s ORDER BY id DESC LIMIT 1)
                RETURNING id;
                """,
                (ileti, paket_adi),
            )
            satir = cur.fetchone()
            if satir:
                conn.commit()
                return satir[0]
        cur.execute(
            "INSERT INTO hesap.calisma (tur, durum, bitti, mesaj, ayrinti) VALUES ('gonderim', %s, now(), %s, %s) "
            "RETURNING id;",
            ("partial" if degisim_sonrasi else "failed", ileti, Json({"paket": paket_adi})),
        )
        kimlik = cur.fetchone()[0]
    conn.commit()
    return kimlik


# ---------------------------------------------------------------- yükleme

def yukle(paket_dizini, conn_canli, scratch_dsn, calistir=paket.calistir, canli="core", yeni="core_yeni",
          migrations=None):
    """Paketi yükler, rapor döndürür. Hata (1–4. adım) canlı şemayı ve dosyaları aynen bırakır ve yükseltilir."""

    paket_dizini = Path(paket_dizini)
    eski = f"{canli}_eski"
    if len({canli, yeni, eski}) != 3:
        raise ValueError("şema adları farklı olmalı")
    if migrations is not None and not Path(migrations).is_dir():
        raise ValueError(f"migrations klasörü yok: {migrations}")

    manifest = json.loads((paket_dizini / "manifest.json").read_text(encoding="utf-8"))
    _paketi_dogrula(paket_dizini, manifest)

    canli_hedef = conn_canli.get_dsn_parameters()
    scratch_hedef = parse_dsn(scratch_dsn)
    if scratch_hedef["dbname"] == canli_hedef["dbname"]:
        raise ValueError("ara veritabanı canlı veritabanıyla aynı olamaz")
    ortam = _sifreli_ortam()
    ara_dump = paket_dizini / ARA_DUMP

    with conn_canli.cursor() as cur:
        cur.execute("SELECT extname, extnamespace::regnamespace::text FROM pg_extension "
                    "WHERE extname <> 'plpgsql' ORDER BY 1;")
        uzantilar = cur.fetchall()
    conn_canli.commit()
    _sema_sil(conn_canli, yeni)          # önceki yarım yüklemeden kalmış olabilir
    _sema_sil(conn_canli, eski)          # önceki yüklemede silinememiş olabilir

    hazir = []
    try:
        logger.info("Ara veritabanına restore: %s", scratch_hedef["dbname"])
        _scratch_hazirla(scratch_dsn, yeni, uzantilar)
        calistir([ayar.pg_restore_yolu(), *_hedef(scratch_hedef), "--no-owner", "--no-privileges",
                  "--single-transaction", paket_dizini / "core.dump"], env=ortam, timeout=ZAMAN_ASIMI_PG)
        _scratch_adlandir(scratch_dsn, yeni)
        calistir([ayar.pg_dump_yolu(), *_hedef(scratch_hedef), "-n", yeni, "-Fc", "-Z", "1", "-f", ara_dump],
                 env=ortam, timeout=ZAMAN_ASIMI_PG)

        logger.info("Canlı veritabanına %s olarak restore", yeni)
        calistir([ayar.pg_restore_yolu(), *_hedef(canli_hedef), "--no-owner", "--no-privileges",
                  "--single-transaction", ara_dump], env=ortam, timeout=ZAMAN_ASIMI_PG)

        with conn_canli.cursor() as cur:
            denetim = _denetle(cur, manifest, canli=canli, yeni=yeni, migrations=migrations)
        conn_canli.commit()
        logger.info("Denetim tamam: %s", denetim)

        hazir = _dosyalari_hazirla(paket_dizini, manifest, DATA_LAKE, MODEL_DIR)
        logger.info("Dosyalar hazırlandı: %d", len(hazir))

        _degistir(conn_canli, canli=canli, yeni=yeni)
    except BaseException:
        conn_canli.rollback()
        _hazirlananlari_sil(hazir)
        try:
            _sema_sil(conn_canli, yeni)
        except psycopg2.Error as hata:
            conn_canli.rollback()
            logger.warning("%s silinemedi: %s", yeni, hata)
        raise
    finally:
        _scratch_temizle(scratch_dsn, yeni)
        ara_dump.unlink(missing_ok=True)

    _dosyalari_uygula(hazir)
    dosya = len(manifest.get("dosyalar", {}))
    model = len(hazir) - dosya
    logger.info("Dosyalar yerine kondu: %d dosya, %d model", dosya, model)

    kod_bekliyor = (paket_dizini / "kod.tar.gz").is_file()
    _son_manifesti_yaz(manifest, kod_bekliyor)

    return {"paket": paket_dizini.name, "sayimlar": denetim["sayimlar"], "core_seviyesi": denetim["core_seviyesi"],
            "dosya": dosya, "model": model, "kod_bekliyor": kod_bekliyor}


def _argumanlar(argv):
    ayristirici = argparse.ArgumentParser(prog="python -m dagitim.yukle", description="Haftalık paketi yükler.")
    ayristirici.add_argument("paket_dizini", type=Path)
    ayristirici.add_argument("--migrations", type=Path, default=None,
                             help="kurulacak kodun migrations klasörü (pakette kod.tar.gz varsa)")
    ayristirici.add_argument("--kod-onayla", action="store_true",
                             help="kod kuruldu: son_manifest.json'a paketin kod_commit'ini yaz")
    ayristirici.add_argument("--hata", default=None, metavar="ILETI",
                             help="yukle.sh adımı başarısız: gönderim kaydına yaz")
    ayristirici.add_argument("--degisim-sonrasi", action="store_true",
                             help="--hata ile: core değişimi yapılmıştı (kayıt 'partial' olur)")
    return ayristirici.parse_args(argv)


def main(argv=None):
    argumanlar = _argumanlar(list(sys.argv[1:] if argv is None else argv))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    paket_dizini = argumanlar.paket_dizini

    if argumanlar.kod_onayla:
        try:
            kod_onayla(paket_dizini)
            return 0
        except Exception:
            logger.exception("Kod onaylanamadı")
            return 1

    from db import get_connection
    from hesap import calisma

    if argumanlar.hata is not None:
        conn = get_connection()
        try:
            hata_kaydet(conn, paket_dizini.name, argumanlar.hata, argumanlar.degisim_sonrasi)
            logger.error("Gönderim adımı başarısız (%s): %s", paket_dizini.name, argumanlar.hata)
            return 0
        except Exception:
            logger.exception("Hata kaydı yazılamadı")
            return 1
        finally:
            conn.close()

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(hashtext('dagitim:yukle'));")
            kilit = cur.fetchone()[0]
        conn.commit()
        if not kilit:
            logger.error("Başka bir yükleme sürüyor")
            return 1
        with calisma.kaydet(conn, "gonderim") as kayit:
            kayit.ayrinti = {"paket": paket_dizini.name}
            rapor = yukle(paket_dizini, conn, ayar.scratch_dsn(), migrations=argumanlar.migrations)
            kayit.ayrinti = rapor
            kayit.mesaj = f"{paket_dizini.name} yüklendi"
        return 0
    except Exception:
        logger.exception("Yükleme başarısız: %s", paket_dizini.name)
        return 1
    finally:
        conn.close()            # oturum kilidi bağlantıyla birlikte bırakılır


if __name__ == "__main__":
    sys.exit(main())
