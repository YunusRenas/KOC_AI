"""Veritabanı migration çalıştırıcı.

migrations/ klasöründeki NNN_ad.sql dosyalarını numara sırasıyla, daha önce
uygulanmamış olanları tek tek ve her birini kendi transaction'ında uygular.

Kullanım:  python migrate.py          (bekleyenleri uygula)
           python migrate.py --durum  (hangileri uygulanmış göster)
"""

import sys
from pathlib import Path

from db import get_connection


MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def migration_dosyalari(klasor=MIGRATIONS_DIR):
    dosyalar = sorted(klasor.glob("[0-9][0-9][0-9]_*.sql"))
    numaralar = [d.name[:3] for d in dosyalar]

    if len(numaralar) != len(set(numaralar)):
        raise ValueError("Aynı numaralı iki migration dosyası var.")

    return dosyalar


def _tabloyu_hazirla(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS public.schema_migrations (
            version     TEXT PRIMARY KEY,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        """
    )


def uygulananlar(cursor):
    cursor.execute("SELECT version FROM public.schema_migrations;")
    return {satir[0] for satir in cursor.fetchall()}


def migrate(conn, klasor=MIGRATIONS_DIR):
    with conn.cursor() as cursor:
        _tabloyu_hazirla(cursor)
    conn.commit()

    with conn.cursor() as cursor:
        yapilmis = uygulananlar(cursor)

    yeni = []

    for dosya in migration_dosyalari(klasor):
        surum = dosya.stem

        if surum in yapilmis:
            continue

        try:
            with conn.cursor() as cursor:
                cursor.execute(dosya.read_text(encoding="utf-8"))
                cursor.execute(
                    "INSERT INTO public.schema_migrations (version) VALUES (%s);", (surum,)
                )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

        yeni.append(surum)

    return yeni


def main():
    conn = get_connection()

    try:
        if "--durum" in sys.argv:
            with conn.cursor() as cursor:
                _tabloyu_hazirla(cursor)
                yapilmis = uygulananlar(cursor)
            conn.commit()

            for dosya in migration_dosyalari():
                isaret = "✓" if dosya.stem in yapilmis else "·"
                print(f"{isaret} {dosya.stem}")
            return

        yeni = migrate(conn)
        print("Uygulanan: " + (", ".join(yeni) if yeni else "yok (veritabanı güncel)"))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
