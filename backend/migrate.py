"""Veritabanı migration çalıştırıcı.

migrations/ klasöründeki NNN_ad.sql dosyalarını numara sırasıyla, daha önce
uygulanmamış olanları tek tek ve her birini kendi transaction'ında uygular.

İki iz: dosyanın ilk satırı "-- iz: hesap" ise hesap izi (sunucunun kendi şeması), yoksa core
izi (ev bilgisayarından dump ile gelen veri şeması). Kayıtlar kendi şemalarındaki
schema_migrations tablolarında tutulur; core'unki dump ile birlikte taşınır.

Kullanım:  python migrate.py                (bekleyenleri uygula; KOC_SUNUCU=1 ise yalnız hesap)
           python migrate.py --iz hesap     (yalnız hesap izi)
           python migrate.py --ilk-kurulum  (boş DB: iki iz birden, numara sırasıyla)
           python migrate.py --durum        (hangileri uygulanmış göster)
"""

import sys
from pathlib import Path

from db import get_connection


MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
IZLER = ("core", "hesap")
IZ_BASLIGI = "-- iz: hesap"


def migration_dosyalari(klasor=MIGRATIONS_DIR):
    dosyalar = sorted(klasor.glob("[0-9][0-9][0-9]_*.sql"))
    numaralar = [d.name[:3] for d in dosyalar]

    if len(numaralar) != len(set(numaralar)):
        raise ValueError("Aynı numaralı iki migration dosyası var.")

    return dosyalar


def dosya_izi(dosya):
    """İlk satırı '-- iz: hesap' olan dosya hesap izidir; başlığı olmayan core izidir."""

    with open(dosya, encoding="utf-8") as f:
        ilk = f.readline().strip().lstrip("﻿")
    return "hesap" if ilk == IZ_BASLIGI else "core"


def kod_core_seviyesi(klasor=MIGRATIONS_DIR):
    """Koddaki (klasördeki) en büyük core izi migration sürümü."""

    core = [d.stem for d in migration_dosyalari(klasor) if dosya_izi(d) == "core"]
    return max(core) if core else ""


def _tablo_var_mi(cursor, tablo):
    cursor.execute("SELECT to_regclass(%s) IS NOT NULL;", (tablo,))
    return cursor.fetchone()[0]


def _sema_var_mi(cursor, sema):
    cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = %s);", (sema,))
    return cursor.fetchone()[0]


def _iz_tablosunu_hazirla(cursor, iz):
    """İz tablosunu şema varsa oluşturur; yoksa (boş DB) False döner."""

    if not _sema_var_mi(cursor, iz):
        return False
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {iz}.schema_migrations (
            version     TEXT PRIMARY KEY,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )
    return True


def uygulananlar(cursor, iz):
    if not _tablo_var_mi(cursor, f"{iz}.schema_migrations"):
        return set()
    cursor.execute(f"SELECT version FROM {iz}.schema_migrations;")
    return {satir[0] for satir in cursor.fetchall()}


def core_seviyesi(cursor, sema="core"):
    """O şemadaki (örn. dump'tan gelen core) en büyük core izi sürümü; kayıt yoksa None."""

    if not _tablo_var_mi(cursor, f"{sema}.schema_migrations"):
        return None
    cursor.execute(f"SELECT max(version) FROM {sema}.schema_migrations;")
    return cursor.fetchone()[0]


def _public_kayitlarini_tasi(conn, klasor):
    """Tek seferlik: public.schema_migrations satırlarını iz başlıklarına göre iki iz tablosuna
    kopyalar. Tekrar çalıştırmak zararsızdır; public tablosu silinmez ama artık okunmaz."""

    with conn.cursor() as cursor:
        if not _tablo_var_mi(cursor, "public.schema_migrations"):
            return
        izi = {d.stem: dosya_izi(d) for d in migration_dosyalari(klasor)}
        cursor.execute("SELECT version, applied_at FROM public.schema_migrations;")
        satirlar = cursor.fetchall()

        for iz in IZLER:
            if not _iz_tablosunu_hazirla(cursor, iz):
                continue
            for surum, zaman in satirlar:
                if izi.get(surum) == iz:   # klasörde olmayan sürüm taşınmaz
                    cursor.execute(
                        f"INSERT INTO {iz}.schema_migrations (version, applied_at) VALUES (%s, %s) "
                        f"ON CONFLICT (version) DO NOTHING;", (surum, zaman))
    conn.commit()


def bekleyenler(conn, klasor=MIGRATIONS_DIR, izler=IZLER):
    _public_kayitlarini_tasi(conn, klasor)

    with conn.cursor() as cursor:
        yapilmis = {iz: uygulananlar(cursor, iz) for iz in IZLER}
    conn.commit()

    return [d for d in migration_dosyalari(klasor)
            if dosya_izi(d) in izler and d.stem not in yapilmis[dosya_izi(d)]]


def migrate(conn, klasor=MIGRATIONS_DIR, izler=IZLER):
    yeni = []

    for dosya in bekleyenler(conn, klasor, izler):
        surum, iz = dosya.stem, dosya_izi(dosya)

        try:
            with conn.cursor() as cursor:
                cursor.execute(dosya.read_text(encoding="utf-8"))
                # Şema (örn. 001 ile core) dosyanın kendisince kurulmuş olabilir: iz kaydı sonra yazılır
                _iz_tablosunu_hazirla(cursor, iz)
                cursor.execute(f"INSERT INTO {iz}.schema_migrations (version) VALUES (%s);", (surum,))
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        yeni.append(surum)

    return yeni


def _izleri_sec(argv):
    if "--iz" in argv:
        return (argv[argv.index("--iz") + 1],)
    if "--ilk-kurulum" in argv:
        return IZLER

    from app_config import AppConfig

    return ("hesap",) if AppConfig.KOC_SUNUCU else IZLER


def main():
    conn = get_connection()

    try:
        izler = _izleri_sec(sys.argv)

        if "--durum" in sys.argv:
            bekleyen = {d.stem for d in bekleyenler(conn, izler=izler)}

            for dosya in migration_dosyalari():
                if dosya_izi(dosya) in izler:
                    isaret = "·" if dosya.stem in bekleyen else "✓"
                    print(f"{isaret} {dosya.stem} [{dosya_izi(dosya)}]")
            return

        # Boş DB'de iki iz numara sırasıyla iç içe uygulanır (hesap dosyaları core şemasını bekleyebilir)
        yeni = migrate(conn, izler=izler)
        print("Uygulanan: " + (", ".join(yeni) if yeni else "yok (veritabanı güncel)"))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
