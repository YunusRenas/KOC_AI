from contextlib import asynccontextmanager
from psycopg2 import sql as pgsql
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Any

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from db import get_connection
from log_ayari import log_kur
from app_config import AppConfig

from scout_decision_engine import scout_karar_analizi_getir
from final_player_report_engine import final_futbolcu_profili_getir

from dashboard_data_service import (
    dashboard_tam_veri_getir,
    en_iyi_transfer_adaylari_getir,
    riskli_adaylar_getir,
    veri_eksigi_olan_oyuncular_getir,
    pozisyon_dagilimi_getir,
    karar_dagilimi_getir,
    son_final_raporlari_getir
)

from ai_coach_chat_service import (
    ai_koc_sohbet_et,
    ai_koc_ornek_sorular_getir
)
from sportmonks_cache_routes import router as sportmonks_cache_router
from unified_routes import router as unified_router
from unified_dataset_routes import router as unified_dataset_router
from unified_csv_mapping_routes import router as unified_csv_mapping_router
from unified_transfermarkt_routes import router as unified_transfermarkt_router
from unified_global_search_routes import router as unified_global_search_router
from unified_scout_filter_routes import router as unified_scout_filter_router
from unified_transfermarkt_appearances_routes import router as unified_transfermarkt_appearances_router
from unified_player_compare_routes import router as unified_player_compare_router
from unified_data_quality_routes import router as unified_data_quality_router
from unified_data_expansion_routes import router as unified_data_expansion_router
from unified_player_report_routes import router as unified_player_report_router
from data_health_routes import router as data_health_router
from auth_routes import router as auth_router
from admin_routes import router as admin_router
from hesap.bagimlilik import oturum_denetle
from players_v2_routes import router as players_v2_router
from competitions_v2_routes import router as competitions_v2_router
from recommend_routes import router as recommend_router
from watchlist_routes import router as watchlist_router
from opponent_routes import router as opponent_router
from taktik_routes import router as taktik_router
from briefing import zamanlayici as brifing_zamanlayici
from briefing_routes import router as briefing_router
from assistant_routes import onyukle as asistan_onyukle, router as assistant_router

# ============================================================
# KOÇ AI - FASTAPI ANA API DOSYASI
# ============================================================


@asynccontextmanager
async def _yasam_dongusu(_app):
    log_kur()                       # dönen api.log (LOG_DIR); tekrar çağrılırsa ikinci işleyici eklenmez
    asistan_onyukle()               # niyet modeli arka planda: ilk soru beklemesin
    zamanlayici = brifing_zamanlayici.baslat()      # her sabah 06:00 hafif güncelleme (8.6)
    yield
    brifing_zamanlayici.durdur(zamanlayici)


# Sunucu kipinde belge/şema uçları kapalı
_belge = {"docs_url": None, "redoc_url": None, "openapi_url": None} if AppConfig.KOC_SUNUCU else {}

app = FastAPI(
    lifespan=_yasam_dongusu,
    dependencies=[Depends(oturum_denetle)],     # varsayılan-kapalı: her uç oturum ister
    **_belge,
    title="KOÇ AI Football Intelligence API",
    description="KOÇ AI futbolcu analiz, scout karar, modern dashboard ve AI Koç sohbet API sistemi.",
    version="1.0.0"
)
app.include_router(auth_router)
app.include_router(admin_router)

# Eski arayüzün uçları (/sportmonks, /api/v1/unified): ESKI_ARAYUZ kapalıyken hiç bağlanmaz.
# api.py'nin kendi @app eski uçları için oturum denetimindeki önek kapısı (404) geçerli kalır.
ESKI_ROUTERLAR = (
    sportmonks_cache_router,
    unified_router,
    unified_dataset_router,
    unified_csv_mapping_router,
    unified_transfermarkt_router,
    unified_global_search_router,
    unified_scout_filter_router,
    unified_player_compare_router,
    unified_data_quality_router,
    unified_data_expansion_router,
    unified_player_report_router,
    unified_transfermarkt_appearances_router,
)
if AppConfig.ESKI_ARAYUZ:
    for _eski in ESKI_ROUTERLAR:
        app.include_router(_eski)

app.include_router(data_health_router)
app.include_router(players_v2_router)
app.include_router(competitions_v2_router)
app.include_router(recommend_router)
app.include_router(watchlist_router)
app.include_router(opponent_router)
app.include_router(taktik_router)
app.include_router(assistant_router)
app.include_router(briefing_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=AppConfig.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# JSON GÜVENLİ DÖNÜŞÜM
# ============================================================

def json_safe(value: Any):
    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, datetime):
        return value.isoformat()

    if isinstance(value, date):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): json_safe(val)
            for key, val in value.items()
        }

    if isinstance(value, list):
        return [
            json_safe(item)
            for item in value
        ]

    if isinstance(value, tuple):
        return [
            json_safe(item)
            for item in value
        ]

    return value


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


def safe_int(value, default=0):
    try:
        if value is None:
            return default

        return int(value)
    except:
        return default


def safe_float(value, default=0):
    try:
        if value is None:
            return default

        return float(value)
    except:
        return default


# ============================================================
# DB YARDIMCILARI
# ============================================================

def tablo_var_mi(cursor, tablo_adi):
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = %s
        );
        """,
        (tablo_adi,)
    )

    row = cursor.fetchone()

    if row is None:
        return False

    return bool(row[0])


def tablo_kayit_sayisi(cursor, tablo_adi):
    if not tablo_var_mi(cursor, tablo_adi):
        return 0

    cursor.execute(pgsql.SQL("SELECT COUNT(*) FROM {};").format(pgsql.Identifier(tablo_adi)))
    row = cursor.fetchone()

    if row is None:
        return 0

    return safe_int(row[0])


# ============================================================
# REQUEST MODELLERİ
# ============================================================

class PlayerAnalysisRequest(BaseModel):
    name: str
    season: Optional[str] = "2024/2025"
    competition: Optional[str] = "EPL"
    save: bool = False


class CoachChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    player_name: Optional[str] = None
    season: Optional[str] = "2024/2025"
    competition: Optional[str] = "EPL"
    save_analysis: bool = False
    save_log: bool = True


# ============================================================
# TEMEL ENDPOINTLER
# ============================================================

@app.get("/")
def root():
    return {
        "ok": True,
        "app": "KOÇ AI Football Intelligence API",
        "version": "1.0.0",
        "message": "API çalışıyor. Dokümantasyon için /docs adresini aç."
    }


@app.get("/api/v1/info")
def api_info():
    return {
        "ok": True,
        "name": "KOÇ AI Football Intelligence API",
        "version": "1.0.0",
        "current_step": 72,
        "available_groups": [
            "Health",
            "Player Search",
            "Final Player Report",
            "Scout Decision",
            "Dashboard",
            "AI Coach Chat"
        ],
        "important_endpoints": [
            "GET /api/v1/health",
            "GET /api/v1/players/search?query=Salah",
            "GET /api/v1/player/final-report?name=Mohamed Salah&season=2024/2025&competition=EPL",
            "POST /api/v1/player/final-report",
            "GET /api/v1/player/card?name=Mohamed Salah&season=2024/2025&competition=EPL",
            "GET /api/v1/player/scout-decision?name=Mohamed Salah&season=2024/2025&competition=EPL",
            "GET /api/v1/dashboard/full",
            "GET /api/v1/dashboard/top-candidates",
            "GET /api/v1/dashboard/risky-candidates",
            "GET /api/v1/dashboard/missing-data",
            "GET /api/v1/dashboard/position-distribution",
            "GET /api/v1/dashboard/decision-distribution",
            "GET /api/v1/dashboard/latest",
            "POST /api/v1/coach/chat",
            "GET /api/v1/coach/chat?message=Salah alınır mı?",
            "GET /api/v1/coach/examples"
        ],
        "next_step": "73 - Frontend tasarım planı ve modern ekran mimarisi"
    }


@app.get("/api/v1/health")
def api_health():
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT 1;")
        db_ok = cursor.fetchone()[0] == 1

        counts = {
            "players": tablo_kayit_sayisi(cursor, "players"),
            "player_stats": tablo_kayit_sayisi(cursor, "player_stats"),
            "final_player_reports": tablo_kayit_sayisi(cursor, "final_player_reports"),
            "scout_decision_assessments": tablo_kayit_sayisi(cursor, "scout_decision_assessments"),
            "ai_coach_chat_logs": tablo_kayit_sayisi(cursor, "ai_coach_chat_logs")
        }

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "database": db_ok,
            "counts": counts
        }

    except Exception as e:
        return {
            "ok": False,
            "error": repr(e)
        }


# ============================================================
# OYUNCU ARAMA
# ============================================================

@app.get("/api/v1/players/search")
def search_players(
    query: str = Query(..., description="Oyuncu adı arama metni"),
    limit: int = Query(10, ge=1, le=50)
):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, full_name
            FROM players
            WHERE LOWER(full_name) LIKE LOWER(%s)
            ORDER BY full_name ASC
            LIMIT %s;
            """,
            ("%" + query + "%", limit)
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        players = []

        for row in rows:
            players.append(
                {
                    "id": row[0],
                    "name": row[1]
                }
            )

        return {
            "ok": True,
            "query": query,
            "count": len(players),
            "players": players
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Oyuncu arama sırasında hata oluştu: " + repr(e)
        )


# ============================================================
# FINAL FUTBOLCU RAPORU
# ============================================================

@app.get("/api/v1/player/final-report")
def get_final_player_report(
    name: str = Query(..., description="Oyuncu adı"),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL"),
    save: bool = Query(False, description="Sonucu veritabanına kaydetsin mi?")
):
    sonuc = final_futbolcu_profili_getir(
        name,
        season,
        competition,
        save_to_db=save
    )

    if not sonuc.get("found", False):
        raise HTTPException(
            status_code=404,
            detail=safe_text(sonuc.get("message"), "Oyuncu veya rapor bulunamadı.")
        )

    return {
        "ok": True,
        "data": json_safe(sonuc)
    }


@app.post("/api/v1/player/final-report")
def post_final_player_report(request: PlayerAnalysisRequest):
    sonuc = final_futbolcu_profili_getir(
        request.name,
        request.season,
        request.competition,
        save_to_db=request.save
    )

    if not sonuc.get("found", False):
        raise HTTPException(
            status_code=404,
            detail=safe_text(sonuc.get("message"), "Oyuncu veya rapor bulunamadı.")
        )

    return {
        "ok": True,
        "data": json_safe(sonuc)
    }


# ============================================================
# SADE OYUNCU KARTI
# ============================================================

@app.get("/api/v1/player/card")
def get_player_card(
    name: str = Query(..., description="Oyuncu adı"),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL"),
    save: bool = Query(False)
):
    sonuc = final_futbolcu_profili_getir(
        name,
        season,
        competition,
        save_to_db=save
    )

    if not sonuc.get("found", False):
        raise HTTPException(
            status_code=404,
            detail=safe_text(sonuc.get("message"), "Oyuncu veya rapor bulunamadı.")
        )

    return {
        "ok": True,
        "card": json_safe(sonuc.get("frontend_summary", {}))
    }


# ============================================================
# GENEL SCOUT KARARI
# ============================================================

@app.get("/api/v1/player/scout-decision")
def get_scout_decision(
    name: str = Query(..., description="Oyuncu adı"),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL"),
    save: bool = Query(False)
):
    sonuc = scout_karar_analizi_getir(
        name,
        season,
        competition,
        save_to_db=save
    )

    if not sonuc.get("found", False):
        raise HTTPException(
            status_code=404,
            detail=safe_text(sonuc.get("message"), "Oyuncu veya scout kararı bulunamadı.")
        )

    return {
        "ok": True,
        "data": json_safe(sonuc)
    }


# ============================================================
# KAYITLI FINAL RAPORLAR
# ============================================================

@app.get("/api/v1/reports/final/latest")
def latest_final_reports(
    limit: int = Query(10, ge=1, le=100)
):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if not tablo_var_mi(cursor, "final_player_reports"):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "count": 0,
                "reports": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        cursor.execute(
            """
            SELECT
                id,
                player_id,
                player_name,
                season,
                competition,
                position_group,
                final_scout_score,
                role_score,
                data_confidence_score,
                total_risk_score,
                decision_label,
                priority_level,
                created_at
            FROM final_player_reports
            ORDER BY created_at DESC
            LIMIT %s;
            """,
            (limit,)
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        reports = []

        for row in rows:
            reports.append(
                {
                    "id": row[0],
                    "player_id": row[1],
                    "player_name": row[2],
                    "season": row[3],
                    "competition": row[4],
                    "position_group": row[5],
                    "final_scout_score": safe_float(row[6]),
                    "role_score": safe_float(row[7]),
                    "data_confidence_score": safe_float(row[8]),
                    "total_risk_score": safe_float(row[9]),
                    "decision_label": row[10],
                    "priority_level": row[11],
                    "created_at": row[12]
                }
            )

        return {
            "ok": True,
            "count": len(reports),
            "reports": json_safe(reports)
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Son final raporlar alınırken hata oluştu: " + repr(e)
        )


# ============================================================
# BASİT DASHBOARD ÖZETİ
# ============================================================

@app.get("/api/v1/dashboard/summary")
def dashboard_summary():
    try:
        conn = get_connection()
        cursor = conn.cursor()

        players_count = tablo_kayit_sayisi(cursor, "players")
        player_stats_count = tablo_kayit_sayisi(cursor, "player_stats")
        final_reports_count = tablo_kayit_sayisi(cursor, "final_player_reports")
        scout_decisions_count = tablo_kayit_sayisi(cursor, "scout_decision_assessments")

        latest_reports = []

        if tablo_var_mi(cursor, "final_player_reports"):
            cursor.execute(
                """
                SELECT
                    player_name,
                    position_group,
                    final_scout_score,
                    decision_label,
                    priority_level,
                    created_at
                FROM final_player_reports
                ORDER BY created_at DESC
                LIMIT 5;
                """
            )

            rows = cursor.fetchall()

            for row in rows:
                latest_reports.append(
                    {
                        "player_name": row[0],
                        "position_group": row[1],
                        "final_scout_score": safe_float(row[2]),
                        "decision_label": row[3],
                        "priority_level": row[4],
                        "created_at": row[5]
                    }
                )

        decision_distribution = []

        if tablo_var_mi(cursor, "final_player_reports"):
            cursor.execute(
                """
                SELECT
                    decision_label,
                    COUNT(*)
                FROM final_player_reports
                GROUP BY decision_label
                ORDER BY COUNT(*) DESC;
                """
            )

            rows = cursor.fetchall()

            for row in rows:
                decision_distribution.append(
                    {
                        "decision": row[0],
                        "count": safe_int(row[1])
                    }
                )

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "summary_cards": [
                {
                    "title": "Oyuncu Sayısı",
                    "value": players_count
                },
                {
                    "title": "İstatistik Kaydı",
                    "value": player_stats_count
                },
                {
                    "title": "Final Rapor",
                    "value": final_reports_count
                },
                {
                    "title": "Scout Kararı",
                    "value": scout_decisions_count
                }
            ],
            "latest_reports": json_safe(latest_reports),
            "decision_distribution": json_safe(decision_distribution)
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Dashboard özeti alınırken hata oluştu: " + repr(e)
        )


# ============================================================
# MODERN DASHBOARD ENDPOINTLERİ
# ============================================================

@app.get("/api/v1/dashboard/full")
def dashboard_full(
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return dashboard_tam_veri_getir(
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/top-candidates")
def dashboard_top_candidates(
    limit: int = Query(10, ge=1, le=100),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return en_iyi_transfer_adaylari_getir(
        limit=limit,
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/risky-candidates")
def dashboard_risky_candidates(
    limit: int = Query(10, ge=1, le=100),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return riskli_adaylar_getir(
        limit=limit,
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/missing-data")
def dashboard_missing_data(
    limit: int = Query(10, ge=1, le=100),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return veri_eksigi_olan_oyuncular_getir(
        limit=limit,
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/position-distribution")
def dashboard_position_distribution(
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return pozisyon_dagilimi_getir(
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/decision-distribution")
def dashboard_decision_distribution(
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL")
):
    return karar_dagilimi_getir(
        season=season,
        competition=competition
    )


@app.get("/api/v1/dashboard/latest")
def dashboard_latest_reports(
    limit: int = Query(10, ge=1, le=100)
):
    return son_final_raporlari_getir(
        limit=limit
    )


# ============================================================
# AI KOÇ SOHBET ENDPOINTLERİ
# ============================================================

@app.post("/api/v1/coach/chat")
def coach_chat(request: CoachChatRequest):
    sonuc = ai_koc_sohbet_et(
        user_message=request.message,
        session_id=request.session_id,
        player_name=request.player_name,
        season=request.season,
        competition=request.competition,
        save_analysis=request.save_analysis,
        save_log=request.save_log
    )

    return json_safe(sonuc)


@app.get("/api/v1/coach/chat")
def coach_chat_get(
    message: str = Query(..., description="AI Koç'a sorulacak mesaj"),
    season: Optional[str] = Query("2024/2025"),
    competition: Optional[str] = Query("EPL"),
    player_name: Optional[str] = Query(None),
    save_log: bool = Query(True)
):
    sonuc = ai_koc_sohbet_et(
        user_message=message,
        player_name=player_name,
        season=season,
        competition=competition,
        save_analysis=False,
        save_log=save_log
    )

    return json_safe(sonuc)


@app.get("/api/v1/coach/examples")
def coach_examples():
    return ai_koc_ornek_sorular_getir()
