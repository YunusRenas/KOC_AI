import argparse
import sys

from db import get_connection
from hesap import kullanicilar


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m hesap.cli")
    alt = ap.add_subparsers(dest="komut", required=True)
    g = alt.add_parser("gecici-sifre", help="Kullanıcıya yeni geçici şifre verir ve bir kez yazdırır.")
    g.add_argument("kullanici_adi")
    args = ap.parse_args(argv)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            kullanici = kullanicilar.bul_ad(cur, args.kullanici_adi)
        if kullanici is None:
            print(f"Kullanıcı bulunamadı: {args.kullanici_adi}", file=sys.stderr)
            return 1
        print(kullanicilar.sifre_sifirla(conn, kullanici["id"]))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
