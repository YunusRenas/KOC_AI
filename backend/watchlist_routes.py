from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import get_connection
from players_v2_routes import _oyuncu_var_mi, _sorgula


# Kullanıcı girişi Aşama 10'da gelir; o zamana kadar tek liste
SAHIP = "local"
SOZLESME_UYARI_GUN = 183


router = APIRouter(prefix="/api/v2/watchlist", tags=["İzleme listesi (v2)"])


class Not(BaseModel):
    note: str | None = Field(None, max_length=500)


def uyarilar(satir):
    """Arayüzün ve Jarvis'in göstereceği uyarılar: dil bağımsız anahtar + sayı."""

    sonuc = []

    if satir["injury_raw"]:
        sonuc.append({"key": "injured", "until": satir["injury_until"]})

    if satir["contract_days"] is not None and 0 <= satir["contract_days"] <= SOZLESME_UYARI_GUN:
        sonuc.append({"key": "contract_ending", "days": satir["contract_days"]})

    if not satir["is_active"]:
        sonuc.append({"key": "inactive"})

    simdi, once = satir["market_value_eur"], satir["value_at_add"]

    if simdi and once and abs(simdi / once - 1) >= 0.1:
        sonuc.append({"key": "value_up" if simdi > once else "value_down", "pct": round((simdi / once - 1) * 100)})

    return sonuc


@router.get("")
def get_watchlist():
    satirlar = _sorgula(
        """
        SELECT w.player_id AS id, w.note, w.value_at_add, w.added_at::date AS added_at,
               p.name, date_part('year', age(p.date_of_birth))::int AS age, p.position, p.sub_position,
               p.market_value_eur, p.contract_until, (p.contract_until - current_date) AS contract_days,
               p.is_active, cl.name AS club, c.name AS competition, c.data_level,
               v.fair_value_eur, v.confidence, r.p_injury_365,
               i.injury_raw, i.date_until AS injury_until
        FROM core.watchlist w
        JOIN core.players p ON p.id = w.player_id
        LEFT JOIN core.clubs cl ON cl.id = p.current_club_id
        LEFT JOIN core.competitions c ON c.key = cl.competition_key
        LEFT JOIN core.player_valuation v ON v.player_id = p.id
        LEFT JOIN core.player_injury_risk r ON r.player_id = p.id
        LEFT JOIN LATERAL (
            SELECT injury_raw, date_until FROM core.player_injuries
            WHERE player_id = p.id AND date_from <= current_date
              AND (date_until IS NULL OR date_until >= current_date)
            ORDER BY date_from DESC LIMIT 1
        ) i ON true
        WHERE w.owner = %s
        ORDER BY w.added_at DESC;
        """,
        (SAHIP,),
    )

    for s in satirlar:
        s["alerts"] = uyarilar(s)

    return {"ok": True, "players": satirlar}


@router.get("/ids")
def get_watchlist_ids():
    """Listedeki oyuncu kimlikleri (sayfalardaki yıldız düğmesi için hafif uç)."""

    satirlar = _sorgula("SELECT player_id FROM core.watchlist WHERE owner = %s;", (SAHIP,))
    return {"ok": True, "ids": [s["player_id"] for s in satirlar]}


@router.put("/{player_id}")
def put_watchlist(player_id: int, govde: Not | None = None):
    """Ekler; zaten listedeyse sadece notu günceller (eklenme değeri korunur)."""

    _oyuncu_var_mi(player_id)
    notu = govde.note.strip() if govde and govde.note else None
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO core.watchlist (owner, player_id, note, value_at_add)
                SELECT %s, id, %s, market_value_eur FROM core.players WHERE id = %s
                ON CONFLICT (owner, player_id) DO UPDATE SET note = EXCLUDED.note;
                """,
                (SAHIP, notu, player_id),
            )
        conn.commit()
    finally:
        conn.close()

    return {"ok": True, "player_id": player_id, "note": notu}


@router.delete("/{player_id}")
def delete_watchlist(player_id: int):
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM core.watchlist WHERE owner = %s AND player_id = %s;", (SAHIP, player_id))
            silindi = cur.rowcount
        conn.commit()
    finally:
        conn.close()

    if not silindi:
        raise HTTPException(status_code=404, detail=f"Oyuncu izleme listesinde değil: {player_id}")

    return {"ok": True}
