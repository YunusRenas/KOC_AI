"""Benzer oyuncu: oyun profiline göre en yakın oyuncular, iki modelle.

Kullanım:  python -m ml.similarity [--kazanan sezon|mac12]

Modeller (pozisyon grubu başına, birbirinden bağımsız kurulur):
  - sezon: FotMob güncel sezon istatistik yüzdelikleri (aynı pozisyondakilere göre, 90 dk başına)
    + ana pozisyonun saha koordinatı. Kapsam: A/B seviyesi ligler, ≥ MIN_DAKIKA dk.
  - mac12: son 12 ayın maç verisi (core.player_profile_12m) yüzdelikleri + sahadaki yer
    (ısı haritası şerit/üçte bir payları, yoksa Transfermarkt konumu). Kapsam: ≥ 450 dk, TUR2 gibi ligler dahil.
Yöntem: eksik dilimler 50 (nötr) → standartlaştırma → ağırlık → PCA → kosinüs. Her oyuncu için en benzer 50.

Karşılaştırma: en benzer 5'in alt pozisyonu (Transfermarkt) oyuncuyla aynı mı, rastgele 5'e karşı; her model için,
bir de iki modelin ortak kapsadığı oyuncularda. Alt pozisyonu bilinmeyen oyuncu puanlanmaz; puanlanan oyuncunun
alt pozisyonu bilinmeyen komşusu eşleşme sayılmaz (payda n). Ortak kümede yalnız ortak oyuncular puanlanır; komşular
yine tüm grupta aranır (ortak kümeyle sınırlı değil), ortak kümedeki rastgele taban da sezon grubunun tamamından
çekilir. mac12 için ayrıca ısı haritası olmayan oyuncuların en benzer 5'inin kaçı yine ısısız (taban: gruptaki
ısısız payı). Rapor: models/similarity.json + docs/models/similarity.md.

Kazanan: --kazanan ile kaydedilir; argüman yoksa kayıtlı karar, o da yoksa sezon (rapor "seçilmedi" der).
core.player_similar: kazananın kapsadığı oyuncular için kazananın listesi, kapsamadıkları için diğerinin listesi.
"""

import argparse
import json
import logging
import re
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from db import get_connection
from ml.common import KART_DIR, meta_oku, meta_yaz, sql_df

log = logging.getLogger(__name__)



MIN_DAKIKA = 300
MIN_ISTATISTIK = 8
KOMSU = 50          # öneri motorunun "buna benzer" modu filtrelerden sonra yeterli aday bulsun
PCA_VARYANS = 0.90

PROFIL = {
    "Attack": ["goals", "expected_goals", "non_penalty_xg", "shots", "ShotsOnTarget", "assists",
               "expected_assists", "chances_created", "big_chance_created_team_title", "dribbles_succeeded",
               "touches_opp_box", "touches", "successful_passes", "crosses_succeeeded",
               "poss_won_att_3rd_team_title", "aerials_won", "duel_won", "fouls_won", "dispossessed"],
    "Midfield": ["successful_passes", "successful_passes_accuracy", "long_balls_accurate", "line_breaking_passes",
                 "chances_created", "expected_assists", "expected_goals", "shots", "dribbles_succeeded",
                 "touches", "recoveries", "interceptions", "matchstats.headers.tackles", "duel_won",
                 "aerials_won", "crosses_succeeeded", "poss_won_att_3rd_team_title", "fouls"],
    "Defender": ["matchstats.headers.tackles", "interceptions", "clearances", "blocked_shots", "recoveries",
                 "aerials_won", "aerials_won_percent", "duel_won", "duel_won_percent", "dribbled_past",
                 "successful_passes", "successful_passes_accuracy", "long_balls_accurate",
                 "line_breaking_passes", "crosses_succeeeded", "chances_created", "dribbles_succeeded", "touches"],
    "Goalkeeper": ["saves", "save_percentage", "goals_prevented", "goals_conceded", "clean_sheet_team_title",
                   "keeper_sweeper", "keeper_high_claim", "successful_passes", "successful_passes_accuracy",
                   "long_balls_accurate"],
}
GRUP_ESLESME = {"Attack": "ATT", "Midfield": "MID", "Defender": "DEF", "Goalkeeper": "GK"}
MODELLER = ("sezon", "mac12")
KONUM_AGIRLIGI = 2.0   # saha konumu, tek bir istatistiğin 2 katı ağırlıkta


def veri(conn):
    return sql_df(conn, """
        SELECT p.id AS player_id, p.position, p.sub_position, s.minutes, s.stats,
               pos.pitch_x, pos.pitch_y
        FROM core.players p
        JOIN LATERAL (
            SELECT minutes, stats FROM core.player_season_stats
            WHERE player_id = p.id AND source = 'fotmob'
            ORDER BY season DESC, updated_at DESC LIMIT 1) s ON true
        LEFT JOIN LATERAL (
            SELECT pitch_x, pitch_y FROM core.player_positions
            WHERE player_id = p.id AND is_main LIMIT 1) pos ON true
        WHERE p.is_active AND p.position IS NOT NULL
    """)


def profil_matrisi(df, istatistikler):
    """Satır: oyuncu, sütun: istatistik yüzdelik dilimi (0-100) + konum. Yetersiz verili oyuncular atılır."""

    def dilim(stats, anahtar):
        kalem = (stats or {}).get(anahtar) or {}
        return kalem.get("pct90", kalem.get("pct"))

    M = pd.DataFrame(
        [[dilim(s, k) for k in istatistikler] for s in df.stats],
        columns=istatistikler, index=df.player_id,
    ).astype(float)

    yeterli = (M.notna().sum(axis=1) >= MIN_ISTATISTIK).to_numpy() & (df.minutes.fillna(0) >= MIN_DAKIKA).to_numpy()
    M = M[yeterli].fillna(50.0)
    konum = df.set_index("player_id").loc[M.index, ["pitch_x", "pitch_y"]].astype(float)
    M["konum_x"] = konum.pitch_x.fillna(0.5).to_numpy() * 100
    M["konum_y"] = konum.pitch_y.fillna(0.5).to_numpy() * 100
    return M


@dataclass
class Gomucu:
    """Kurulmuş bir gömme: aynı sütunlu herhangi bir matrisi birim uzunluk satırlara çevirir."""

    ad: str
    bilesen: int
    donustur: Callable[[pd.DataFrame], np.ndarray]


def birim(E):
    return E / np.linalg.norm(E, axis=1, keepdims=True).clip(min=1e-9)


def standart_agirlikli(M, agirliklar=None):
    """(Z, uygula): M'nin standart + ağırlıklı hali ve aynı ölçek/ağırlığı başka bir matrise uygulayan fonksiyon.

    agirliklar: {sütun: ağırlık}; None → konum_x / konum_y için KONUM_AGIRLIGI (sezon modeli)."""

    from sklearn.preprocessing import StandardScaler

    if agirliklar is None:
        agirliklar = {"konum_x": KONUM_AGIRLIGI, "konum_y": KONUM_AGIRLIGI}

    olcek = StandardScaler().fit(M.to_numpy())
    w = np.ones(M.shape[1])
    for sutun, agirlik in agirliklar.items():
        w[M.columns.get_loc(sutun)] = agirlik
    sutunlar = list(M.columns)

    def uygula(M2):
        return olcek.transform(M2[sutunlar].to_numpy()) * w

    return uygula(M), uygula


def pca_kur(M, agirliklar=None):
    """Standartlaştır → sütun ağırlıkla → PCA (%90 varyans); dönüştürücü birim uzunluk satırlar verir."""

    from sklearn.decomposition import PCA

    Z, uygula = standart_agirlikli(M, agirliklar)
    pca = PCA(n_components=PCA_VARYANS, svd_solver="full").fit(Z)

    return Gomucu("pca", int(pca.n_components_), lambda M2: birim(pca.transform(uygula(M2))))


def gomme(M, agirliklar=None):
    """(E, bileşen sayısı): `pca_kur` ile M'nin kendi gömmesi."""

    g = pca_kur(M, agirliklar)
    return g.donustur(M), g.bilesen


def komsular(E, k=KOMSU):
    """Kosinüs benzerliği (birim vektörlerde iç çarpım); kendisi hariç en yakın k."""

    S = E @ E.T
    np.fill_diagonal(S, -np.inf)
    k = min(k, len(E) - 1)
    sira = np.argpartition(-S, k, axis=1)[:, :k]
    skor = np.take_along_axis(S, sira, axis=1)
    duzen = np.argsort(-skor, axis=1)
    return np.take_along_axis(sira, duzen, axis=1), np.take_along_axis(skor, duzen, axis=1)


def _biliniyor(alt):
    return alt is not None and alt != "?"


def alt_pozisyon_uyumu(alt_poz, sira, rng, n=5):
    """En benzer n komşunun aynı alt pozisyonda olma oranı vs aynı gruptan rastgele n.

    Alt pozisyonu bilinmeyen ("?") oyuncu puanlanmaz; bilinmeyen komşu eşleşme sayılmaz (payda n).
    Puanlanan oyuncu yoksa (None, None)."""

    alt = np.asarray(alt_poz, dtype=object)
    puanli = [i for i in range(len(alt)) if _biliniyor(alt[i])]

    if not puanli:
        return None, None

    model = np.mean([np.mean(alt[sira[i, :n]] == alt[i]) for i in puanli])
    rastgele = np.mean([np.mean(alt[rng.choice(np.delete(np.arange(len(alt)), i), n, replace=False)] == alt[i])
                        for i in puanli])
    return float(model), float(rastgele)


def isisiz_komsu_orani(isi, sira, n=5):
    """Isı haritası olmayan oyuncuların en benzer n komşusunun ısısız olma oranı (ortalama). Isısız yoksa None.

    isi: satır başına bool (ısı haritası var mı); sira: komşu satır indeksleri."""

    isi = np.asarray(isi, dtype=bool)
    oranlar = [np.mean(~isi[sira[i, :n]]) for i in np.flatnonzero(~isi)]
    return float(np.mean(oranlar)) if oranlar else None


def kur(M, agirliklar, gomucu=None):
    """Bir mevki grubu için gömme + komşular. Satır sırası M.index ile aynıdır.

    gomucu verilmezse PCA (`pca_kur`) kurulur."""

    g = gomucu or pca_kur(M, agirliklar)
    sira, skor = komsular(g.donustur(M))
    return {"ids": M.index.to_numpy(), "sira": sira, "skor": skor, "bilesen": int(g.bilesen)}


def uyum_kumede(ids, sira, alt_poz, secili, n=5):
    """En benzer n komşunun aynı alt pozisyonda olma oranı; yalnız `secili` ve alt pozisyonu bilinen oyuncular.
    Komşular `ids` grubunun tamamından gelir (secili ile sınırlı değil); bilinmeyen komşu eşleşme sayılmaz. Boş → None."""

    oranlar = []

    for i, oyuncu in enumerate(ids):
        kendi = alt_poz.get(int(oyuncu), "?")
        if int(oyuncu) in secili and _biliniyor(kendi):
            oranlar.append(np.mean([alt_poz.get(int(ids[j]), "?") == kendi for j in sira[i, :n]]))

    return float(np.mean(oranlar)) if oranlar else None


def rastgele_kumede(ids, alt_poz, secili, rng, n=5):
    """`secili` ve alt pozisyonu bilinen oyuncular için aynı grubun tamamından (ids) rastgele n oyuncunun aynı alt
    pozisyonda olma oranı; bilinmeyen aday eşleşme sayılmaz. Boş → None."""

    ids = np.asarray(ids)
    oranlar = []

    for oyuncu in ids:
        kendi = alt_poz.get(int(oyuncu), "?")
        if int(oyuncu) in secili and _biliniyor(kendi):
            aday = ids[ids != oyuncu]
            oranlar.append(np.mean([alt_poz.get(int(j), "?") == kendi for j in rng.choice(aday, n, replace=False)]))

    return float(np.mean(oranlar)) if oranlar else None


def _kazanan_sec(arg_kazanan, onceki):
    """(kazanan, secildi): argüman > kayıtlı `winner` > sezon (seçilmedi)."""

    kazanan = arg_kazanan or (onceki or {}).get("winner")

    return (kazanan, True) if kazanan in MODELLER else ("sezon", False)


def satirlar(sonuc, model):
    """(player_id, similar_id, score, rank, model) satırları."""

    ids, sira, skor = sonuc["ids"], sonuc["sira"], sonuc["skor"]

    return [(int(ids[i]), int(ids[sira[i, r]]), round(float(skor[i, r]), 4), r + 1, model)
            for i in range(len(ids)) for r in range(sira.shape[1])]


def birlestir(kazanan, diger):
    """Kazananın kapsadığı oyuncular için kazananın satırları + yalnız diğerinin kapsadıkları için diğerinin satırları."""

    kapsanan = {s[0] for s in kazanan}

    return list(kazanan) + [s for s in diger if s[0] not in kapsanan]


def yaz(conn, satirlar, tablo="core.player_similar"):
    """Tabloyu tek işlemde yeniden yazar (DELETE + INSERT). Hata → rollback, günlük, yeniden fırlatılır."""

    from psycopg2.extras import execute_values

    # tablo adı içeride sabit; yine de SQL'e basmadan önce yalın tanımlayıcı mı diye bak
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?", tablo):
        raise ValueError(f"geçersiz tablo adı: {tablo!r}")

    if not satirlar:
        raise ValueError("yazılacak satır yok; tablo değişmedi")

    try:
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {tablo};")
            execute_values(cur, f"INSERT INTO {tablo} (player_id, similar_id, score, rank, model) VALUES %s",
                           satirlar, page_size=10000)
        conn.commit()
    except Exception:
        log.exception("%s yazılamadı; tablo değişmedi", tablo)
        try:
            conn.rollback()
        except Exception:
            log.exception("rollback da başarısız")
        raise


def _modelleri_kur(sezon_df, mac_df, mac12_yontem="pca", ae_ayar=None):
    """({model: {grup: sonuc}}, mac12'de gerçekte kullanılan yöntem); grupta KOMSU + 5'ten az oyuncu varsa o model
    o grupta yok.

    mac12_yontem="ae": mac12 gömmesi autoencoder (Aşama 9 DL deneyi kararı, ae_ayar[grup] = {"k", "gizli"}).
    torch yoksa (CI, sunucu) PCA'ya düşer; ayarı olmayan grup PCA kalır. sezon modeli hep PCA."""

    from ml import similarity_ae
    from ml.similarity_mac12 import BOLGE_AGIRLIGI, BOLGE_SUTUNLARI, MAC12_PROFIL, mac12_matrisi

    konum = {"konum_x": KONUM_AGIRLIGI, "konum_y": KONUM_AGIRLIGI}
    bolge = {c: BOLGE_AGIRLIGI for c in BOLGE_SUTUNLARI}
    sonuc = {"sezon": {}, "mac12": {}}

    kullanilan = "pca"
    if mac12_yontem == "ae":
        if similarity_ae.torch_var():
            kullanilan = "ae"
        else:
            log.warning("mac12_yontem=ae kayıtlı ama torch kurulu değil; mac12 PCA ile kuruluyor")

    for grup, kisa in GRUP_ESLESME.items():
        M = profil_matrisi(sezon_df[sezon_df.position == grup], PROFIL[grup])
        if len(M) >= KOMSU + 5:
            sonuc["sezon"][grup] = kur(M, konum)

        M = mac12_matrisi(mac_df[mac_df.position_group == kisa], MAC12_PROFIL[kisa])
        if len(M) >= KOMSU + 5:
            gomucu = None
            ayar = (ae_ayar or {}).get(grup)
            if kullanilan == "ae" and ayar:
                gomucu = similarity_ae.ae_kur(M, bolge, ayar["k"], ayar["gizli"])
            elif kullanilan == "ae":
                log.warning("%s için AE ayarı yok; mac12 bu grupta PCA", grup)
            sonuc["mac12"][grup] = {**kur(M, bolge, gomucu), "isi": M.attrs["isi"]}

    return sonuc, kullanilan


def _rapor_alanlari_tasi(onceki, rapor):
    """DL deneyi kararını (mac12_yontem, ae_ayar) yeni rapora taşır; diğer alanlara dokunmaz."""

    for alan in ("mac12_yontem", "ae_ayar"):
        if (onceki or {}).get(alan) is not None:
            rapor[alan] = onceki[alan]


def _yuvarla(v):
    return None if v is None else round(v, 3)


def _metrikler(modeller, alt_poz, rng):
    """Model + grup başına alt mevki uyumu; ortak kümede iki modelin uyumu."""

    metrik, ortak = {m: {} for m in MODELLER}, {}

    for m in MODELLER:
        for grup, s in modeller[m].items():
            uyum, rastgele = alt_pozisyon_uyumu([alt_poz.get(int(i), "?") for i in s["ids"]], s["sira"], rng)
            metrik[m][grup] = {"oyuncu": int(len(s["ids"])), "pca_bilesen": s["bilesen"],
                               "alt_pozisyon_uyumu_top5": _yuvarla(uyum), "rastgele": _yuvarla(rastgele)}

            if "isi" in s:
                isi = np.asarray(s["isi"], dtype=bool)
                metrik[m][grup].update({"isisiz_oyuncu": int((~isi).sum()), "isisiz_pay": round(float((~isi).mean()), 3),
                                        "isisiz_komsu_orani_top5": _yuvarla(isisiz_komsu_orani(isi, s["sira"]))})

    for grup in modeller["sezon"]:
        if grup not in modeller["mac12"]:
            continue

        kume = set(map(int, modeller["sezon"][grup]["ids"])) & set(map(int, modeller["mac12"][grup]["ids"]))
        degerler = {m: uyum_kumede(modeller[m][grup]["ids"], modeller[m][grup]["sira"], alt_poz, kume) for m in MODELLER}
        rastgele = rastgele_kumede(modeller["sezon"][grup]["ids"], alt_poz, kume, rng)
        ortak[grup] = {"oyuncu": len(kume), **{m: None if v is None else round(v, 3) for m, v in degerler.items()},
                       "rastgele": None if rastgele is None else round(rastgele, 3)}

    return metrik, ortak


def _kapsam(modeller, lig):
    """{model: {lig: oyuncu}}; lig = oyuncunun kulübünün competition_key'i."""

    kapsam = {}

    for m in MODELLER:
        sayac = {}
        for s in modeller[m].values():
            for i in s["ids"]:
                anahtar = lig.get(int(i)) or "?"
                sayac[anahtar] = sayac.get(anahtar, 0) + 1
        kapsam[m] = dict(sorted(sayac.items(), key=lambda x: -x[1]))

    return kapsam


def _komsu_kimlikleri(modeller, m, oyuncu, n=5):
    for s in modeller[m].values():
        konum = np.flatnonzero(s["ids"] == oyuncu)
        if len(konum):
            return [int(s["ids"][j]) for j in s["sira"][konum[0], :n]]
    return []


def _ornekler(conn, modeller, mac_df, lig):
    """Haaland, Saka, TUR2 ve SRB1 örnekleri; bulunamayan atlanır."""

    adaylar = []

    for etiket in ("Haaland", "Saka"):
        d = sql_df(conn, "SELECT id FROM core.players WHERE name ILIKE %s AND is_active "
                         "ORDER BY market_value_eur DESC NULLS LAST LIMIT 1", (f"%{etiket}%",))
        if len(d):
            adaylar.append((etiket, int(d.id.iloc[0])))

    kapsanan = {int(i) for s in modeller["mac12"].values() for i in s["ids"]}
    for kod in ("TUR2", "SRB1"):
        d = mac_df[mac_df.player_id.isin(kapsanan) & mac_df.player_id.map(lambda i: lig.get(int(i)) == kod)]
        if len(d):
            adaylar.append((kod, int(d.sort_values("minutes", ascending=False).player_id.iloc[0])))

    ham = [(e, o, {m: _komsu_kimlikleri(modeller, m, o) for m in MODELLER}) for e, o in adaylar]
    ham = [x for x in ham if any(x[2].values())]
    ids = {o for _, o, _ in ham} | {i for _, _, l in ham for v in l.values() for i in v}

    if not ids:
        return []

    ad = dict(sql_df(conn, "SELECT id, name FROM core.players WHERE id = ANY(%s)", (sorted(ids),)).values.tolist())

    return [{"etiket": e, "oyuncu": ad.get(o, "?"), **{m: [ad.get(i, "?") for i in l[m]] for m in MODELLER}}
            for e, o, l in ham]


def _kart_yaz(rapor, kazanan, secildi):
    def yuzde(v):
        return "—" if v is None else f"{v:.1%}"

    def tablo(m):
        return "\n".join(f"| {g} | {r['oyuncu']:,} | {r['pca_bilesen']} | **{yuzde(r['alt_pozisyon_uyumu_top5'])}** "
                         f"| {yuzde(r['rastgele'])} |" for g, r in rapor["metrics"][m].items())

    isisiz = "\n".join(f"| {g} | {r['isisiz_oyuncu']:,} | {yuzde(r['isisiz_pay'])} | {yuzde(r['isisiz_komsu_orani_top5'])} |"
                       for g, r in rapor["metrics"]["mac12"].items() if "isisiz_oyuncu" in r)

    kapsam_s, kapsam_m = rapor["coverage"]["sezon"], rapor["coverage"]["mac12"]
    ortak = "\n".join(f"| {g} | {r['oyuncu']:,} | {yuzde(r['sezon'])} | {yuzde(r['mac12'])} | {yuzde(r.get('rastgele'))} |"
                      for g, r in rapor["common"].items())
    ligler = sorted(set(kapsam_s) | set(kapsam_m), key=lambda k: -(kapsam_s.get(k, 0) + kapsam_m.get(k, 0)))
    kapsam = "\n".join(f"| {k} | {kapsam_s.get(k, 0)} | {kapsam_m.get(k, 0)} |" for k in ligler)
    ornek = "\n".join(f"| {e['etiket']} ({e['oyuncu']}) | {', '.join(e['sezon']) or '—'} | {', '.join(e['mac12']) or '—'} |"
                      for e in rapor["examples"])
    karar = (f"Kazanan: **{kazanan}** (kayıtlı karar)." if secildi
             else f"Kazanan henüz seçilmedi; geçici olarak **{kazanan}** kullanıldı. "
                  "Seçmek için: `python -m ml.similarity --kazanan sezon|mac12`.")
    yontem = {"ae": "autoencoder", "pca": "PCA"}
    kullanilan = rapor.get("mac12_yontem_kullanilan", "pca")
    karar += (f"\n\nmac12 gömme yöntemi: **{yontem.get(kullanilan, kullanilan)}** "
              "(Aşama 9 DL deneyi, bkz. [dl_deneyi.md](dl_deneyi.md)).")
    if rapor.get("mac12_yontem") == "ae" and kullanilan != "ae":
        karar += " Not: kayıtlı karar autoencoder, ama bu çalıştırmada torch olmadığı için PCA kullanıldı."

    (KART_DIR / "similarity.md").write_text(f"""# Model kartı: Benzer oyuncu

`python -m ml.similarity [--kazanan sezon|mac12]`

## Ne yapar
Oyuncunun oyun profiline en yakın 50 oyuncuyu bulur. Sadece aynı pozisyon grubunda arar (komşular grubun
tamamında aranır; "ortak küme" ile sınırlı değildir).
İki model kurulur ve karşılaştırılır:

- **sezon**: FotMob güncel sezon istatistiklerinin yüzdelik dilimleri + ana konumun saha koordinatı
  (konuma ×{KONUM_AGIRLIGI} ağırlık). Kapsam: bu sezon ≥ {MIN_DAKIKA} dk (A/B seviyesi ligler).
- **mac12**: son 12 ayın maç verisinden yüzdelikler (`core.player_profile_12m`) + sahadaki yer
  (ısı haritası şerit/üçte bir payları; ısı haritası yoksa aynı alt mevkideki ısılı oyuncuların ortalaması,
  yetmezse aynı saha hücresindekilerin, o da yoksa Transfermarkt konumundan). Kapsam: ≥ 450 dk.

Ortak yöntem: eksik dilim = 50 → standartlaştırma → ağırlık → PCA (%{int(PCA_VARYANS * 100)} varyans) → kosinüs.
Bir grupta {KOMSU + 5}'ten az oyuncu varsa o model o grupta yok.

## Karar
{karar}

`core.player_similar`: kazananın kapsadığı oyuncular için kazananın listesi; kazananın kapsamadığı ama diğer
modelin kapsadığı oyuncular için diğerinin listesi (`model` sütunu hangisi olduğunu söyler).

## Doğrulama: en benzer 5 oyuncu aynı alt pozisyonda mı?
Alt pozisyonu bilinmeyen oyuncu puanlanmaz; puanlanan oyuncunun alt pozisyonu bilinmeyen komşusu eşleşme sayılmaz
(payda 5). Bu yüzden `sezon` sayıları önceki karttakilerden farklıdır (düzeltme kasıtlıdır).

### sezon
| Grup | Oyuncu | Bileşen (k) | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
{tablo('sezon')}

### mac12
| Grup | Oyuncu | Bileşen (k) | Benzerlik modeli | Rastgele 5 |
|---|---|---|---|---|
{tablo('mac12')}

#### mac12: ısı haritası olmayan oyuncular
Isısız oyuncunun en benzer 5'inin kaçı yine ısısız? "Taban", gruptaki ısısız oyuncu payıdır; komşu oranı tabanın
çok üstündeyse ısısız oyuncular birbirine kümeleniyor demektir.

| Grup | Isısız oyuncu | Taban (gruptaki pay) | Komşuların ısısız oranı |
|---|---|---|---|
{isisiz}

### Ortak kapsanan oyuncular
Yalnız iki modelde de bulunan oyuncular puanlanır; komşuları yine kendi modelinin tüm grubunda aranır
(ortak kümeyle sınırlı değil). Ortak kümedeki rastgele taban, sezon grubunun tamamından çekilir.

| Grup | Ortak oyuncu | sezon | mac12 | Rastgele 5 |
|---|---|---|---|---|
{ortak}

## Kapsam (lig başına oyuncu)
| Lig | sezon | mac12 |
|---|---|---|
{kapsam}

## Örnekler (ilk 5)
| Oyuncu | sezon | mac12 |
|---|---|---|
{ornek}

## Sınırlar
- sezon modeli yalnız güncel sezonu görür; sezon başında profiller az maça dayanır.
- C seviyesi liglerde (sadece gol/asist/kart) sezon modeli yok; TUR2 gibi ligler artık `mac12` ile
  kapsanıyor (maç verisi olan oyuncular).
- Benzerlik "oyun tarzı"dır, "kalite" değil: zayıf ligdeki benzer profilli oyuncu daha düşük seviyede
  olabilir; öneri motoru lig gücü ve adil değeri ayrıca hesaba katar.
""", encoding="utf-8")


def main(argv=None):
    from ml.similarity_mac12 import mac12_veri

    ap = argparse.ArgumentParser()
    ap.add_argument("--kazanan", choices=MODELLER)
    arg = ap.parse_args(argv)

    onceki = meta_oku("similarity") or {}
    kazanan, secildi = _kazanan_sec(arg.kazanan, onceki)
    diger = "mac12" if kazanan == "sezon" else "sezon"

    conn = get_connection()
    rng = np.random.default_rng(0)

    try:
        sezon_df, mac_df = veri(conn), mac12_veri(conn)
        modeller, kullanilan = _modelleri_kur(sezon_df, mac_df, onceki.get("mac12_yontem", "pca"),
                                              onceki.get("ae_ayar"))

        oyuncular = sql_df(conn, "SELECT p.id, p.sub_position, cl.competition_key FROM core.players p "
                                 "LEFT JOIN core.clubs cl ON cl.id = p.current_club_id")
        alt_poz = {int(i): (a or "?") for i, a in zip(oyuncular.id, oyuncular.sub_position)}
        lig = {int(i): k for i, k in zip(oyuncular.id, oyuncular.competition_key) if k}

        metrik, ortak = _metrikler(modeller, alt_poz, rng)
        rapor = {"metrics": metrik, "common": ortak, "coverage": _kapsam(modeller, lig),
                 "examples": _ornekler(conn, modeller, mac_df, lig),
                 "min_minutes": MIN_DAKIKA, "neighbors": KOMSU, "mac12_yontem_kullanilan": kullanilan}
        _rapor_alanlari_tasi(onceki, rapor)
        if secildi:
            rapor["winner"] = kazanan

        liste = {m: [s for g in modeller[m].values() for s in satirlar(g, m)] for m in MODELLER}
        yaz(conn, birlestir(liste[kazanan], liste[diger]))
    finally:
        conn.close()

    meta_yaz("similarity", rapor)
    _kart_yaz(rapor, kazanan, secildi)
    print(json.dumps({"metrics": metrik, "common": ortak, "winner": kazanan if secildi else None},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
