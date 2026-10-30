from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from briefing.okuma import brifing, kulubumu_yaz, okundu, okunmamis
from db import get_connection


# Kullanıcı girişi Aşama 10'da gelir; o zamana kadar tek sahip
SAHIP = "local"

router = APIRouter(prefix="/api/v2/briefing", tags=["Brifing (v2)"])


class Okundu(BaseModel):
    upto: int = Field(ge=0, le=2**63 - 1)


class Kulubum(BaseModel):
    club_id: int | None = None


@router.get("")
def get_briefing():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            return {"ok": True, **brifing(cur, SAHIP)}
    finally:
        conn.close()


@router.get("/unread")
def get_unread():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            return {"count": okunmamis(cur, SAHIP)}
    finally:
        conn.close()


@router.post("/read")
def post_read(govde: Okundu):
    conn = get_connection()
    try:
        return {"ok": True, "read_upto": okundu(conn, SAHIP, govde.upto)}
    finally:
        conn.close()


@router.put("/my-club")
def put_my_club(govde: Kulubum):
    conn = get_connection()
    try:
        if govde.club_id is not None:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM core.clubs WHERE id = %s;", (govde.club_id,))
                if cur.fetchone() is None:
                    raise HTTPException(404, "Kulüp bulunamadı")
        kulubumu_yaz(conn, SAHIP, govde.club_id)
        return {"ok": True}
    finally:
        conn.close()
