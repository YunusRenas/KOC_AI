"""Taktik motorunun kullandığı sayılar rakip analizi sayfasındakilerle aynı mı?

Kullanım (backend klasöründen):
    python -m taktik.dogrula 140 141 ...      kulüp kimlikleri (core.clubs.id)

Her kulüp için karşılaştırılabilir sinyalleri /rakip sayfasının kaynağı olan analizle yan yana yazar.
Gol türü payları bilerek yalnız FotMob maçlarından hesaplandığı için burada karşılaştırılmaz.
"""

import sys

from taktik.sinyaller import hesapla
from taktik.veri import yukle


def _pay(liste, i):
    return liste[i] / sum(liste) if sum(liste) else None


def karsilastir(sinyaller, analiz, eksikler):
    o, z = analiz["summary"], analiz["goal_timing"]
    n = o["matches"]
    sayfa = {
        "rakip.mac_sayisi": n,
        "rakip.puan_ort": o["ppg"],
        "rakip.gol_ort": o["goals_for"] / n if n else None,
        "rakip.yenen_ort": o["goals_against"] / n if n else None,
        "rakip.xg_ort": o["xg_for_avg"],
        "rakip.xg_yenen_ort": o["xg_against_avg"],
        "rakip.topa_sahip_olma": o["possession_avg"],
        "rakip.gol_yemeden_payi": o["clean_sheets"] / n if n else None,
        "rakip.son15_atilan_payi": _pay(z["scored"], 5),
        "rakip.son15_yenen_payi": _pay(z["conceded"], 5),
        "rakip.ilk15_yenen_payi": _pay(z["conceded"], 0),
        "rakip.en_cok_dizilis": analiz["formations"][0]["formation"] if analiz["formations"] else None,
        "rakip.en_golcu": max((k["goals"] for k in analiz["key_players"]), default=0) or None,
        "rakip.eksik_sayisi": len(eksikler),
    }
    satirlar = []
    for ad, beklenen in sayfa.items():
        motor = sinyaller[ad].deger
        if isinstance(beklenen, float) or isinstance(motor, float):
            esit = (motor is None and beklenen is None) or (
                motor is not None and beklenen is not None and abs(float(motor) - float(beklenen)) < 0.011)
        else:
            esit = motor == beklenen
        satirlar.append({"sinyal": ad, "motor": motor, "sayfa": beklenen, "esit": esit})
    return satirlar


def main(argv):
    hata = 0
    for kid in map(int, argv):
        t = yukle(kid)
        print(f"\n{t.kulup.get('name')} ({kid})")
        if t.analiz is None:
            print("  maç verisi yok")
            continue
        for s in karsilastir(hesapla(t), t.analiz, t.eksikler):
            hata += not s["esit"]
            print(f"  {'✓' if s['esit'] else '✗'} {s['sinyal']:28} motor={s['motor']!s:22} sayfa={s['sayfa']!s}")
    print(f"\n{'Hepsi aynı.' if not hata else f'{hata} uyuşmazlık var.'}")
    return hata


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
