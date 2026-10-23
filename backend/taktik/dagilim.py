"""Kuralların takımlar arasında ne sıklıkla tetiklendiği (eşik ayarı için).

Kullanım (backend klasöründen):
    python -m taktik.dagilim              son 1 yılda maçı olan bütün kulüpler
    python -m taktik.dagilim --lig TUR1   sadece bir lig

Takımların %80'inden fazlasında tetiklenen kural fazla genel, hiç tetiklenmeyen kural ölüdür.
Kendi takım gerektiren (iki_taraf) kurallar burada denenmez.
Çıktı: konsol tablosu + data_lake/logs/taktik_dagilim_<tarih>.csv
"""

import csv
import sys
from datetime import datetime

from db import get_connection
from ingest.paths import DATA_LAKE
from taktik.kitap import kitap
from taktik.motor import calistir
from taktik.sinyaller import hesapla
from taktik.veri import yukle


GENEL, OLU = 0.8, 0.0


def say(sonuclar, kural_idleri):
    tablo = {k: {"tetiklendi": 0, "calismadi": 0, "tetiklenmedi": 0} for k in kural_idleri}
    for s in sonuclar:
        tetik = {o["id"] for o in s["oneriler"]}
        calismayan = {o["id"] for o in s["calismayanlar"]}
        for k in kural_idleri:
            alan = "tetiklendi" if k in tetik else "calismadi" if k in calismayan else "tetiklenmedi"
            tablo[k][alan] += 1
    for satir in tablo.values():                 # oran yalnız verisi olan (koşulu çalışan) takımlar arasında
        payda = satir["tetiklendi"] + satir["tetiklenmedi"]
        satir["oran"] = satir["tetiklendi"] / payda if payda else None
    return tablo


def kulupler(lig=None):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT tm.club_id FROM core.team_matches tm JOIN core.clubs cl ON cl.id = tm.club_id
                WHERE tm.date >= current_date - 365 AND (%(lig)s::text IS NULL OR cl.competition_key = %(lig)s)
                ORDER BY 1;
                """,
                {"lig": lig},
            )
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()


def main(argv):
    lig = argv[argv.index("--lig") + 1] if "--lig" in argv else None
    k = kitap()
    rakip_kurallari = [r for r in k.kurallar if r.taraf == "rakip"]
    sonuclar, onbellek = [], {}

    idler = kulupler(lig)
    for i, kid in enumerate(idler, 1):
        t = yukle(kid, 10, lig_onbellegi=onbellek)
        if t.analiz is not None:
            sonuclar.append(calistir(hesapla(t), k, "tr", biz_var=False))
        if i % 50 == 0:
            print(f"{i}/{len(idler)} kulüp", flush=True)

    tablo = say(sonuclar, [r.id for r in rakip_kurallari])
    dosya = DATA_LAKE / "logs" / f"taktik_dagilim_{datetime.now():%Y%m%d_%H%M}.csv"
    dosya.parent.mkdir(parents=True, exist_ok=True)
    with dosya.open("w", newline="", encoding="utf-8") as f:
        yazici = csv.writer(f)
        yazici.writerow(["kural", "kategori", "tetiklendi", "calismadi", "tetiklenmedi", "oran"])
        for r in rakip_kurallari:
            s = tablo[r.id]
            yazici.writerow([r.id, r.kategori, s["tetiklendi"], s["calismadi"], s["tetiklenmedi"], s["oran"]])

    print(f"\n{len(sonuclar)} takım ({lig or 'tüm ligler'})\n")
    print(f"{'kural':32} {'tetik':>6} {'veri yok':>8} {'oran':>6}  not")
    for r in sorted(rakip_kurallari, key=lambda r: -(tablo[r.id]["oran"] or 0)):
        s = tablo[r.id]
        oran = s["oran"] or 0
        notu = "FAZLA GENEL" if oran > GENEL else "ÖLÜ" if oran <= OLU else ""
        print(f"{r.id:32} {s['tetiklendi']:>6} {s['calismadi']:>8} {oran:>6.0%}  {notu}")
    print(f"\nKendi takım gerektiren {len(k.kurallar) - len(rakip_kurallari)} kural denenmedi. CSV: {dosya}")


if __name__ == "__main__":
    main(sys.argv[1:])
