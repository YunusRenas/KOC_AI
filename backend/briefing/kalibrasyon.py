"""Form/süre eşiklerinin kalibrasyonu: geçmiş haftalarda kaç olay çıkardı?

Kullanım:  python -m briefing.kalibrasyon [hafta_sayisi]

Son N haftanın her pazartesisi için fotoğraf kurulur; ardışık haftalar arasındaki
form_up / form_down / minutes_lost geçişleri sayılır ve maç verisi olan 50 oyuncu başına haftalık
ortalamaya çevrilir. Kulüp bugünkü kulüptür (form/süre için yeterli yaklaşım).
"""

import sys
from datetime import date, timedelta

from briefing import kurallar
from briefing.fotograf import fotograflar


ADAYLAR = (0.5, 0.6, 0.8)


def haftalik_sayim(cur, pazartesiler, esik):
    eski_esik, kurallar.FORM_ESIK = kurallar.FORM_ESIK, esik
    try:
        form = sure = verili = 0
        onceki = None
        for gun in pazartesiler:
            simdi = fotograflar(cur, None, gun)
            if onceki is not None:
                for pid, f in simdi.items():
                    e = onceki.get(pid)
                    if e is None:
                        continue
                    if e.form_state == "normal" and f.form_state in ("high", "low"):
                        form += 1
                    if e.minutes_state == "regular" and f.minutes_state == "lost":
                        sure += 1
                    if f.form_state is not None or f.minutes_state is not None:
                        verili += 1
            onceki = simdi
        hafta_oyuncu = max(verili, 1)
        return {"esik": esik, "form_50": 50 * form / hafta_oyuncu, "sure_50": 50 * sure / hafta_oyuncu,
                "form": form, "sure": sure, "oyuncu_hafta": verili}
    finally:
        kurallar.FORM_ESIK = eski_esik


def main(argv):
    from db import get_connection

    hafta = int(argv[0]) if argv else 52
    bugun = date.today()
    son_pazartesi = bugun - timedelta(days=bugun.weekday())
    pazartesiler = [son_pazartesi - timedelta(weeks=i) for i in range(hafta, -1, -1)]

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            print(f"{len(pazartesiler)} pazartesi: {pazartesiler[0]} → {pazartesiler[-1]}")
            print("eşik | form/50 oyuncu/hafta | süre/50 oyuncu/hafta | toplam form | toplam süre | oyuncu-hafta")
            for esik in ADAYLAR:
                s = haftalik_sayim(cur, pazartesiler, esik)
                print(f"{esik:>4} | {s['form_50']:>20.2f} | {s['sure_50']:>20.2f} | {s['form']:>11} | "
                      f"{s['sure']:>11} | {s['oyuncu_hafta']}")
        conn.rollback()
    finally:
        conn.close()


if __name__ == "__main__":
    main(sys.argv[1:])
