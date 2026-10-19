from datetime import date
from typing import Literal

from fastapi import APIRouter, Query
from psycopg2.extras import RealDictCursor

from db import get_connection


router = APIRouter(
    prefix="/api/v2/players",
    tags=["Oyuncular (v2)"]
)

Pozisyon = Literal["Goalkeeper", "Defender", "Midfield", "Attack"]


def _json(satir):
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in satir.items()}


@router.get("/search")
def search_players(
    q: str | None = Query(default=None, min_length=2, description="İsim (aksan duyarsız)"),
    position: Pozisyon | None = None,
    competition: str | None = Query(default=None, description="Lig anahtarı, ör. TUR1"),
    region: str | None = Query(default=None, description="top5, turkey, europe2, balkans, south_america"),
    age_min: int | None = Query(default=None, ge=14, le=50),
    age_max: int | None = Query(default=None, ge=14, le=50),
    max_value: int | None = Query(default=None, ge=0, description="En yüksek piyasa değeri (€)"),
    include_inactive: bool = Query(default=False, description="Emekli/kadrosuz oyuncuları da getir"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    kosullar = []
    parametreler = {"limit": limit, "offset": offset}

    if not include_inactive:
        kosullar.append("p.is_active")

    if q:
        # Benzerlik (yazım hatası toleransı) veya içerme
        kosullar.append("(p.search_name %% core.search_norm(%(q)s) "
                        "OR p.search_name LIKE '%%' || core.search_norm(%(q)s) || '%%')")
        parametreler["q"] = q

    if position:
        kosullar.append("p.position = %(position)s")
        parametreler["position"] = position

    if competition:
        kosullar.append("c.key = %(competition)s")
        parametreler["competition"] = competition

    if region:
        kosullar.append("c.region = %(region)s")
        parametreler["region"] = region

    if age_min is not None:
        kosullar.append("p.date_of_birth <= (current_date - make_interval(years => %(age_min)s))")
        parametreler["age_min"] = age_min

    if age_max is not None:
        kosullar.append("p.date_of_birth > (current_date - make_interval(years => %(age_max)s + 1))")
        parametreler["age_max"] = age_max

    if max_value is not None:
        kosullar.append("p.market_value_eur <= %(max_value)s")
        parametreler["max_value"] = max_value

    where = ("WHERE " + " AND ".join(kosullar)) if kosullar else ""
    siralama = (
        "similarity(p.search_name, core.search_norm(%(q)s)) DESC, p.market_value_eur DESC NULLS LAST"
        if q else "p.market_value_eur DESC NULLS LAST, p.name"
    )

    sorgu = f"""
        SELECT p.id, p.name, p.date_of_birth,
               date_part('year', age(p.date_of_birth))::int AS age,
               p.position, p.sub_position, p.nationality, p.foot, p.height_cm,
               p.market_value_eur, p.contract_until, p.is_active, p.last_seen_date,
               p.tm_id, p.fotmob_id,
               cl.name AS club, c.key AS competition_key, c.name AS competition,
               c.country, c.region, c.data_level,
               count(*) OVER () AS total
        FROM core.players p
        LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        {where}
        ORDER BY {siralama}
        LIMIT %(limit)s OFFSET %(offset)s;
    """

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sorgu, parametreler)
            satirlar = cur.fetchall()
    finally:
        conn.close()

    toplam = satirlar[0]["total"] if satirlar else 0

    return {
        "ok": True,
        "total": toplam,
        "limit": limit,
        "offset": offset,
        "players": [_json({k: v for k, v in s.items() if k != "total"}) for s in satirlar],
    }
