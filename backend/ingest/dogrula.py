"""Aşama 2 doğrulama raporu.

Kullanım:  python -m ingest.dogrula

Plan doğrulama maddelerini kontrol eder:
  1. Her ligde makul sayıda aktif oyuncu var mı (kulüp başına ~18-45)
  2. Bilinen emekliler aktif görünmüyor mu (+ Kaggle 'son sezon' ölçütünün yanıltıcılığı)
  3. Kaynaklar arası eşleşme oranı (FotMob ↔ Transfermarkt)
  4. Veri tazeliği (son başarılı çalışmalar) ve hatalı çalışmalar
  5. Sakatlık ve sezon istatistiği kapsamı
Her madde GEÇTİ / UYARI / KALDI olarak işaretlenir.
"""

import duckdb

from db import get_connection
from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR


KULUP_BASI_MIN, KULUP_BASI_MAX = 18, 45
MIN_ESLESME_ORANI = 0.75


def _isaret(durum):
    return {"ok": "GEÇTİ ", "warn": "UYARI ", "fail": "KALDI "}[durum]


def lig_kapsami(cur):
    cur.execute(
        """
        SELECT c.key, count(DISTINCT cl.id) AS kulup,
               count(DISTINCT p.id) FILTER (WHERE p.is_active) AS aktif,
               count(DISTINCT p.id) FILTER (WHERE p.fotmob_id IS NOT NULL) AS fm,
               count(DISTINCT p.id) FILTER (WHERE p.tm_id IS NOT NULL AND p.fotmob_id IS NOT NULL) AS eslesen,
               count(DISTINCT i.player_id) AS sakatlik_kayitli,
               count(DISTINCT s.player_id) AS istatistikli
        FROM core.competitions c
        LEFT JOIN core.clubs cl ON cl.competition_key = c.key
        LEFT JOIN core.players p ON p.current_club_id = cl.id
        LEFT JOIN core.player_injuries i ON i.player_id = p.id
        LEFT JOIN core.player_season_stats s ON s.player_id = p.id AND s.source = 'fotmob'
        GROUP BY c.key;
        """
    )
    return {r[0]: dict(zip(("kulup", "aktif", "fm", "eslesen", "sakatlik", "istatistik"), r[1:]))
            for r in cur.fetchall()}


# Kesin emekli, tanınmış oyuncular: hiçbiri aktif görünmemeli
BILINEN_EMEKLILER = [
    "Miroslav Klose", "Steven Gerrard", "Andrea Pirlo", "Arjen Robben", "Xavi Hernández",
    "Wesley Sneijder", "Frank Lampard", "Didier Drogba", "Bastian Schweinsteiger", "Hakan Şükür",
]


def emekli_kontrolu(cur):
    """1) Bilinen emekliler aktif görünmemeli.
    2) Bilgi: Kaggle'a göre 'emekli' (son sezon ≤2022) ama güncel kadroda olan oyuncular.
       Bunlar çoğunlukla Kaggle'ın kapsamadığı liglere geçmiş aktif oyunculardır; Kaggle
       last_season'ı tek başına emeklilik ölçütü olarak kullanmanın neden yanlış olduğunu gösterir.
    """

    cur.execute(
        "SELECT name FROM core.players WHERE is_active AND search_name = ANY("
        "  SELECT core.search_norm(x) FROM unnest(%s::text[]) AS x);",
        (BILINEN_EMEKLILER,),
    )
    aktif_emekliler = [r[0] for r in cur.fetchall()]

    yol = (PARQUET_DIR / "kaggle_tm" / "players.parquet").as_posix()
    eski_idler = [r[0] for r in duckdb.sql(
        f"SELECT player_id FROM '{yol}' WHERE last_season <= 2022").fetchall()]

    cur.execute(
        """
        SELECT p.name, cl.name, cl.competition_key
        FROM core.players p
        JOIN core.clubs cl ON cl.id = p.current_club_id
        WHERE p.is_active AND p.tm_id = ANY(%s)
        ORDER BY p.name;
        """,
        (eski_idler,),
    )

    return aktif_emekliler, cur.fetchall()


def tazelik(cur):
    cur.execute(
        """
        SELECT source, job, scope, status, finished_at
        FROM (SELECT DISTINCT ON (source, job, scope) *
              FROM core.ingest_runs ORDER BY source, job, scope, started_at DESC) son
        WHERE status IN ('failed', 'aborted', 'partial')
        ORDER BY source, job, scope;
        """
    )
    return cur.fetchall()


def main():
    conn = get_connection()
    sonuclar = []

    try:
        with conn.cursor() as cur:
            kapsam = lig_kapsami(cur)
            print("\n== 1. Lig kapsamı ==")
            print(f"{'lig':<6}{'kulüp':>6}{'aktif':>7}{'k.başı':>8}{'eşleşme':>9}{'sakatlık':>10}{'istat.':>8}")

            for lg in LEAGUES:
                k = kapsam.get(lg.key, {})

                if not k or not k["kulup"]:
                    print(f"{lg.key:<6}  — veri yok")
                    sonuclar.append(("warn", f"{lg.key}: veri yok"))
                    continue

                kulup_basi = k["aktif"] / k["kulup"]
                oran = k["eslesen"] / k["fm"] if k["fm"] else None
                print(f"{lg.key:<6}{k['kulup']:>6}{k['aktif']:>7}{kulup_basi:>8.1f}"
                      f"{(f'{oran:.0%}' if oran is not None else '—'):>9}{k['sakatlik']:>10}{k['istatistik']:>8}")

                if not KULUP_BASI_MIN <= kulup_basi <= KULUP_BASI_MAX:
                    sonuclar.append(("warn", f"{lg.key}: kulüp başına {kulup_basi:.1f} aktif oyuncu"))

                if oran is not None and lg.tm_code and oran < MIN_ESLESME_ORANI:
                    sonuclar.append(("warn", f"{lg.key}: eşleşme oranı {oran:.0%}"))

            print("\n== 2. Emekli oyuncu kontrolü ==")
            aktif_emekliler, kaggle_eski = emekli_kontrolu(cur)
            print(f"Bilinen {len(BILINEN_EMEKLILER)} emekliden aktif görünen: {len(aktif_emekliler)} "
                  f"{aktif_emekliler or ''}")
            sonuclar.append(("ok" if not aktif_emekliler else "fail",
                             f"bilinen emekliler aktif görünüyor: {aktif_emekliler}"))

            print(f"Bilgi: Kaggle'a göre emekli ama güncel kadroda olan {len(kaggle_eski)} oyuncu "
                  "(Kaggle'ın kapsamadığı liglere geçmiş aktif oyuncular), örnek:")

            for ad, kulup, lig in kaggle_eski[:5]:
                print(f"    {ad} — {kulup} ({lig})")

            print("\n== 3. Sorunlu son çalışmalar ==")
            sorunlu = tazelik(cur)

            for s in sorunlu:
                print(f"  {s[0]}/{s[1]}/{s[2]}: {s[3]}")
                sonuclar.append(("warn" if s[3] == "partial" else "fail", f"{s[0]}/{s[1]}/{s[2]} → {s[3]}"))

            if not sorunlu:
                print("  yok")
    finally:
        conn.close()

    print("\n== Özet ==")

    for durum, mesaj in sonuclar:
        if durum != "ok":
            print(f"  {_isaret(durum)} {mesaj}")

    kalan = sum(1 for d, _ in sonuclar if d == "fail")
    uyari = sum(1 for d, _ in sonuclar if d == "warn")
    print(f"\nSonuç: {kalan} kaldı, {uyari} uyarı")


if __name__ == "__main__":
    main()
