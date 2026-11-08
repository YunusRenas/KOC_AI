"""Aşama 2 doğrulama raporu.

Kullanım:  python -m ingest.dogrula

Plan doğrulama maddelerini kontrol eder:
  1. Her ligde makul sayıda aktif oyuncu var mı (kulüp başına ~18-45)
  2. Bilinen emekliler aktif görünmüyor mu (+ Kaggle 'son sezon' ölçütünün yanıltıcılığı)
  3. Kaynaklar arası eşleşme oranı (FotMob ↔ Transfermarkt)
  4. Veri tazeliği (son başarılı çalışmalar) ve hatalı çalışmalar
  5. Sakatlık ve sezon istatistiği kapsamı
  6. Son 12 ay profili (pencere güncel mi, yüzdelikler 0-100 mi)
Her madde GEÇTİ / UYARI / KALDI olarak işaretlenir; kaynağın hiç sunmadığı veriler
(ör. FotMob'un kadro yayınlamadığı takımlar) hata değil BİLGİ olarak gösterilir.

Kulüp başı oyuncu ve eşleşme oranı, sadece FotMob'da olan 21 yaş altı oyuncular
hariç tutularak hesaplanır: FotMob (özellikle Güney Amerika'da) altyapı oyuncularını
A kadroda gösterir, Transfermarkt göstermez; bunların karşılığının olmaması hata değildir.
"""

from datetime import timedelta

import duckdb

from db import get_connection
from features.profile_12m import pencere
from ingest.leagues import LEAGUES
from ingest.paths import PARQUET_DIR


KULUP_BASI_MIN, KULUP_BASI_MAX = 18, 45
MIN_ESLESME_ORANI = 0.75
GENC_YAS = 21
MIN_ISTATISTIK_ESLESME = 0.8


def _isaret(durum):
    return {"ok": "GEÇTİ ", "warn": "UYARI ", "fail": "KALDI ", "info": "BİLGİ "}[durum]


def lig_kapsami(cur):
    cur.execute(
        """
        SELECT c.key, count(DISTINCT cl.id) AS kulup,
               count(DISTINCT p.id) FILTER (WHERE p.is_active) AS aktif,
               count(DISTINCT p.id) FILTER (WHERE p.fotmob_id IS NOT NULL) AS fm,
               count(DISTINCT p.id) FILTER (WHERE p.tm_id IS NOT NULL AND p.fotmob_id IS NOT NULL) AS eslesen,
               count(DISTINCT p.id) FILTER (WHERE p.fotmob_id IS NOT NULL AND p.tm_id IS NULL
                                              AND p.date_of_birth > current_date - %(genc)s) AS fm_genc,
               count(DISTINCT p.id) FILTER (WHERE p.fotmob_id IS NOT NULL AND p.tm_id IS NULL AND p.is_active
                                              AND p.date_of_birth > current_date - %(genc)s) AS fm_genc_aktif,
               count(DISTINCT i.player_id) AS sakatlik_kayitli,
               count(DISTINCT s.player_id) AS istatistikli
        FROM core.competitions c
        LEFT JOIN core.clubs cl ON cl.competition_key = c.key
        LEFT JOIN core.players p ON p.current_club_id = cl.id
        LEFT JOIN core.player_injuries i ON i.player_id = p.id
        LEFT JOIN core.player_season_stats s ON s.player_id = p.id AND s.source = 'fotmob'
        GROUP BY c.key;
        """,
        {"genc": timedelta(days=round(GENC_YAS * 365.25))},
    )
    alanlar = ("kulup", "aktif", "fm", "eslesen", "fm_genc", "fm_genc_aktif", "sakatlik", "istatistik")
    return {r[0]: dict(zip(alanlar, r[1:])) for r in cur.fetchall()}


def lig_degerlendir(key, k, tm_var):
    """Bir ligin kapsam sayıları → kulüp başı, eşleşme oranı, uyarılar."""

    kulup_basi = (k["aktif"] - k["fm_genc_aktif"]) / k["kulup"]
    fm_yetiskin = k["fm"] - k["fm_genc"]
    oran = k["eslesen"] / fm_yetiskin if fm_yetiskin else None
    uyarilar = []

    if not KULUP_BASI_MIN <= kulup_basi <= KULUP_BASI_MAX:
        uyarilar.append(f"{key}: kulüp başına {kulup_basi:.1f} aktif oyuncu")

    if oran is not None and tm_var and oran < MIN_ESLESME_ORANI:
        uyarilar.append(f"{key}: eşleşme oranı {oran:.0%}")

    return {"kulup_basi": kulup_basi, "oran": oran, "uyarilar": uyarilar}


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


def kaynakta_olmayanlar(cur):
    """Son çalışmasında kaynağın sunmadığı öğe olan işler (ör. kadrosu yayınlanmayan takımlar)."""

    cur.execute(
        """
        SELECT source, job, scope, items_ok, items_skipped
        FROM (SELECT DISTINCT ON (source, job, scope) *
              FROM core.ingest_runs ORDER BY source, job, scope, started_at DESC) son
        WHERE items_skipped > 0
        ORDER BY source, job, scope;
        """
    )
    return cur.fetchall()


def kaynakta_olmayanlar_satiri(satir):
    source, job, scope, ok, atlanan = satir
    return f"{source}/{job}/{scope}: {atlanan} öğe kaynakta yok ({ok} ok)"


def mac_istatistik_kapsami(cur):
    """FotMob'lu her lig için en yeni sezonda maç başı istatistik / ısı haritası kapsamı."""

    cur.execute(
        """
        WITH son AS (
            SELECT competition_ref, max(season) AS season
            FROM core.team_matches WHERE source = 'fotmob' GROUP BY competition_ref
        ), maclar AS (
            SELECT t.competition_ref, t.season, t.match_id
            FROM core.team_matches t JOIN son s USING (competition_ref, season)
            WHERE t.source = 'fotmob' GROUP BY 1, 2, 3
        ), ist AS (
            SELECT m.competition_ref, count(DISTINCT m.match_id) AS istatistik_mac,
                   count(*) FILTER (WHERE s.player_id IS NOT NULL)::float / count(*) AS eslesme
            FROM maclar m JOIN core.match_player_stats s
              ON s.source = 'fotmob' AND s.match_id = m.match_id AND s.season = m.season
             AND s.competition_ref = m.competition_ref
            GROUP BY m.competition_ref
        ), isi AS (
            SELECT m.competition_ref, count(DISTINCT m.match_id) AS isi_mac
            FROM maclar m JOIN core.match_player_touches h
              ON h.source = 'fotmob' AND h.match_id = m.match_id AND h.season = m.season
             AND h.competition_ref = m.competition_ref
            GROUP BY m.competition_ref
        )
        SELECT l.competition_ref, l.mac, coalesce(i.istatistik_mac, 0), coalesce(h.isi_mac, 0), i.eslesme
        FROM (SELECT competition_ref, count(*) AS mac FROM maclar GROUP BY competition_ref) l
        LEFT JOIN ist i USING (competition_ref)
        LEFT JOIN isi h USING (competition_ref);
        """
    )
    alanlar = ("mac", "istatistik_mac", "isi_mac", "eslesme")
    sonuc = {r[0]: dict(zip(alanlar, r[1:])) for r in cur.fetchall()}
    return {lg.key: sonuc.get(lg.key, dict(zip(alanlar, (0, 0, 0, None))))
            for lg in LEAGUES if lg.fotmob_id}


def istatistik_degerlendir(key, k):
    if k["mac"] and k["istatistik_mac"] == 0:
        return [("info", f"{key}: maç başı istatistik kaynakta yok")]

    if k["eslesme"] is not None and k["eslesme"] < MIN_ISTATISTIK_ESLESME:
        return [("warn", f"{key}: maç istatistiği oyuncu eşleşmesi %{k['eslesme'] * 100:.0f}")]

    return []


def kosu_kapsami(cur):
    """[(lig, koşu verili maç, toplam maç)] — yalnız en az bir maçında koşu verisi olan ligler (FotMob; şimdilik ENG1)."""

    cur.execute(
        """
        SELECT competition_ref, count(DISTINCT match_id) FILTER (WHERE distance IS NOT NULL), count(DISTINCT match_id)
        FROM core.match_player_stats WHERE source = 'fotmob' AND competition_ref IS NOT NULL
        GROUP BY competition_ref HAVING count(*) FILTER (WHERE distance IS NOT NULL) > 0
        ORDER BY competition_ref;
        """
    )
    return [tuple(r) for r in cur.fetchall()]


def kosu_kapsami_degerlendir(kapsam):
    return [("info", f"koşu verisi: {lig} {verili}/{toplam} maç") for lig, verili, toplam in kapsam]


BUNDESLIGA_ESIK = 0.85


def bundesliga_kapsami(cur):
    """{lig: {"aktif": bu sezon ligde oynamış aktif oyuncu, "eslesen": bunlardan koşu satırı olan}} (GER1, GER2).

    Hiç oynamamış oyuncunun (genç, yedek kaleci, uzun sakat) sayfasında 0 maç olur, yazılmaz: paydaya girmez."""

    cur.execute(
        """
        WITH son AS (
            SELECT competition_ref, max(season) AS season FROM core.match_player_stats
            WHERE competition_ref IN ('GER1', 'GER2') GROUP BY 1
        ), oynayan AS (
            SELECT DISTINCT m.player_id, m.competition_ref FROM core.match_player_stats m
            JOIN son USING (competition_ref) WHERE m.season = son.season AND m.minutes > 0 AND m.player_id IS NOT NULL
        )
        SELECT c.competition_key, count(*), count(s.player_id)
        FROM core.players p JOIN core.clubs c ON c.id = p.current_club_id
        JOIN oynayan o ON o.player_id = p.id AND o.competition_ref = c.competition_key
        LEFT JOIN (SELECT DISTINCT player_id, league_ref FROM core.player_season_stats WHERE source = 'bundesliga') s
          ON s.player_id = p.id AND s.league_ref = c.competition_key
        WHERE p.is_active GROUP BY 1 ORDER BY 1;
        """
    )
    return {lig: {"aktif": a, "eslesen": e} for lig, a, e in cur.fetchall()}


def bundesliga_degerlendir(kapsam):
    sonuc = []
    for lig, k in kapsam.items():
        oran = k["eslesen"] / k["aktif"] if k["aktif"] else 0
        durum = "info" if oran >= BUNDESLIGA_ESIK else "warn"
        sonuc.append((durum, f"bundesliga koşu: {lig} {k['eslesen']}/{k['aktif']} aktif oyuncu (%{oran * 100:.0f})"))
    return sonuc


def profil_12m_kapsami(cur):
    """core.player_profile_12m: satır sayısı, pencere sonu, en son maç, geçersiz yüzdelik, lig başı 450+ dk."""

    cur.execute(
        """
        SELECT count(*), max(window_end),
               (SELECT count(*) FROM core.player_profile_12m p, jsonb_each(p.stats) AS e
                WHERE (e.value->>'percentile')::float NOT BETWEEN 0 AND 100)
        FROM core.player_profile_12m;
        """
    )
    satir, window_end, yuzdelik_disi = cur.fetchone()
    aralik = pencere(cur)      # tek tanım: profil hesabıyla aynı pencere sonu
    son_mac = None if aralik is None else aralik[1]
    cur.execute(
        "SELECT competition_ref, count(*) FROM core.player_profile_12m "
        "WHERE minutes >= 450 GROUP BY competition_ref ORDER BY competition_ref;"
    )
    return {"satir": satir, "window_end": window_end, "son_mac": son_mac,
            "yuzdelik_disi": yuzdelik_disi, "lig_esik": {r[0]: r[1] for r in cur.fetchall()}}


def profil_12m_degerlendir(k):
    if not k["satir"]:
        return [("fail", "12 ay profili tablosu boş")]

    sonuc = []

    if k["window_end"] != k["son_mac"]:
        sonuc.append(("fail", f"12 ay profili eski: pencere sonu {k['window_end']}, son maç {k['son_mac']}"))

    if k["yuzdelik_disi"]:
        sonuc.append(("fail", f"{k['yuzdelik_disi']} yüzdelik değeri 0-100 dışında"))

    sonuc += [("info", f"{lig}: 450+ dk oyuncu {n}") for lig, n in k["lig_esik"].items()]
    return sonuc


def main():
    conn = get_connection()
    sonuclar = []

    try:
        with conn.cursor() as cur:
            kapsam = lig_kapsami(cur)
            print("\n== 1. Lig kapsamı ==")
            print(f"{'lig':<6}{'kulüp':>6}{'aktif':>7}{'FM-genç':>9}{'k.başı':>8}{'eşleşme':>9}"
                  f"{'sakatlık':>10}{'istat.':>8}")

            for lg in LEAGUES:
                k = kapsam.get(lg.key, {})

                if not k or not k["kulup"]:
                    print(f"{lg.key:<6}  — veri yok")
                    sonuclar.append(("warn", f"{lg.key}: veri yok"))
                    continue

                d = lig_degerlendir(lg.key, k, tm_var=bool(lg.tm_code))
                oran = d["oran"]
                print(f"{lg.key:<6}{k['kulup']:>6}{k['aktif']:>7}{k['fm_genc_aktif']:>9}{d['kulup_basi']:>8.1f}"
                      f"{(f'{oran:.0%}' if oran is not None else '—'):>9}{k['sakatlik']:>10}{k['istatistik']:>8}")
                sonuclar += [("warn", u) for u in d["uyarilar"]]

            print(f"(FM-genç: sadece FotMob'da olan {GENC_YAS} yaş altı aktif oyuncu; "
                  "k.başı ve eşleşme bunlar hariç hesaplanır)")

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

            print("\n== 4. Kaynakta olmayan veriler ==")
            olmayanlar = kaynakta_olmayanlar(cur)

            for satir in olmayanlar:
                print(f"  {kaynakta_olmayanlar_satiri(satir)}")
                sonuclar.append(("info", kaynakta_olmayanlar_satiri(satir)))

            if not olmayanlar:
                print("  yok")

            print("\n== 5. Maç başı istatistik ve ısı haritası kapsamı ==")
            print(f"{'lig':<6}{'maç':>6}{'istat.':>8}{'ısı':>6}{'eşleşme':>9}")

            for key, k in mac_istatistik_kapsami(cur).items():
                oran = k["eslesme"]
                print(f"{key:<6}{k['mac']:>6}{k['istatistik_mac']:>8}{k['isi_mac']:>6}"
                      f"{(f'{oran:.0%}' if oran is not None else '—'):>9}")
                sonuclar += istatistik_degerlendir(key, k)

            for satir in kosu_kapsami_degerlendir(kosu_kapsami(cur)):
                print(f"  {satir[1]}")
                sonuclar.append(satir)
            for satir in bundesliga_degerlendir(bundesliga_kapsami(cur)):
                print(f"  {satir[1]}")
                sonuclar.append(satir)

            print("\n== 6. Son 12 ay profili ==")
            k12 = profil_12m_kapsami(cur)
            print(f"satır {k12['satir']}, pencere sonu {k12['window_end']}, son maç {k12['son_mac']}, "
                  f"yüzdelik dışı {k12['yuzdelik_disi']}")
            print(f"{'lig':<6}{'450+ dk':>9}")

            for lig, n in k12["lig_esik"].items():
                print(f"{lig:<6}{n:>9}")

            sonuclar += profil_12m_degerlendir(k12)
    finally:
        conn.close()

    print("\n== Özet ==")

    for durum, mesaj in sonuclar:
        if durum != "ok":
            print(f"  {_isaret(durum)} {mesaj}")

    kalan = sum(1 for d, _ in sonuclar if d == "fail")
    uyari = sum(1 for d, _ in sonuclar if d == "warn")
    bilgi = sum(1 for d, _ in sonuclar if d == "info")
    print(f"\nSonuç: {kalan} kaldı, {uyari} uyarı, {bilgi} bilgi")


if __name__ == "__main__":
    main()
