from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from db import get_connection
from hesap.bagimlilik import aktif_kullanici
from players_v2_routes import _oyuncu_var_mi, _sorgula


SOZLESME_UYARI_GUN = 183


router = APIRouter(prefix="/api/v2/watchlist", tags=["İzleme listesi (v2)"])


class Not(BaseModel):
    note: str | None = Field(None, max_length=500)


def uyarilar(satir):
    """Arayüzün ve Jarvis'in göstereceği uyarılar: dil bağımsız anahtar + sayı."""

    # Veride artık olmayan oyuncunun bilgisi yok: uyarı da yok
    if satir.get("missing"):
        return []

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


def liste(owner):
    """Sahibin izleme listesi. core.players'ta artık olmayan oyuncu silinmez: missing=True, bilgileri None."""

    satirlar = _sorgula(
        """
        SELECT w.player_id AS id, (p.id IS NULL) AS missing, w.note, w.value_at_add, w.added_at::date AS added_at,
               p.name, date_part('year', age(p.date_of_birth))::int AS age, p.position, p.sub_position,
               p.market_value_eur, p.contract_until, (p.contract_until - current_date) AS contract_days,
               p.is_active, cl.name AS club, c.name AS competition, c.data_level,
               v.fair_value_eur, v.confidence, r.p_injury_365,
               i.injury_raw, i.date_until AS injury_until
        FROM hesap.watchlist w
        LEFT JOIN core.players p ON p.id = w.player_id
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
        WHERE w.user_id = %s
        ORDER BY w.added_at DESC;
        """,
        (owner,),
    )

    for s in satirlar:
        s["alerts"] = uyarilar(s)

    return {"ok": True, "players": satirlar}


def kimlikler(owner):
    satirlar = _sorgula("SELECT player_id FROM hesap.watchlist WHERE user_id = %s;", (owner,))
    return {"ok": True, "ids": [s["player_id"] for s in satirlar]}


def ekle(owner, player_id, note=None):
    """Ekler; zaten listedeyse sadece notu günceller (eklenme değeri korunur)."""

    _oyuncu_var_mi(player_id)
    notu = note.strip() if note else None
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO hesap.watchlist (user_id, player_id, note, value_at_add)
                SELECT %s, id, %s, market_value_eur FROM core.players WHERE id = %s
                ON CONFLICT (user_id, player_id) DO UPDATE SET note = EXCLUDED.note;
                """,
                (owner, notu, player_id),
            )
        conn.commit()
    finally:
        conn.close()

    return {"ok": True, "player_id": player_id, "note": notu}


def cikar(owner, player_id):
    """Yalnız sahibin kendi satırını siler; listesinde yoksa 404."""

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM hesap.watchlist WHERE user_id = %s AND player_id = %s;", (owner, player_id))
            silindi = cur.rowcount
        conn.commit()
    finally:
        conn.close()

    if not silindi:
        raise HTTPException(status_code=404, detail=f"Oyuncu izleme listesinde değil: {player_id}")

    return {"ok": True}


@router.get("")
def get_watchlist(kullanici: dict = Depends(aktif_kullanici)):
    return liste(kullanici["id"])


@router.get("/ids")
def get_watchlist_ids(kullanici: dict = Depends(aktif_kullanici)):
    """Listedeki oyuncu kimlikleri (sayfalardaki yıldız düğmesi için hafif uç)."""

    return kimlikler(kullanici["id"])


@router.put("/{player_id}")
def put_watchlist(player_id: int, govde: Not | None = None, kullanici: dict = Depends(aktif_kullanici)):
    return ekle(kullanici["id"], player_id, govde.note if govde else None)


@router.delete("/{player_id}")
def delete_watchlist(player_id: int, kullanici: dict = Depends(aktif_kullanici)):
    return cikar(kullanici["id"], player_id)
