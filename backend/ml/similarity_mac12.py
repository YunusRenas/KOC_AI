"""Benzer oyuncu, `mac12` modeli: son 12 ayın maç verisinden (core.player_profile_12m) özellikler.

Profil (mevki grubu içinde):
  - 12 aylık istatistik yüzdelikleri (eksik → 50)
  - sahadaki yer: 6 sayı (sol/orta/sağ + kendi/orta/hücum üçte biri payı, 0-100). Isı haritası yoksa
    aynı gruptaki aynı alt mevkideki ısılı oyuncuların ortalaması; o hücrede < MIN_ES_ISI oyuncu varsa
    ana mevkinin saha hücresindeki ısılıların ortalaması; o da boşsa Transfermarkt koordinatından kaba
    tahmin (`tm_bolgeleri`: gerçek ısı dağılımından farklı ölçekte, bu yüzden son çare).
"""

import numpy as np
import pandas as pd

from ml.common import sql_df
from ml.similarity import KONUM_AGIRLIGI, MIN_ISTATISTIK

MIN_DAKIKA_MAC12 = 450
MIN_ES_ISI = 5      # ısısız oyuncunun bölgesini ortalamayla doldurmak için hücrede gereken ısılı oyuncu

MAC12_PROFIL = {
    "ATT": ["total_shots", "xg", "chances_created", "xa", "touches_opp_box", "dribbles", "passes_final_third",
            "crosses", "touches", "was_fouled", "aerial_duels", "dispossessed", "recoveries"],
    "MID": ["passes", "passes_final_third", "long_balls", "chances_created", "xa", "touches", "dribbles",
            "total_shots", "xg", "recoveries", "interceptions", "tackles", "duels_won", "aerial_duels",
            "dispossessed"],
    "DEF": ["tackles", "interceptions", "clearances", "blocks", "recoveries", "aerial_duels", "ground_duels",
            "dribbled_past", "passes", "long_balls", "passes_final_third", "crosses", "dribbles", "touches"],
    "GK": ["saves", "saves_inside_box", "goals_prevented", "goals_conceded", "high_claims", "sweeper_actions",
           "punches", "passes", "long_balls"],
}

BOLGE_SUTUNLARI = ["bolge_left", "bolge_center", "bolge_right", "bolge_own", "bolge_middle", "bolge_final"]
# 6 bölge sütununun ağırlık karelerinin toplamı (varyans katkısı) eski 2 konum sütununun toplamına eşit
BOLGE_AGIRLIGI = KONUM_AGIRLIGI * np.sqrt(2 / 6)


def _uclu(dilim):
    """Düşen dilim (0,1,2) → 100, komşu dilim(ler) → 25, diğeri 0; toplam 100'e normalize."""

    ham = [100.0 if i == dilim else 25.0 if abs(i - dilim) == 1 else 0.0 for i in range(3)]
    toplam = sum(ham)
    return [h * 100 / toplam for h in ham]


def tm_bolgeleri(pitch_x, pitch_y):
    """Koordinattan [sol, orta, sağ, kendi, orta, hücum] payları. Eksik koordinat → 0,5.

    pitch_x: 0 sol → 1 sağ. pitch_y: 0 rakip kale → 1 kendi kale (d = 1 - pitch_y kendi kaleden uzaklık)."""

    serit, ucte = _hucre(0.5 if _bos(pitch_x) else pitch_x, 0.5 if _bos(pitch_y) else pitch_y)
    return _uclu(serit) + _uclu(ucte)


def _bos(v):
    return v is None or pd.isna(v)


def _hucre(pitch_x, pitch_y):
    """Koordinat → (şerit, üçte bir) indeksleri; 3x3 saha hücresi."""

    x, y = float(pitch_x), float(pitch_y)
    serit = 0 if x < 1 / 3 else 2 if x > 2 / 3 else 1
    d = 1 - y
    ucte = 0 if d < 1 / 3 else 2 if d > 2 / 3 else 1
    return serit, ucte


def mac12_veri(conn):
    return sql_df(conn, """
        SELECT p.id AS player_id, f.position_group, p.sub_position, f.minutes, f.stats, f.zones,
               pos.pitch_x, pos.pitch_y, f.competition_ref
        FROM core.players p
        JOIN core.player_profile_12m f ON f.player_id = p.id
        LEFT JOIN LATERAL (
            SELECT pitch_x, pitch_y FROM core.player_positions
            WHERE player_id = p.id AND is_main LIMIT 1) pos ON true
        WHERE p.is_active
    """)


def _isi_bolgesi(zones):
    """Isı haritasından 6 pay; eksik/geçersizse None."""

    zones = zones if isinstance(zones, dict) else {}
    seritler = zones.get("lanes") or {}
    ucteler = zones.get("thirds") or {}
    degerler = [seritler.get("left"), seritler.get("center"), seritler.get("right"),
                ucteler.get("own"), ucteler.get("middle"), ucteler.get("final")]

    try:
        sayilar = [float(d) for d in degerler]
    except (TypeError, ValueError):
        return None

    return sayilar if np.isfinite(sayilar).all() else None


def _ortalama(anahtarlar, isili, anahtar):
    """anahtar'ı paylaşan ısılı oyuncuların ortalaması (≥ MIN_ES_ISI oyuncu); yoksa None.
    anahtarlar: satır başına anahtar; isili: satır başına 6 pay ya da None."""

    if anahtar is None:
        return None
    paylar = [b for k, b in zip(anahtarlar, isili) if b is not None and k == anahtar]
    return np.mean(paylar, axis=0).tolist() if len(paylar) >= MIN_ES_ISI else None


def mac12_matrisi(df, istatistikler):
    """Satır: oyuncu, sütun: istatistik yüzdeliği (eksik 50) + 6 bölge payı. ≥450 dk ve ≥8 yüzdelik şartı.

    Isı haritası olmayan oyuncunun bölgesi: aynı alt mevkideki ısılıların ortalaması → ana mevkinin saha
    hücresindeki ısılıların ortalaması → `tm_bolgeleri`. Ortalamalar yalnız verilen df'ten (matrise girenler).
    `M.attrs["isi"]`: satır başına ısı haritası var mı (bool dizisi)."""

    def dilim(stats, anahtar):
        return ((stats or {}).get(anahtar) or {}).get("percentile")

    M = pd.DataFrame(
        [[dilim(s, k) for k in istatistikler] for s in df.stats],
        columns=istatistikler, index=df.player_id,
    ).astype(float)

    yeterli = ((M.notna().sum(axis=1) >= MIN_ISTATISTIK).to_numpy()
               & (df.minutes.fillna(0) >= MIN_DAKIKA_MAC12).to_numpy())
    M = M[yeterli].fillna(50.0)

    secili = df[yeterli]
    isili = [_isi_bolgesi(z) for z in secili.zones]
    alt_ham = secili.sub_position if "sub_position" in secili else [None] * len(secili)
    alt = [None if _bos(a) else a for a in alt_ham]
    hucre = [None if _bos(x) or _bos(y) else _hucre(x, y) for x, y in zip(secili.pitch_x, secili.pitch_y)]

    bolgeler = []
    for b, a, h, x, y in zip(isili, alt, hucre, secili.pitch_x, secili.pitch_y):
        if b is None:
            b = _ortalama(alt, isili, a) or _ortalama(hucre, isili, h) or tm_bolgeleri(x, y)
        bolgeler.append(b)

    M[BOLGE_SUTUNLARI] = np.array(bolgeler, dtype=float).reshape(len(M), len(BOLGE_SUTUNLARI))
    M.attrs["isi"] = np.array([b is not None for b in isili], dtype=bool)
    return M
