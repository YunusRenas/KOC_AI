"""Benzer oyuncu, `mac12` modeli: son 12 ayın maç verisinden (core.player_profile_12m) özellikler.

Profil (mevki grubu içinde):
  - 12 aylık istatistik yüzdelikleri (eksik → 50)
  - sahadaki yer: 6 sayı (sol/orta/sağ + kendi/orta/hücum üçte biri payı, 0-100); ısı haritası yoksa
    Transfermarkt ana mevkisinin saha koordinatından türetilir.
"""

import numpy as np
import pandas as pd

from ml.common import sql_df
from ml.similarity import KONUM_AGIRLIGI, MIN_ISTATISTIK

MIN_DAKIKA_MAC12 = 450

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
# 6 sütunun toplam ağırlığı (karekök toplamı) eski 2 konum sütununa eşit
BOLGE_AGIRLIGI = KONUM_AGIRLIGI * np.sqrt(2 / 6)


def _uclu(dilim):
    """Düşen dilim (0,1,2) → 100, komşu dilim(ler) → 25, diğeri 0; toplam 100'e normalize."""

    ham = [100.0 if i == dilim else 25.0 if abs(i - dilim) == 1 else 0.0 for i in range(3)]
    toplam = sum(ham)
    return [h * 100 / toplam for h in ham]


def tm_bolgeleri(pitch_x, pitch_y):
    """Koordinattan [sol, orta, sağ, kendi, orta, hücum] payları. Eksik koordinat → 0,5.

    pitch_x: 0 sol → 1 sağ. pitch_y: 0 rakip kale → 1 kendi kale (d = 1 - pitch_y kendi kaleden uzaklık)."""

    x = 0.5 if pitch_x is None or pd.isna(pitch_x) else float(pitch_x)
    y = 0.5 if pitch_y is None or pd.isna(pitch_y) else float(pitch_y)
    serit = 0 if x < 1 / 3 else 2 if x > 2 / 3 else 1
    d = 1 - y
    ucte = 0 if d < 1 / 3 else 2 if d > 2 / 3 else 1
    return _uclu(serit) + _uclu(ucte)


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


def _bolge(zones, pitch_x, pitch_y):
    zones = zones if isinstance(zones, dict) else {}
    seritler = zones.get("lanes") or {}
    ucteler = zones.get("thirds") or {}
    degerler = [seritler.get("left"), seritler.get("center"), seritler.get("right"),
                ucteler.get("own"), ucteler.get("middle"), ucteler.get("final")]

    try:
        sayilar = [float(d) for d in degerler]
    except (TypeError, ValueError):
        return tm_bolgeleri(pitch_x, pitch_y)

    if not np.isfinite(sayilar).all():
        return tm_bolgeleri(pitch_x, pitch_y)
    return sayilar


def mac12_matrisi(df, istatistikler):
    """Satır: oyuncu, sütun: istatistik yüzdeliği (eksik 50) + 6 bölge payı. ≥450 dk ve ≥8 yüzdelik şartı."""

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
    bolgeler = [_bolge(z, x, y) for z, x, y in zip(secili.zones, secili.pitch_x, secili.pitch_y)]
    M[BOLGE_SUTUNLARI] = np.array(bolgeler, dtype=float).reshape(len(M), len(BOLGE_SUTUNLARI))
    return M
