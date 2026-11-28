from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends
from psycopg2.extras import RealDictCursor

from db import get_connection
from hesap.bagimlilik import yonetici_gerekli


# Yalnız yönetici: yol denetimine (hesap/bagimlilik.py) ek olarak router düzeyinde
router = APIRouter(
    prefix="/api/v2/data",
    tags=["Veri Sağlığı (v2)"],
    dependencies=[Depends(yonetici_gerekli)],
)

# Bu süreden eski başarılı çalışması olan kaynak "bayat" sayılır
BAYAT_GUN = {"kaggle_tm": 45, "transfermarkt": 10, "fotmob": 7, "loader": 7}


def _yas_gun(zaman):
    if zaman is None:
        return None

    return round((datetime.now(timezone.utc) - zaman).total_seconds() / 86400, 1)


def _json(deger):
    if isinstance(deger, (date, datetime)):
        return deger.isoformat()

    return deger


@router.get("/health")
def data_health():
    """Her kaynak/iş/lig için son çalışma + lig bazında oyuncu kapsamı."""

    conn = get_connection()

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT DISTINCT ON (source, job, scope)
                       source, job, scope, status, started_at, finished_at,
                       items_ok, items_failed, message
                FROM core.ingest_runs
                WHERE source <> 'hafif'
                ORDER BY source, job, scope, started_at DESC;
                """
            )
            son_calismalar = cur.fetchall()

            cur.execute(
                """
                SELECT source, job, scope, max(finished_at) AS last_ok
                FROM core.ingest_runs
                WHERE status IN ('ok', 'partial') AND source <> 'hafif'
                GROUP BY source, job, scope;
                """
            )
            son_basarili = {(r["source"], r["job"], r["scope"]): r["last_ok"] for r in cur.fetchall()}

            # Günlük hafif güncelleme sunucunun kendi kaydında (hesap.calisma): core dump'ıyla silinmez
            cur.execute(
                """
                SELECT 'hafif' AS source, 'briefing' AS job, 'hepsi' AS scope, durum AS status,
                       basladi AS started_at, bitti AS finished_at,
                       coalesce((ayrinti->>'ok')::int, 0) AS items_ok,
                       coalesce((ayrinti->>'failed')::int, 0) AS items_failed, mesaj AS message
                FROM hesap.calisma WHERE tur = 'hafif' ORDER BY basladi DESC LIMIT 1;
                """
            )
            son_calismalar += cur.fetchall()
            cur.execute("SELECT max(bitti) AS last_ok FROM hesap.calisma "
                        "WHERE tur = 'hafif' AND durum IN ('ok', 'partial');")
            hafif_ok = cur.fetchone()["last_ok"]
            if hafif_ok:
                son_basarili[("hafif", "briefing", "hepsi")] = hafif_ok

            cur.execute(
                """
                SELECT c.key, c.name, c.country, c.region, c.data_level,
                       count(p.id)                                       AS players,
                       count(p.id) FILTER (WHERE p.is_active)            AS active_players,
                       count(p.id) FILTER (WHERE p.tm_id IS NOT NULL
                                             AND p.fotmob_id IS NOT NULL) AS matched_players,
                       max(p.last_seen_date)                             AS last_seen,
                       (SELECT count(*) FROM core.player_injuries i
                          JOIN core.players p2 ON p2.id = i.player_id
                          JOIN core.clubs c2 ON c2.id = p2.current_club_id
                         WHERE c2.competition_key = c.key)               AS injuries
                FROM core.competitions c
                LEFT JOIN core.clubs cl ON cl.competition_key = c.key
                LEFT JOIN core.players p ON p.current_club_id = cl.id
                GROUP BY c.key
                ORDER BY c.region, c.key;
                """
            )
            ligler = cur.fetchall()
    finally:
        conn.close()

    kaynaklar = []

    for r in son_calismalar:
        last_ok = son_basarili.get((r["source"], r["job"], r["scope"]))
        yas = _yas_gun(last_ok)
        sinir = BAYAT_GUN.get(r["source"], 7)

        kaynaklar.append({
            **{k: _json(v) for k, v in r.items()},
            "last_ok": _json(last_ok),
            "age_days": yas,
            "stale": yas is None or yas > sinir,
        })

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "runs_tracked": len(kaynaklar),
            "stale": sum(1 for k in kaynaklar if k["stale"]),
            "failed_last_run": sum(1 for k in kaynaklar if k["status"] == "failed"),
            "leagues_with_data": sum(1 for lg in ligler if lg["players"]),
            "leagues_total": len(ligler),
        },
        "sources": kaynaklar,
        "leagues": [{k: _json(v) for k, v in lg.items()} for lg in ligler],
    }
