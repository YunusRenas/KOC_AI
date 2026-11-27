"""Kör sınav (8.8): görülmemiş soruları asistana sorar, sonucu kullanıcının puanlayacağı Markdown'a yazar.

Sorular eğitime girmez ve günlüğe (hesap.assistant_log) yazılmaz. Her soru bağımsızdır: sohbet bağlamı taşınmaz.

    python -m assistant.sinav
"""

import json
import sys
from pathlib import Path


DOCS = Path(__file__).resolve().parents[2] / "docs"
SORU_DOSYASI = DOCS / "asistan_kor_sinav.json"
SONUC_DOSYASI = DOCS / "asistan_kor_sinav_sonuc.md"


def calistir(sorular, baglam, sor, cevapla):
    """sor(metin, baglam) → Cevap; cevapla(sözlük, dil, metin) → {"text": ...}. Hata veren soru sınavı durdurmaz."""

    sonuclar = []
    for s in sorular:
        kayit = {**s, "bulunan": None, "guven": None, "arac": None, "parametre": None, "niyet_dogru": False}
        try:
            c = sor(s["metin"], dict(baglam))
            cevap = cevapla(c.to_dict(), baglam.get("lang", "tr"), s["metin"])
            durum = "out_of_scope" if c.intent == "out_of_scope" and c.status == "ok" else c.status   # panel de böyle sayar
            kayit.update(bulunan=c.intent, guven=c.confidence, arac=c.tool, parametre=c.params, durum=durum, cevap=_cevap_metni(cevap),
                         niyet_dogru=c.intent == s["niyet"])
        except Exception as hata:
            kayit.update(durum="hata", cevap=f"{type(hata).__name__}: {hata}")
        sonuclar.append(kayit)
    return sonuclar


def _cevap_metni(cevap):
    """Panelde görünen cevap: metin ve altındaki liste (listeler metinde değil, "items" alanında)."""

    satirlar = [f"- {i['label']}: {i['detail']}" if i.get("detail") else f"- {i['label']}" for i in cevap.get("items") or []]
    return "\n\n".join(filter(None, [cevap.get("text"), "\n".join(satirlar)]))


def rapor(sonuclar):
    dogru = sum(s["niyet_dogru"] for s in sonuclar)
    satirlar = ["# Asistan kör sınav sonucu", "", f"Niyet doğru: {dogru}/{len(sonuclar)}", ""]
    for s in sonuclar:
        guven = "-" if s["guven"] is None else f"{s['guven']:.2f}"
        satirlar += [
            f"## {s['no']}. {s['metin']}", "",
            f"- Beklenen: {s['niyet']} (kapsam: {s['kapsam']})",
            f"- Bulunan: {s['bulunan'] or '-'}, güven {guven}, durum {s['durum']}, araç {s['arac'] or 'yok'}",
            *([f"- Parametre: {json.dumps(s['parametre'], ensure_ascii=False, default=str)}"] if s["parametre"] else []),
            "", "**Cevap:**", "", s["cevap"] or "(boş cevap)", "",
            "**Puan:** işe yarar / kısmen / işe yaramaz", "",
        ]
    return "\n".join(satirlar)


def yollar(argv):
    """Soru ve sonuç dosyası: `python -m assistant.sinav [sorular.json sonuc.md]`."""

    return (Path(argv[0]), Path(argv[1])) if argv else (SORU_DOSYASI, SONUC_DOSYASI)


def main(argv):
    from assistant.asistan import sor
    from assistant.cevap import cevapla
    from assistant.cozumle import normalize

    sys.stdout.reconfigure(encoding="utf-8")
    soru_dosyasi, sonuc_dosyasi = yollar(argv)
    veri = json.loads(soru_dosyasi.read_text(encoding="utf-8"))
    sonuclar = calistir(veri["sorular"], veri["baglam"], sor, lambda c, dil, metin: cevapla(c, dil, normalize(metin)))
    sonuc_dosyasi.write_text(rapor(sonuclar), encoding="utf-8")
    print(f"Niyet doğru: {sum(s['niyet_dogru'] for s in sonuclar)}/{len(sonuclar)} → {sonuc_dosyasi}")


if __name__ == "__main__":
    main(sys.argv[1:])
