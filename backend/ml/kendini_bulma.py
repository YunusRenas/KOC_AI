"""Kendini bulma testi: oyuncunun maçları ikiye bölünür; ilk yarıya en benzer bulunan, kendi ikinci yarısı mı?

Yarımlar: oyuncunun son 12 ay maçları (tarih, maç sırasıyla) dönüşümlü A/B (form dalgalanması iki yarıya eşit
dağılsın diye). Yarım profilin yüzdeliği, oyuncunun TAM profil ana ligi + mevki grubundaki akranların
(≥ ESIK_DAKIKA) tam 12 ay p90 değerlerine göre hesaplanır; akranların yarımlarına göre değil (küçük liglerde
grup EN_AZ_GRUP'un altına düşüp sütunlar 50'ye dolar, yarımlar yapay olarak birbirine yaklaşırdı).
Saha bölgeleri yarımın kendi dokunuşlarından; dokunuş yoksa tam profildeki bölge satırı.

Her şey bellekte; veritabanına yazılmaz.
"""

import numpy as np
import pandas as pd

from features.match_profile import (
    EN_AZ_GRUP, ESIK_DAKIKA, TERS, istatistik_toplamlari, izgara, oyuncu_istatistikleri, tum_sutunlar, yuzdelik,
)
from ml.common import sql_df
from ml.similarity_mac12 import BOLGE_SUTUNLARI, _isi_bolgesi
from opponent_play import izgara_ozeti


def yarimlara_bol(maclar):
    """player_id, match_id, date → aynı index'le "A"/"B": oyuncu başına (date, match_id) sırasında tek sıra A."""

    sirali = maclar.sort_values(["player_id", "date", "match_id"])
    sira = sirali.groupby("player_id").cumcount()
    return sira.map(lambda i: "A" if i % 2 == 0 else "B").reindex(maclar.index)


def yarim_istatistikleri(stats):
    """Maç satırları (+ `yarim`) → {oyuncu: {"A": {"minutes", "stats"}, "B": …}}; stats = oyuncu_istatistikleri."""

    toplam = istatistik_toplamlari(stats, ["player_id", "yarim"])
    sonuc = {}

    for (oyuncu, yarim), satir in toplam.iterrows():
        sonuc.setdefault(int(oyuncu), {})[yarim] = {"minutes": float(satir["dakika"]),
                                                    "stats": oyuncu_istatistikleri(satir)}

    return sonuc


def referans_yuzdelikleri(yarimlar, tam, istatistikler):
    """Her yarımın stats[ad]["percentile"] alanını tam profil akranlarına göre doldurur (yerinde); yarimlar döner.

    tam: player_id, competition_ref, position_group, minutes, stats (tam 12 ay profili, `mac12_veri` satırları)."""

    anahtar = {int(p): (l, g) for p, l, g in zip(tam.player_id, tam.competition_ref, tam.position_group)}
    gruplar = {}

    for l, g, dk, st in zip(tam.competition_ref, tam.position_group, tam.minutes, tam.stats):
        if (dk or 0) < ESIK_DAKIKA:
            continue
        for ad in istatistikler:
            d = ((st or {}).get(ad) or {}).get("p90")
            if d is not None:
                gruplar.setdefault((l, g, ad), []).append(float(d))

    for oyuncu, iki in yarimlar.items():
        k = anahtar.get(int(oyuncu))
        for yarim in iki.values():
            for ad in istatistikler:
                kalem = yarim["stats"].setdefault(ad, {"p90": None, "percentile": None})
                grup = gruplar.get((*k, ad), []) if k else []
                d = kalem.get("p90")
                kalem["percentile"] = (yuzdelik(float(d), grup, ters=ad in TERS)
                                       if d is not None and len(grup) >= EN_AZ_GRUP else None)

    return yarimlar


def izgaralari_topla(touches, toplam):
    """player_id, yarim, xs, ys satırlarını {(oyuncu, yarim): ızgara} sözlüğüne ekler (yerinde); toplam döner.

    Lig lig çağrılır ki ham dokunuşlar (12 ayda ~135 bin satır) aynı anda bellekte tutulmasın."""

    for oyuncu, yarim, xs, ys in zip(touches["player_id"], touches["yarim"], touches["xs"], touches["ys"]):
        if xs is None or len(xs) == 0:
            continue
        g = np.asarray(izgara(xs, ys), dtype=int)
        k = (int(oyuncu), yarim)
        toplam[k] = toplam[k] + g if k in toplam else g

    return toplam


def bolgelere_cevir(izgaralar):
    """{(oyuncu, yarim): ızgara} → {(oyuncu, yarim): 6 bölge payı ya da None}."""

    return {k: _isi_bolgesi(izgara_ozeti(g.tolist())) for k, g in izgaralar.items()}


def yarim_bolgeleri(touches):
    """player_id, yarim, xs, ys → {(oyuncu, yarim): 6 bölge payı ya da None}."""

    return bolgelere_cevir(izgaralari_topla(touches, {}))


def yarim_matrisi(yarimlar, bolgeler, tam_M, yarim):
    """tam_M ile aynı sütunlar; satırlar: iki yarısı da ≥ ESIK_DAKIKA olan tam_M oyuncuları (tam_M sırasıyla).

    Eksik yüzdelik → 50; yarımın ısı bölgesi yoksa tam_M'deki bölge satırı. attrs["isi"]: yarımın kendi ısısı var mı."""

    istatistikler = [c for c in tam_M.columns if c not in BOLGE_SUTUNLARI]
    satirlar, isi, ids = [], [], []

    for oyuncu in tam_M.index:
        iki = yarimlar.get(int(oyuncu), {})
        if not all(iki.get(y, {}).get("minutes", 0) >= ESIK_DAKIKA for y in ("A", "B")):
            continue

        st = iki[yarim]["stats"]
        degerler = []
        for ad in istatistikler:
            v = (st.get(ad) or {}).get("percentile")
            degerler.append(50.0 if v is None else float(v))

        b = bolgeler.get((int(oyuncu), yarim))
        isi.append(b is not None)
        degerler += list(b) if b is not None else list(tam_M.loc[oyuncu, BOLGE_SUTUNLARI])
        satirlar.append(degerler)
        ids.append(oyuncu)

    M = pd.DataFrame(satirlar, columns=list(tam_M.columns), index=pd.Index(ids, name=tam_M.index.name), dtype=float)
    M = M[list(tam_M.columns)]
    M.attrs["isi"] = np.array(isi, dtype=bool)
    return M


def kendini_bulma(EA, EB, sorgu):
    """EA[i], EB[i] aynı oyuncunun yarımları (birim vektör). Sorgu oyuncusunun A'sına göre tüm B'ler sıralanır.

    Sıra 1'den başlar; eşit puanlar lehine sayılır (kendinden kesin büyük olanlar + 1)."""

    sorgu = np.asarray(sorgu, dtype=bool)
    idx = np.flatnonzero(sorgu)
    havuz = len(EB)

    if len(idx) == 0:
        return {"n": 0, "havuz": havuz, "ilk1": None, "ilk5": None, "ortanca_sira": None,
                "rastgele_ilk1": 1 / havuz if havuz else None, "rastgele_ilk5": min(5, havuz) / havuz if havuz else None}

    S = EA[idx] @ EB.T
    kendi = S[np.arange(len(idx)), idx]
    sira = 1 + (S > kendi[:, None] + 1e-12).sum(axis=1)

    return {"n": int(len(idx)), "havuz": int(havuz), "ilk1": float(np.mean(sira <= 1)),
            "ilk5": float(np.mean(sira <= 5)), "ortanca_sira": float(np.median(sira)),
            "rastgele_ilk1": 1 / havuz, "rastgele_ilk5": min(5, havuz) / havuz}


def yarim_verisi_oku(conn, oyuncular, pencere):
    """(stats, izgaralar) — stats'ta `yarim` sütunu; izgaralar {(oyuncu, yarim): ızgara}. Önce tüm liglerden
    yalnız maç listesi okunup yarımlara bölünür; sonra istatistik ve dokunuşlar LİG LİG okunur, dokunuşlar
    okunduğu ligde ızgaraya çevrilip bırakılır (bellek)."""

    baslangic, bitis = pencere
    oyuncular = [int(o) for o in oyuncular]
    maclar = sql_df(conn, """
        SELECT player_id, match_id, date, competition_ref FROM core.match_player_stats
        WHERE player_id = ANY(%s) AND date BETWEEN %s AND %s AND minutes > 0 AND competition_ref IS NOT NULL
    """, (oyuncular, baslangic, bitis))
    maclar["yarim"] = yarimlara_bol(maclar)
    anahtar = maclar[["player_id", "match_id", "yarim"]]

    sutunlar = ", ".join(tum_sutunlar())
    stats, izgaralar = [], {}

    for lig in sorted(maclar.competition_ref.unique()):
        s = sql_df(conn, f"""
            SELECT player_id, match_id, minutes, {sutunlar} FROM core.match_player_stats
            WHERE competition_ref = %s AND player_id = ANY(%s) AND date BETWEEN %s AND %s AND minutes > 0
        """, (lig, oyuncular, baslangic, bitis))
        stats.append(s.merge(anahtar, on=["player_id", "match_id"]))

        t = sql_df(conn, """
            SELECT player_id, match_id, xs, ys FROM core.match_player_touches
            WHERE competition_ref = %s AND player_id = ANY(%s) AND date BETWEEN %s AND %s
        """, (lig, oyuncular, baslangic, bitis))
        izgaralari_topla(t.merge(anahtar, on=["player_id", "match_id"]), izgaralar)
        del t

    bos_s = pd.DataFrame(columns=["player_id", "match_id", "minutes", *tum_sutunlar(), "yarim"])
    return (pd.concat(stats, ignore_index=True) if stats else bos_s), izgaralar
