"""Bundesliga koşu toplamları → core.player_season_stats (source = 'bundesliga').

Kullanım:  python -m ingest.bundesliga.loader

Kaynakta dakika yok: 90 dk değeri bizim FotMob dakikasıyla (aynı lig ve sezon). Anahtarlar FotMob'un koşu
anahtarlarıyla aynı, mevcut ekranlar okuyabilsin. Yüzdelik: lig + mevki, dakikası ≥ 450, en az 5 kişi.
"""

import logging

import pandas as pd
from psycopg2.extras import Json, execute_values

from db import get_connection
from features.match_profile import yuzdelik
from ingest.bundesliga.collector import LIGLER
from ingest.parquet_store import latest_snapshot
from ingest.runs import ingest_run


logger = logging.getLogger(__name__)

KAYNAK = "bundesliga"
EN_AZ_DAKIKA = 270          # 90 dk değeri için
YUZDELIK_DAKIKA = 450
EN_AZ_GRUP = 5
# sayfa alanı → (anahtar, çarpan: metre için km × 1000)
ALANLAR = {
    "distance_km": ("physical_metrics_distance_covered", 1000),
    "sprints": ("physical_metrics_number_of_sprints", 1),
    "intensive_runs": ("physical_metrics_intensive_runs", 1),
}
HIZ = "physical_metrics_topspeed"


def _sayi(x):
    """None ve NaN (parquet'te boş değer) → None; diğerleri float."""
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if x != x else x


def stats_satiri(satir, dakika, maclar=None):
    """Sayfa değerleri + FotMob dakikası → {anahtar: {value, per90, pct90}} (yüzdelik sonra)."""

    dakika = _sayi(dakika)
    # Bizim maç verimiz kaynağın maç sayısının gerisindeyse (toplama geç kalmış) dakika eksiktir: 90 dk verilmez
    eksik_mac = maclar is not None and maclar < (_sayi(satir.get("matches")) or 0)
    yeterli = dakika is not None and dakika >= EN_AZ_DAKIKA and not eksik_mac
    stats = {}
    for alan, (anahtar, carpan) in ALANLAR.items():
        x = _sayi(satir.get(alan))
        if x is None:
            continue
        deger = round(float(x) * carpan, 1)
        stats[anahtar] = {"value": deger, "per90": round(deger * 90 / dakika, 2) if yeterli else None, "pct90": None}
    if (hiz := _sayi(satir.get("top_speed"))) is not None:
        stats[HIZ] = {"value": hiz, "per90": hiz, "pct90": None}
    stats["matches_played"] = int(_sayi(satir.get("matches")) or 0)
    stats["dfl_id"] = satir.get("dfl_id")
    return stats


def yuzdelikleri_ekle(satirlar):
    """[{player_id, league_ref, position, minutes, stats}] → lig + mevki grubunda pct90 (en yüksek hızda value)."""

    gruplar = {}
    for s in satirlar:
        if s.get("position") and (s.get("minutes") or 0) >= YUZDELIK_DAKIKA:
            gruplar.setdefault((s["league_ref"], s["position"]), []).append(s)

    for uyeler in gruplar.values():
        for anahtar in [a for a, _ in ALANLAR.values()] + [HIZ]:
            alan = "value" if anahtar == HIZ else "per90"
            degerler = [(s, s["stats"][anahtar][alan]) for s in uyeler
                        if anahtar in s["stats"] and s["stats"][anahtar][alan] is not None]
            if len(degerler) < EN_AZ_GRUP:
                continue
            grup = [d for _, d in degerler]
            for s, d in degerler:
                s["stats"][anahtar]["pct90"] = yuzdelik(d, grup)


def yukle(cur, satirlar):
    """Bu kaynağın satırlarını (gelen liglerde) baştan yazar. Boş sonuç eski veriyi silmez."""

    if not satirlar:
        return 0
    ligler = sorted({s["league_ref"] for s in satirlar})
    cur.execute("DELETE FROM core.player_season_stats WHERE source = %s AND league_ref = ANY(%s);", (KAYNAK, ligler))
    execute_values(
        cur,
        "INSERT INTO core.player_season_stats (player_id, source, league_ref, season, minutes, stats) VALUES %s "
        "ON CONFLICT (player_id, source, league_ref, season) DO UPDATE SET minutes = EXCLUDED.minutes, "
        "stats = EXCLUDED.stats, updated_at = now();",
        [(s["player_id"], KAYNAK, s["league_ref"], s["season"],
          None if s["minutes"] is None else int(s["minutes"]), Json(s["stats"])) for s in satirlar],
    )
    return len(satirlar)


def sezonlu(ham):
    """Sezonu belli satırlar (sayfada yürüyen sezon yoksa satır yazılmaz; sabit sezon uydurulmaz)."""

    return [s for s in ham if s.get("season")]


def dakikalar(cur, oyuncular, lig, sezon):
    """{oyuncu: (FotMob dakikası, oynadığı maç)} — maç istatistiklerinden (dakika ve maç sayısı aynı kaynaktan,
    kaynağın maç sayısıyla karşılaştırılabilsin)."""

    cur.execute("SELECT player_id, sum(minutes), count(*) FILTER (WHERE minutes > 0) FROM core.match_player_stats "
                "WHERE source = 'fotmob' AND competition_ref = %s AND season = %s AND player_id = ANY(%s) GROUP BY 1;",
                (lig, int(sezon[:4]), oyuncular))
    return {p: (float(m), int(n)) for p, m, n in cur.fetchall() if m}


def calistir():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with ingest_run(KAYNAK, "physical_load") as run:
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                toplam = 0
                for lig in LIGLER:
                    yol = latest_snapshot(KAYNAK, "physical", lig)
                    if yol is None:
                        run.skipped(f"{lig}: anlık görüntü yok")
                        continue
                    ham_tum = pd.read_parquet(yol).to_dict("records")
                    ham = sezonlu(ham_tum)
                    if len(ham) < len(ham_tum):
                        run.skipped(f"{lig}: {len(ham_tum) - len(ham)} satırda sezon yok")
                    oyuncular = [int(s["player_id"]) for s in ham]
                    cur.execute("SELECT id, position FROM core.players WHERE id = ANY(%s);", (oyuncular,))
                    mevki = dict(cur.fetchall())
                    satirlar = []
                    sezon_dk = {}
                    for sezon in {s["season"] for s in ham}:
                        sezon_dk[sezon] = dakikalar(cur, oyuncular, lig, sezon)
                    for s in ham:
                        sezon = s["season"]
                        dk, maclar = sezon_dk[sezon].get(int(s["player_id"]), (None, None))
                        satirlar.append({"player_id": int(s["player_id"]), "league_ref": lig, "season": sezon,
                                         "position": mevki.get(int(s["player_id"])), "minutes": dk,
                                         "stats": stats_satiri(s, dk, maclar)})
                    yuzdelikleri_ekle(satirlar)
                    n = yukle(cur, satirlar)
                    toplam += n
                    logger.info("%s: %d oyuncu yazıldı", lig, n)
            conn.commit()
        finally:
            conn.close()
        run.ok(toplam)


if __name__ == "__main__":
    calistir()
