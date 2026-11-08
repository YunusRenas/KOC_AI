from datetime import date
from typing import Literal

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from psycopg2.extras import RealDictCursor

from db import get_connection
from players_v2_routes import POTANSIYEL_GUNCEL
from recommend import bilesenler, nedenler, puanla


router = APIRouter(prefix="/api/v2", tags=["Öneri (v2)"])

Pozisyon = Literal["Goalkeeper", "Defender", "Midfield", "Attack"]


class Agirliklar(BaseModel):
    performance: float = Field(0.45, ge=0, le=1)
    value: float = Field(0.25, ge=0, le=1)
    potential: float = Field(0.15, ge=0, le=1)
    risk: float = Field(0.15, ge=0, le=1)


class OneriIstegi(BaseModel):
    position: Pozisyon | None = None
    sub_positions: list[str] | None = Field(None, description="Transfermarkt alt pozisyonları, ör. ['Left-Back']")
    sort_stat: str | None = Field(None, description="Bu sezon istatistiğine göre sırala (FotMob anahtarı); yoksa genel puan")
    sort_per90: bool = Field(False, description="Toplam yerine 90 dakika başına")
    min_stat: float | None = Field(None, description="sort_stat için alt sınır")
    age_min: int | None = Field(None, ge=14, le=45)
    age_max: int | None = Field(None, ge=14, le=45)
    max_value: int | None = Field(None, ge=0, description="En yüksek piyasa değeri (€)")
    competitions: list[str] | None = None
    regions: list[str] | None = None
    foot: Literal["right", "left", "both"] | None = None
    contract_until_max: date | None = Field(None, description="Sözleşmesi bu tarihe kadar bitenler (bonservissiz transfer)")
    min_height_cm: int | None = Field(None, ge=150, le=210)
    min_minutes: int = Field(450, ge=0, description="Son 365 günde en az dakika (güvenilir değerlendirme için)")
    exclude_injured: bool = True
    similar_to: int | None = Field(None, description="Bu oyuncuya benzeyenler (core oyuncu kimliği)")
    weights: Agirliklar = Agirliklar()
    limit: int = Field(20, ge=1, le=100)


def _havuz(istek):
    kosul, p = ["p.is_active"], {}

    if istek.position:
        kosul.append("p.position = %(position)s"); p["position"] = istek.position
    if istek.sub_positions:
        kosul.append("p.sub_position = ANY(%(subs)s)"); p["subs"] = istek.sub_positions
    if istek.age_min is not None:
        kosul.append("p.date_of_birth <= current_date - make_interval(years => %(amin)s)"); p["amin"] = istek.age_min
    if istek.age_max is not None:
        kosul.append("p.date_of_birth > current_date - make_interval(years => %(amax)s + 1)"); p["amax"] = istek.age_max
    if istek.max_value is not None:
        kosul.append("p.market_value_eur <= %(maxv)s"); p["maxv"] = istek.max_value
    if istek.competitions:
        kosul.append("c.key = ANY(%(comps)s)"); p["comps"] = istek.competitions
    if istek.regions:
        kosul.append("c.region = ANY(%(regs)s)"); p["regs"] = istek.regions
    if istek.foot:
        kosul.append("lower(p.foot) = %(foot)s"); p["foot"] = istek.foot
    if istek.contract_until_max is not None:
        kosul.append("p.contract_until <= %(cmax)s"); p["cmax"] = istek.contract_until_max
    if istek.min_height_cm is not None:
        kosul.append("p.height_cm >= %(hmin)s"); p["hmin"] = istek.min_height_cm
    if istek.exclude_injured:
        kosul.append("""NOT EXISTS (SELECT 1 FROM core.player_injuries i WHERE i.player_id = p.id
                        AND i.date_from <= current_date AND (i.date_until IS NULL OR i.date_until >= current_date)
                        AND i.category <> 'illness')""")
    if istek.similar_to is not None:
        kosul.append("p.id <> %(hedef)s"); p["hedef"] = istek.similar_to

    sorgu = f"""
        SELECT p.id AS player_id, p.name, date_part('year', age(p.date_of_birth))::int AS age,
               p.position, p.sub_position, p.foot, p.nationality, p.market_value_eur, p.contract_until,
               cl.name AS club, c.key AS competition_key, c.name AS competition, c.country, c.data_level,
               ls.mean_elo AS league_elo,
               v.fair_value_eur, v.fair_value_eur::float8 / NULLIF(p.market_value_eur, 0) AS ratio, v.confidence,
               r.p_injury_365,
               CASE WHEN {POTANSIYEL_GUNCEL} THEN pt.percentile END AS potential_pct,
               CASE WHEN {POTANSIYEL_GUNCEL} THEN round(p.market_value_eur * pt.growth_factor) END AS value_2y_eur,
               ro.role, s.stats, bl.stats AS bl_stats, s.minutes AS fm_minutes, pr12.minutes AS m12_minutes, pr12.stats AS m12_stats
        FROM core.players p
        LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        LEFT JOIN LATERAL (SELECT mean_elo FROM core.league_strength
                           WHERE league_ref = c.key ORDER BY season DESC LIMIT 1) ls ON true
        LEFT JOIN core.player_valuation v ON v.player_id = p.id
        LEFT JOIN core.player_injury_risk r ON r.player_id = p.id
        LEFT JOIN core.player_potential pt ON pt.player_id = p.id
        LEFT JOIN core.player_roles ro ON ro.player_id = p.id
        LEFT JOIN LATERAL (SELECT stats, minutes FROM core.player_season_stats
                           WHERE player_id = p.id AND source = 'fotmob'
                           ORDER BY season DESC, updated_at DESC LIMIT 1) s ON true
        LEFT JOIN LATERAL (SELECT stats FROM core.player_season_stats
                           WHERE player_id = p.id AND source = 'bundesliga'
                           ORDER BY season DESC, updated_at DESC LIMIT 1) bl ON true
        LEFT JOIN core.player_profile_12m pr12 ON pr12.player_id = p.id
        WHERE {" AND ".join(kosul)}
    """
    return sorgu, p


def fiziksel_birlestir(fotmob, bundesliga):
    """FotMob sezon istatistiğinde koşu yoksa Bundesliga koşu toplamının physical_metrics_* anahtarları eklenir."""

    sonuc = dict(fotmob or {})
    if bundesliga and "physical_metrics_distance_covered" not in sonuc:
        sonuc.update({k: v for k, v in bundesliga.items() if k.startswith("physical_metrics_")})
    return sonuc


def _sorgu_df(sorgu, params):
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sorgu, params)
            return pd.DataFrame(cur.fetchall())
    finally:
        conn.close()


# Sezon istatistiği yoksa (TFF 1. Lig) 12 aylık maç profili: sezon anahtarı → profil anahtarı
M12_KARSILIK = {"chances_created": "chances_created", "shots": "total_shots", "expected_goals": "xg", "expected_assists": "xa",
                "touches_opp_box": "touches_opp_box", "recoveries": "recoveries", "interceptions": "interceptions",
                "matchstats.headers.tackles": "tackles", "fouls": "fouls", "saves": "saves", "long_balls_accurate": "long_balls",
                "dribbles_succeeded": "dribbles", "aerials_won_percent": "aerial_duels", "successful_passes_accuracy": "passes",
                "physical_metrics_distance_covered": "distance", "physical_metrics_number_of_sprints": "sprints",
                "physical_metrics_topspeed": "top_speed"}
EN_BUYUK_M12 = {"top_speed"}      # 12 ay özetinde 90 dk değeri yok: dönemin en büyüğü "value"da


def stat_degeri(stats, anahtar, per90=False, m12=None, m12_dakika=None):
    """Oyuncunun sıralama değeri; yüzde ve reyting olduğu gibi, diğerleri toplam ya da 90 dk başına. Veri yoksa None."""

    yuzdeli = "accuracy" in anahtar or "percent" in anahtar
    x = (stats or {}).get(anahtar)
    if x:
        deger = x.get("value") if (yuzdeli or anahtar == "rating" or not per90) else x.get("per90")
        if deger is not None:
            return float(deger)
    y = (m12 or {}).get(M12_KARSILIK.get(anahtar))
    if not y:
        return None
    if yuzdeli:
        return y.get("pct")
    if M12_KARSILIK.get(anahtar) in EN_BUYUK_M12:
        return None if y.get("value") is None else float(y["value"])
    if y.get("p90") is None:
        return None
    return float(y["p90"]) if per90 else round(float(y["p90"]) * float(m12_dakika or 0) / 90, 1)


SIRALAMA_EN_AZ_DAKIKA = 270      # oran ve ortalamalarda: birkaç dakikalık %100 ya da 8,1 reyting sıralamayı bozmasın


def oranli_olcut(anahtar, per90):
    """Yüzde, reyting ya da 90 dk başına: az süreyle yanıltıcı olabilir. Toplamlar (gol sayısı) için süre şartı gerekmez."""

    return per90 or anahtar == "rating" or "accuracy" in anahtar or "percent" in anahtar


def yeterli_sure(havuz, anahtar, per90):
    if not oranli_olcut(anahtar, per90):
        return pd.Series(True, index=havuz.index)
    sure = havuz.fm_minutes.astype(float).fillna(havuz.m12_minutes.astype(float))
    return sure >= SIRALAMA_EN_AZ_DAKIKA


def stat_sutunu(havuz, anahtar, per90):
    """Havuzun sıralama değerleri. Sezon verisi ile 12 aylık tahmin aynı birim değil: kimsede sezon verisi yoksa 12 aya düşülür."""

    sezonluk = [stat_degeri(s, anahtar, per90) for s in havuz.stats]
    if any(d is not None for d in sezonluk):
        return sezonluk
    return [stat_degeri(None, anahtar, per90, m, d) for m, d in zip(havuz.m12_stats, havuz.m12_minutes)]


def dakika_tamamla(havuz):
    """Özellik deposu, sezon ve 12 aylık maç dakikasının büyüğü: her biri "en az bu kadar oynadı" der.
    TFF 1. Lig gibi liglerde depo 0 yazar, sezon istatistiği yoktur; dakika yalnız maçlardan gelir."""

    return havuz[["minutes_365", "fm_minutes", "m12_minutes"]].astype(float).max(axis=1).fillna(0)


def _dakikalar():
    """Son 365 gün dakika ve 90 dk gol+asist (özellik deposunun bugünkü görüntüsü)."""

    from ingest.paths import PARQUET_DIR

    yol = PARQUET_DIR / "features" / "player_features_current.parquet"
    if not yol.exists():
        return pd.DataFrame(columns=["player_id", "minutes_365", "ga_p90"])

    df = pd.read_parquet(yol, columns=["core_player_id", "minutes_365", "ga_p90"])
    return df.dropna(subset=["core_player_id"]).rename(columns={"core_player_id": "player_id"}).astype({"player_id": "int64"})


@router.post("/recommend")
def recommend(istek: OneriIstegi):
    benzerlik = None

    if istek.similar_to is not None:
        komsu = _sorgu_df("SELECT similar_id, score FROM core.player_similar WHERE player_id = %(id)s;",
                          {"id": istek.similar_to})
        if komsu.empty:
            raise HTTPException(status_code=404, detail="Bu oyuncu için benzerlik profili yok (yetersiz veri).")
        benzerlik = dict(zip(komsu.similar_id, komsu.score))

    sorgu, params = _havuz(istek)
    havuz = _sorgu_df(sorgu, params)
    if not havuz.empty and "bl_stats" in havuz:
        havuz["stats"] = [fiziksel_birlestir(a, b if isinstance(b, dict) else None)
                          for a, b in zip(havuz["stats"], havuz["bl_stats"])]

    if havuz.empty:
        return {"ok": True, "total": 0, "players": []}

    havuz = havuz.merge(_dakikalar(), on="player_id", how="left")
    havuz["minutes_365"] = dakika_tamamla(havuz)
    havuz = havuz[havuz.minutes_365 >= istek.min_minutes]

    if benzerlik is not None:
        havuz = havuz[havuz.player_id.isin(benzerlik)]

    if istek.sort_stat and not havuz.empty:
        havuz = havuz.assign(stat_value=stat_sutunu(havuz, istek.sort_stat, istek.sort_per90))
        havuz = havuz[havuz.stat_value.notna() & yeterli_sure(havuz, istek.sort_stat, istek.sort_per90)]
        if istek.min_stat is not None:
            havuz = havuz[havuz.stat_value >= istek.min_stat]

    if havuz.empty:
        return {"ok": True, "total": 0, "players": []}

    for sutun in ["league_elo", "ratio", "p_injury_365", "potential_pct", "value_2y_eur", "ga_p90"]:
        havuz[sutun] = pd.to_numeric(havuz[sutun], errors="coerce").astype(float)

    puanli = puanla(bilesenler(havuz), istek.weights.model_dump(), benzerlik).sort_values("score", ascending=False)
    if istek.sort_stat:
        puanli = puanli.sort_values(["stat_value", "score"], ascending=False)
    ust = puanli.head(istek.limit)

    oyuncular = []
    for r in ust.to_dict("records"):
        oyuncular.append({
            **{k: (None if pd.isna(r[k]) else r[k]) for k in [
                "player_id", "name", "age", "position", "sub_position", "foot", "nationality", "club",
                "competition_key", "competition", "country", "data_level", "market_value_eur",
                "fair_value_eur", "ratio", "confidence", "p_injury_365", "potential_pct", "value_2y_eur"]},
            "contract_until": r["contract_until"].isoformat() if r["contract_until"] is not None else None,
            "minutes_365": int(r["minutes_365"]),
            "role": r["role"],
            "score": float(r["score"]),
            "components": {k: (None if pd.isna(r.get(f"c_{k}")) else round(float(r[f"c_{k}"]), 3))
                           for k in ["performance", "value", "potential", "risk", "similarity"] if f"c_{k}" in r},
            "reasons": nedenler(r),
            "stat_value": None if pd.isna(r.get("stat_value")) else float(r["stat_value"]),
        })

    return {"ok": True, "total": int(len(puanli)), "players": oyuncular}
