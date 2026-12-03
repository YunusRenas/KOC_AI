"""Aşama 9 DL deneyi: `mac12` benzer oyuncu modelinde PCA ile autoencoder (AE) karşılaştırması.

Kullanım (backend/ içinden):
  python -m ml.dl_deneyi calistir --oyuncular "Ad1;Ad2;…"   (kullanıcının seçtiği tam 10 oyuncu)
  python -m ml.dl_deneyi oyla "1A 2B 3= …" [--onayla]

`calistir`: grup başına AE ayarı (yalnız ayar yarısı oyuncularının kendini bulma sonucuyla), rapor yarısında
kendini bulma + alt mevki uyumu (PCA, AE, rastgele), 20 oyunculuk kör liste (A/B). Yazdıkları:
  models/dl_deneyi.json, models/dl_deneyi_anahtar.json (A/B anahtarı, kullanıcıya gösterilmez),
  docs/models/dl_deneyi.md, backend/data_lake/dl_deneyi/kor_degerlendirme.html
`ml.similarity` bu dosyalara dokunmaz; haftalık iş bu deneyi yeniden koşmaz.
Spec: docs/superpowers/specs/2026-11-29-dl-deneyi-autoencoder-design.md
"""

import argparse
import html
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from db import get_connection
from ml.common import KART_DIR, MODEL_DIR, meta_oku, meta_yaz, sql_df
from ml.kendini_bulma import (
    bolgelere_cevir, kendini_bulma, referans_yuzdelikleri, yarim_istatistikleri, yarim_matrisi, yarim_verisi_oku,
)
from ml.similarity import GRUP_ESLESME, KOMSU, komsular, pca_kur, rastgele_kumede, uyum_kumede
from ml.similarity_ae import AE_URETIM_TOHUMLARI
from ml.similarity_mac12 import BOLGE_AGIRLIGI, BOLGE_SUTUNLARI, MAC12_PROFIL, mac12_matrisi, mac12_veri

AYAR_K = (4, 6, 8, 10, 12, 16)
AYAR_GIZLI = (32, 64)
AYAR_TOHUMLARI = (0, 1)
BOLME_TOHUMU = 9
KOR_TOHUM = 9
EN_AZ_KAPSAM = 10
KULLANICI_SAYISI = 10
RASTGELE_DAGILIM = {"ATT": 3, "MID": 3, "DEF": 2, "GK": 2}
LISTE_UZUNLUGU = 5
ANAHTAR_DOSYASI = "dl_deneyi_anahtar.json"
KOR_KLASOR = Path(__file__).resolve().parents[1] / "data_lake" / "dl_deneyi"


def _yaz(*parca):
    print(time.strftime("%H:%M:%S"), *parca, flush=True)


def ayar_rapor_bol(ids, tohum):
    """Bool maske (True = rapor yarısı); grup içinde sabit tohumla yarı yarıya."""

    n = len(ids)
    maske = np.zeros(n, dtype=bool)
    maske[np.random.default_rng(tohum).permutation(n)[: n // 2]] = True
    return maske


def ayar_sec(denemeler):
    """En yüksek ilk5 → ilk1 → küçük k → küçük gizli."""

    if not denemeler:
        raise ValueError("ayar denemesi yok")
    return max(denemeler, key=lambda d: (d["ilk5"], d["ilk1"], -d["k"], -d["gizli"]))


def _ae_kurucu_al(ae_kurucu):
    if ae_kurucu is not None:
        return ae_kurucu
    from ml.similarity_ae import ae_kur
    return ae_kur


def grup_deneyi(M, A, B, alt_poz, agirliklar, ae_kurucu=None, tohum=BOLME_TOHUMU):
    """(sonuç sözlüğü, listeler). M: grubun tam matrisi; A/B: yarım matrisleri (aynı index).

    Kapsam EN_AZ_KAPSAM'dan azsa ({"durum": "yetersiz", …}, None). listeler: {"ids", "pca", "ae"} — tam M
    üzerinde ilk LISTE_UZUNLUGU komşunun satır indeksleri."""

    if len(A) < EN_AZ_KAPSAM:
        return {"durum": "yetersiz", "kapsam": int(len(A)), "oyuncu": int(len(M))}, None

    if not A.index.equals(B.index):
        raise ValueError("A ve B yarım matrislerinin oyuncuları farklı")

    kur_ae = _ae_kurucu_al(ae_kurucu)
    rapor = ayar_rapor_bol(A.index.to_numpy(), tohum)
    ayar = ~rapor
    isi = np.asarray(A.attrs.get("isi", np.ones(len(A), bool)), bool) & np.asarray(
        B.attrs.get("isi", np.ones(len(B), bool)), bool)
    secili = {int(i) for i in A.index[rapor]}
    ids = M.index.to_numpy()

    def olc(g):
        EA, EB = g.donustur(A), g.donustur(B)
        kb = {"tum": kendini_bulma(EA, EB, rapor), "isili": kendini_bulma(EA, EB, rapor & isi),
              "isisiz": kendini_bulma(EA, EB, rapor & ~isi)}
        sira, _ = komsular(g.donustur(M))
        return {"bilesen": g.bilesen, "kendini_bulma": kb, "alt_mevki": uyum_kumede(ids, sira, alt_poz, secili)}, sira

    pca_sonuc, pca_sira = olc(pca_kur(M, agirliklar))

    denemeler = []
    for k in AYAR_K:
        if k >= M.shape[1]:
            continue
        for gizli in AYAR_GIZLI:
            g = kur_ae(M, agirliklar, k, gizli, tohumlar=AYAR_TOHUMLARI)
            kb = kendini_bulma(g.donustur(A), g.donustur(B), ayar)
            denemeler.append({"k": k, "gizli": gizli, "ilk5": kb["ilk5"], "ilk1": kb["ilk1"]})
            _yaz(f"  ayar k={k} gizli={gizli}: ilk5={kb['ilk5']:.3f}")

    secim = ayar_sec(denemeler)
    ae_sonuc, ae_sira = olc(kur_ae(M, agirliklar, secim["k"], secim["gizli"]))
    ae_sonuc["ayar"] = {"k": secim["k"], "gizli": secim["gizli"]}
    ae_sonuc["tohum_oynakligi"] = []
    for t in AE_URETIM_TOHUMLARI:
        g = kur_ae(M, agirliklar, secim["k"], secim["gizli"], tohumlar=(t,))
        ae_sonuc["tohum_oynakligi"].append(kendini_bulma(g.donustur(A), g.donustur(B), rapor)["ilk5"])

    sonuc = {"durum": "tamam", "oyuncu": int(len(M)), "kapsam": int(len(A)), "ayar_n": int(ayar.sum()),
             "pca": pca_sonuc, "ae": ae_sonuc, "ayar_denemeleri": denemeler,
             "rastgele_alt_mevki": rastgele_kumede(ids, alt_poz, secili, np.random.default_rng(tohum))}
    return sonuc, {"ids": ids, "pca": pca_sira[:, :LISTE_UZUNLUGU], "ae": ae_sira[:, :LISTE_UZUNLUGU]}


def kullanici_oyunculari_coz(conn, adlar, kapsam):
    """(bulunan id'ler, sorunlar). Ad, oyuncu aramasındaki normalleştirmeyle aranır; birden çok eşleşmede kapsamdaki
    en yüksek piyasa değerli seçilir ve konsola yazılır."""

    ids, sorunlar = [], []

    for ad in (a.strip() for a in adlar):
        if not ad:
            continue
        d = sql_df(conn, "SELECT id, name FROM core.players WHERE is_active "
                         "AND search_name LIKE '%%' || core.search_norm(%s) || '%%' "
                         "ORDER BY market_value_eur DESC NULLS LAST, id", (ad,))
        if d.empty:
            sorunlar.append(f"{ad}: bulunamadı")
            continue

        uygun = d[d.id.isin(list(kapsam))]
        if uygun.empty:
            sorunlar.append(f"{ad}: bulundu ({d.name.iloc[0]}) ama son 12 ay verisi yetersiz (≥450 dk yok)")
            continue

        oid = int(uygun.id.iloc[0])
        if oid in ids:
            sorunlar.append(f"{ad}: aynı oyuncu iki kez yazılmış ({uygun.name.iloc[0]})")
            continue
        if len(d) > 1:
            _yaz(f"'{ad}' → {uygun.name.iloc[0]} (eşleşenler: {', '.join(d.name.head(4))})")
        ids.append(oid)

    return ids, sorunlar


def rastgele_sec(adaylar, haric, tohum):
    """adaylar: player_id, position_group, competition_ref. RASTGELE_DAGILIM kadar; önce farklı ligler."""

    rng = np.random.default_rng(tohum)
    secilen, ligler = [], set()

    for grup, adet in RASTGELE_DAGILIM.items():
        havuz = adaylar[(adaylar.position_group == grup) & ~adaylar.player_id.isin(list(haric))]
        havuz = havuz.iloc[rng.permutation(len(havuz))]
        grup_sec = []
        for farkli in (True, False):
            for pid, lig in zip(havuz.player_id, havuz.competition_ref):
                if len(grup_sec) == adet:
                    break
                if int(pid) in grup_sec or (farkli and lig in ligler):
                    continue
                grup_sec.append(int(pid))
                ligler.add(lig)
        secilen += grup_sec

    return secilen


def ab_ata(nolar, tohum):
    """{no: {"A": yöntem, "B": yöntem}}; yarısında A = ae (dengeli, sabit tohum)."""

    n = len(nolar)
    ae_a = np.random.default_rng(tohum).permutation(np.r_[np.ones(n // 2, bool), np.zeros(n - n // 2, bool)])
    return {no: ({"A": "ae", "B": "pca"} if a else {"A": "pca", "B": "ae"}) for no, a in zip(nolar, ae_a)}


def _oyuncu_bilgisi(conn, ids):
    d = sql_df(conn, """
        SELECT p.id, p.name, c.name AS kulup, c.competition_key AS lig,
               date_part('year', age(p.date_of_birth))::int AS yas
        FROM core.players p LEFT JOIN core.clubs c ON c.id = p.current_club_id
        WHERE p.id = ANY(%s)
    """, (sorted({int(i) for i in ids}),))
    return {int(r.id): r for r in d.itertuples()}


def _etiket(b):
    yas = "" if b.yas is None or pd.isna(b.yas) else f", {int(b.yas)}"
    return f"{b.name} ({b.kulup or '?'}, {b.lig or '?'}{yas})"


def _kor_cikti(kor, anahtar, bilgi):
    """Konsol tablosu + HTML (yöntem adı ve puan yok)."""

    satirlar = []
    for o in kor:
        no = o["no"]
        a, b = (o["listeler"][anahtar[no][h]] for h in ("A", "B"))
        satirlar.append((no, _etiket(bilgi[o["player_id"]]), [_etiket(bilgi[i]) for i in a],
                         [_etiket(bilgi[i]) for i in b]))

    for no, oyuncu, a, b in satirlar:
        print(f"\n{no}. {oyuncu}\n   Liste A: " + "; ".join(a) + "\n   Liste B: " + "; ".join(b))

    def hucre(liste):
        return "<ol>" + "".join(f"<li>{html.escape(x)}</li>" for x in liste) + "</ol>"

    govde = "".join(f"<tr><td>{no}</td><td>{html.escape(o)}</td><td>{hucre(a)}</td><td>{hucre(b)}</td></tr>"
                    for no, o, a, b in satirlar)
    KOR_KLASOR.mkdir(parents=True, exist_ok=True)
    yol = KOR_KLASOR / "kor_degerlendirme.html"
    yol.write_text(f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Kör değerlendirme</title>
<style>body{{font-family:system-ui,sans-serif;margin:16px;background:#fff;color:#111}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:6px;vertical-align:top}}
ol{{margin:0;padding-left:20px}}</style></head><body>
<h1>Benzer oyuncu — kör değerlendirme</h1>
<p>Her oyuncu için hangi liste daha mantıklı? Cevap biçimi: <code>1A 2B 3= …</code> (= fark yok).</p>
<table><tr><th>No</th><th>Oyuncu</th><th>Liste A</th><th>Liste B</th></tr>{govde}</table></body></html>
""", encoding="utf-8")
    return yol


def _yuzde(v):
    return "—" if v is None else f"{v:.1%}"


def _kart_yaz(rapor):
    satir = []
    for grup, s in rapor["gruplar"].items():
        if s["durum"] != "tamam":
            satir.append(f"| {grup} | {s['oyuncu']:,} | {s['kapsam']} | yetersiz | | | | | |")
            continue
        p, a = s["pca"], s["ae"]
        satir.append(
            f"| {grup} | {s['oyuncu']:,} | {p['kendini_bulma']['tum']['n']} "
            f"| {_yuzde(p['kendini_bulma']['tum']['ilk5'])} | {_yuzde(a['kendini_bulma']['tum']['ilk5'])} "
            f"| {_yuzde(p['kendini_bulma']['tum']['rastgele_ilk5'])} "
            f"| {_yuzde(p['alt_mevki'])} | {_yuzde(a['alt_mevki'])} | {_yuzde(s['rastgele_alt_mevki'])} |")

    ayrinti = []
    for grup, s in rapor["gruplar"].items():
        if s["durum"] != "tamam":
            continue
        p, a = s["pca"]["kendini_bulma"], s["ae"]["kendini_bulma"]
        ayrinti.append(f"| {grup} | PCA (k={s['pca']['bilesen']}) | {_yuzde(p['tum']['ilk1'])} | {_yuzde(p['tum']['ilk5'])} "
                       f"| {p['tum']['ortanca_sira']} | {_yuzde(p['isili']['ilk5'])} ({p['isili']['n']}) "
                       f"| {_yuzde(p['isisiz']['ilk5'])} ({p['isisiz']['n']}) |")
        ayrinti.append(f"| {grup} | AE (k={s['ae']['ayar']['k']}, gizli={s['ae']['ayar']['gizli']}) "
                       f"| {_yuzde(a['tum']['ilk1'])} | {_yuzde(a['tum']['ilk5'])} | {a['tum']['ortanca_sira']} "
                       f"| {_yuzde(a['isili']['ilk5'])} ({a['isili']['n']}) | {_yuzde(a['isisiz']['ilk5'])} ({a['isisiz']['n']}) |")

    oynak = "\n".join(f"| {g} | {', '.join(_yuzde(v) for v in s['ae']['tohum_oynakligi'])} |"
                      for g, s in rapor["gruplar"].items() if s["durum"] == "tamam")
    denemeler = "\n".join(f"| {g} | {d['k']} | {d['gizli']} | {_yuzde(d['ilk5'])} | {_yuzde(d['ilk1'])} |"
                          for g, s in rapor["gruplar"].items() if s["durum"] == "tamam" for d in s["ayar_denemeleri"])

    karar = rapor.get("karar")
    if karar:
        karar_metin = (f"Kör oy: AE {karar['ae_oy']}, PCA {karar['pca_oy']}, fark yok {karar['esit']}. "
                       f"**Kazanan: {'autoencoder' if karar['kazanan'] == 'ae' else 'PCA'}**"
                       + (f" (uyarı: {karar['uyari']}; kullanıcı onayladı: {'evet' if karar.get('onaylandi') else 'hayır'})"
                          if karar.get("uyari") else "") + ".")
    else:
        karar_metin = "Kör oy bekleniyor."

    oylar, anahtar = rapor.get("oylar"), rapor.get("kor_anahtar")
    if oylar and anahtar:
        adlar = {str(o["no"]): o.get("ad", "?") for o in rapor["kor"]["oyuncular"]}
        yontem = {"ae": "autoencoder", "pca": "PCA"}
        karar_metin += ("\n\n### Kör oylar (anahtar açıldı)\n| No | Oyuncu | Oy | Seçilen |\n|---|---|---|---|\n"
                        + "\n".join(f"| {no} | {adlar.get(no, '?')} | {oy} | "
                                     f"{'fark yok' if oy == '=' else yontem[anahtar[no][oy]]} |"
                                     for no, oy in oylar.items()))

    (KART_DIR / "dl_deneyi.md").write_text(f"""# Model kartı: DL deneyi — autoencoder vs PCA (benzer oyuncu, mac12)

`python -m ml.dl_deneyi calistir --oyuncular "…"` · `python -m ml.dl_deneyi oyla "1A 2B …"`

## Amaç
Benzer oyuncu listesinde (`mac12`) PCA sıkıştırmasının yerine autoencoder daha iyi liste veriyor mu? Girdiler
aynı (12 ay yüzdelikleri + 6 saha bölgesi); yalnız sıkıştırma adımı farklı.

## Yöntem
- AE: giriş → gizli → k → gizli → giriş (ReLU), MSE, Adam; {len(AE_URETIM_TOHUMLARI)} tohumla eğitilip kosinüsler ortalanır;
  CPU'da deterministik.
- Ayar: k ∈ {list(AYAR_K)}, gizli ∈ {list(AYAR_GIZLI)}; yalnız **ayar yarısı** oyuncularının kendini bulma sonucuyla
  seçilir. Aşağıdaki sayılar ayarda hiç bakılmayan **rapor yarısından**.
- Kendini bulma: oyuncunun son 12 ay maçları dönüşümlü iki yarıya bölünür; A yarısına göre tüm B yarıları
  sıralanınca kendi B yarısı kaçıncı? (kapsam: iki yarısı da ≥ 450 dk.)
- Alt mevki uyumu: en benzer 5'in aynı alt mevkide olma oranı.

## Karar
{karar_metin}

## Sonuçlar (rapor yarısı)
| Grup | Oyuncu | Kendini bulma n | Kendini bulma ilk 5 — PCA | — AE | — rastgele | Alt mevki — PCA | — AE | — rastgele |
|---|---|---|---|---|---|---|---|---|
{chr(10).join(satir)}

### Kendini bulma ayrıntı
| Grup | Yöntem | İlk 1 | İlk 5 | Ortanca sıra | İlk 5 ısılı (n) | İlk 5 ısısız (n) |
|---|---|---|---|---|---|---|
{chr(10).join(ayrinti)}

Isısız yarım, tam profildeki bölge satırını alır; bu ısısız oyuncularda kendini bulmayı kolaylaştırır.

### AE tohum oynaklığı (seçilen ayar, tek tohumla ilk 5)
| Grup | Tohum 0–4 |
|---|---|
{oynak}

### Ayar denemeleri (ayar yarısı)
| Grup | k | gizli | İlk 5 | İlk 1 |
|---|---|---|---|---|
{denemeler}
""", encoding="utf-8")


def calistir(adlar):
    conn = get_connection()

    try:
        mac_df = mac12_veri(conn)
        bolge = {c: BOLGE_AGIRLIGI for c in BOLGE_SUTUNLARI}
        matrisler = {}
        for grup, kisa in GRUP_ESLESME.items():
            M = mac12_matrisi(mac_df[mac_df.position_group == kisa], MAC12_PROFIL[kisa])
            if len(M) >= KOMSU + 5:
                matrisler[grup] = M
        kapsam = {int(i) for M in matrisler.values() for i in M.index}

        kullanici, sorunlar = kullanici_oyunculari_coz(conn, adlar, kapsam)
        if sorunlar or len(kullanici) != KULLANICI_SAYISI:
            for s in sorunlar:
                print("SORUN:", s)
            print(f"Tam {KULLANICI_SAYISI} oyuncu gerekli (bulunan {len(kullanici)}). Hiçbir dosya yazılmadı.")
            return 2

        pencere = tuple(sql_df(conn, "SELECT min(window_start) AS b, max(window_end) AS e "
                                     "FROM core.player_profile_12m").iloc[0])
        _yaz(f"yarım profiller okunuyor ({len(kapsam):,} oyuncu, {pencere[0]}–{pencere[1]})")
        stats, izgaralar = yarim_verisi_oku(conn, sorted(kapsam), pencere)
        yarimlar = yarim_istatistikleri(stats)
        del stats
        referans_yuzdelikleri(yarimlar, mac_df, sorted(set().union(*MAC12_PROFIL.values())))
        bolgeler = bolgelere_cevir(izgaralar)
        del izgaralar

        oyuncular = sql_df(conn, "SELECT id, sub_position FROM core.players")
        alt_poz = {int(i): (a or "?") for i, a in zip(oyuncular.id, oyuncular.sub_position)}

        gruplar, listeler = {}, {}
        for grup, M in matrisler.items():
            _yaz(f"{grup}: {len(M):,} oyuncu")
            A, B = (yarim_matrisi(yarimlar, bolgeler, M, y) for y in ("A", "B"))
            gruplar[grup], listeler[grup] = grup_deneyi(M, A, B, alt_poz, bolge)

        grup_adi = {v: k for k, v in GRUP_ESLESME.items()}
        gecerli = mac_df[mac_df.player_id.isin(list(kapsam))
                         & mac_df.position_group.map(lambda g: listeler.get(grup_adi.get(g)) is not None)]
        rastgele = rastgele_sec(gecerli[["player_id", "position_group", "competition_ref"]], set(kullanici), KOR_TOHUM)

        grup_of = dict(zip(mac_df.player_id.astype(int), mac_df.position_group))
        kor = []
        for kaynak, pid in [("kullanici", p) for p in kullanici] + [("rastgele", p) for p in rastgele]:
            l = listeler.get(grup_adi.get(grup_of.get(pid)))
            if l is None:
                print(f"UYARI: {pid} grubunda deney yetersiz; kör listeye alınmadı")
                continue
            i = int(np.flatnonzero(l["ids"] == pid)[0])
            kor.append({"no": len(kor) + 1, "player_id": pid, "kaynak": kaynak,
                        "listeler": {y: [int(l["ids"][j]) for j in l[y][i]] for y in ("pca", "ae")}})

        anahtar = ab_ata([o["no"] for o in kor], KOR_TOHUM)
        bilgi = _oyuncu_bilgisi(conn, [o["player_id"] for o in kor]
                                + [j for o in kor for v in o["listeler"].values() for j in v])
        for o in kor:
            o["ad"] = bilgi[o["player_id"]].name
    finally:
        conn.close()

    rapor = {"gruplar": gruplar, "kor": {"oyuncular": kor},
             "ae_ayar": {g: s["ae"]["ayar"] for g, s in gruplar.items() if s["durum"] == "tamam"},
             "ayar_izgarasi": {"k": list(AYAR_K), "gizli": list(AYAR_GIZLI), "tohumlar": list(AYAR_TOHUMLARI)},
             "pencere": [str(pencere[0]), str(pencere[1])]}
    meta_yaz("dl_deneyi", rapor)
    (MODEL_DIR / ANAHTAR_DOSYASI).write_text(json.dumps({str(k): v for k, v in anahtar.items()}, indent=2),
                                             encoding="utf-8")
    _kart_yaz(rapor)
    yol = _kor_cikti(kor, anahtar, bilgi)
    _yaz(f"bitti. Kör değerlendirme sayfası: {yol}")
    return 0


UYARI_FARKI = 0.05
OY_BICIMI = '"1A 2B 3= …" — her oyuncu numarası bir kez, A / B ya da = (fark yok)'


def oylari_coz(metin, n=20):
    """{no: "A"|"B"|"="}; 1..n her numara tam bir kez. Hatalı → ValueError (beklenen biçimle)."""

    oylar = {}

    for parca in (p for p in re.split(r"[\s,;]+", metin.strip()) if p):
        m = re.fullmatch(r"(\d+)([ABab=])", parca)
        if not m:
            raise ValueError(f"anlaşılmayan oy '{parca}'. Beklenen: {OY_BICIMI}")
        no, oy = int(m.group(1)), m.group(2).upper()
        if not 1 <= no <= n:
            raise ValueError(f"'{parca}': numara 1–{n} arası olmalı")
        if no in oylar:
            raise ValueError(f"{no} numarası iki kez oylanmış")
        oylar[no] = oy

    eksik = sorted(set(range(1, n + 1)) - set(oylar))
    if eksik:
        raise ValueError(f"oyu eksik numaralar: {', '.join(map(str, eksik))}. Beklenen: {OY_BICIMI}")

    return oylar


def _agirlikli(gruplar, yontem, alan):
    toplam = agirlik = 0.0
    for s in gruplar.values():
        if s.get("durum") != "tamam":
            continue
        n = s["pca"]["kendini_bulma"]["tum"]["n"]
        v = s[yontem]["kendini_bulma"]["tum"]["ilk5"] if alan == "ilk5" else s[yontem]["alt_mevki"]
        if v is not None and n:
            toplam += v * n
            agirlik += n
    return toplam / agirlik if agirlik else None


def karar_ver(oylar, anahtar, gruplar):
    """Çoğunluk ("=" sayılmaz): AE fazlaysa ae, değilse pca. AE kazanır ama ölçülerde PCA'dan > UYARI_FARKI
    kötüyse `uyari` dolar (rapor yarısı, kendini bulma n ile ağırlıklı ortalama)."""

    anahtar = {int(k): v for k, v in anahtar.items()}
    secilen = [anahtar[no][oy] for no, oy in oylar.items() if oy in ("A", "B")]
    ae_oy, pca_oy = secilen.count("ae"), secilen.count("pca")
    kazanan = "ae" if ae_oy > pca_oy else "pca"

    uyarilar = []
    if kazanan == "ae":
        for alan, ad in (("ilk5", "kendini bulma ilk 5"), ("alt", "alt mevki uyumu")):
            p, a = _agirlikli(gruplar, "pca", alan), _agirlikli(gruplar, "ae", alan)
            if p is not None and a is not None and p - a > UYARI_FARKI:
                uyarilar.append(f"{ad} AE'de {p - a:.1%} daha düşük (PCA {p:.1%}, AE {a:.1%})")

    return {"ae_oy": ae_oy, "pca_oy": pca_oy, "esit": len(oylar) - ae_oy - pca_oy, "kazanan": kazanan,
            "uyari": "; ".join(uyarilar) or None}


def _similarity_guncelle(alanlar):
    """models/similarity.json'a alanları ekler; diğer alanlar (winner, trained_at, metrikler) aynen kalır."""

    yol = MODEL_DIR / "similarity.json"
    mevcut = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {"model": "similarity"}
    mevcut.update(alanlar)
    yol.write_text(json.dumps(mevcut, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def oyla(metin, onayla=False):
    """0: karar kaydedildi; 2: deney yok / oy hatalı (hiçbir şey yazılmaz); 3: uyarı var, onay bekleniyor
    (oylar deney dosyasına yazılır, similarity.json değişmez)."""

    deney = meta_oku("dl_deneyi")
    anahtar_yolu = MODEL_DIR / ANAHTAR_DOSYASI
    if not deney or not anahtar_yolu.exists():
        print("Deney sonucu bulunamadı: önce `python -m ml.dl_deneyi calistir --oyuncular \"…\"` çalıştırın.")
        return 2

    anahtar = json.loads(anahtar_yolu.read_text(encoding="utf-8"))
    try:
        oylar = oylari_coz(metin, n=len(deney["kor"]["oyuncular"]))
    except ValueError as e:
        print("Oylar kaydedilmedi:", e)
        return 2

    karar = karar_ver(oylar, anahtar, deney["gruplar"])
    karar["onaylandi"] = bool(onayla)
    deney.update({"oylar": {str(k): v for k, v in sorted(oylar.items())}, "karar": karar,
                  "kor_anahtar": {str(k): v for k, v in anahtar.items()}})
    meta_yaz("dl_deneyi", {k: v for k, v in deney.items() if k != "model"})
    _kart_yaz(deney)

    print(f"AE {karar['ae_oy']} · PCA {karar['pca_oy']} · fark yok {karar['esit']} → "
          f"{'autoencoder' if karar['kazanan'] == 'ae' else 'PCA'}")

    if karar["uyari"] and not onayla:
        print("UYARI:", karar["uyari"])
        print("Karar kaydedilmedi. Yine de autoencoder için: `oyla \"…\" --onayla`; PCA kalsın istiyorsanız bir şey yapmayın.")
        return 3

    _similarity_guncelle({"mac12_yontem": karar["kazanan"], "ae_ayar": deney.get("ae_ayar", {})})
    print("models/similarity.json güncellendi. Listeleri yeniden yazmak için: python -m ml.similarity")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m ml.dl_deneyi")
    alt = ap.add_subparsers(dest="komut", required=True)
    c = alt.add_parser("calistir")
    c.add_argument("--oyuncular", required=True, help='"Ad1;Ad2;…" (tam 10)')
    o = alt.add_parser("oyla")
    o.add_argument("oylar", help=OY_BICIMI)
    o.add_argument("--onayla", action="store_true", help="uyarı olsa da autoencoder kararını kaydet")
    arg = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")      # konsol/yönlendirme cp1254 iken "→" yazdırma hatası

    if arg.komut == "calistir":
        return calistir(arg.oyuncular.split(";"))
    return oyla(arg.oylar, arg.onayla)


if __name__ == "__main__":
    sys.exit(main())
