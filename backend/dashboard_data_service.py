from psycopg2 import sql as pgsql
from datetime import date, datetime
from decimal import Decimal

from db import get_connection


# ============================================================
# KOÇ AI - MODERN DASHBOARD DATA SERVICE
# ============================================================


def json_safe(value):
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


def safe_text(value, default="Bilinmiyor"):
    if value is None:
        return default

    value = str(value).strip()

    if value == "":
        return default

    return value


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


def final_reports_var_mi(cursor):
    return tablo_var_mi(cursor, "final_player_reports")


def filtre_where_olustur(season=None, competition=None):
    where_parts = []
    params = []

    if season is not None and str(season).strip() != "":
        where_parts.append("season = %s")
        params.append(season)

    if competition is not None and str(competition).strip() != "":
        where_parts.append("competition = %s")
        params.append(competition)

    if len(where_parts) == 0:
        return "", params

    return "WHERE " + " AND ".join(where_parts), params


# ============================================================
# DASHBOARD GENEL ÖZET
# ============================================================

def dashboard_genel_ozet_getir():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        data = {
            "players_count": tablo_kayit_sayisi(cursor, "players"),
            "player_stats_count": tablo_kayit_sayisi(cursor, "player_stats"),
            "final_reports_count": tablo_kayit_sayisi(cursor, "final_player_reports"),
            "scout_decisions_count": tablo_kayit_sayisi(cursor, "scout_decision_assessments"),
            "injury_assessments_count": tablo_kayit_sayisi(cursor, "player_injury_risk_assessments"),
            "financial_assessments_count": tablo_kayit_sayisi(cursor, "player_financial_assessments")
        }

        cursor.close()
        conn.close()

        return {
            "ok": True,
            "summary_cards": [
                {
                    "title": "Oyuncu Sayısı",
                    "value": data["players_count"],
                    "description": "Veritabanındaki toplam oyuncu sayısı"
                },
                {
                    "title": "İstatistik Kaydı",
                    "value": data["player_stats_count"],
                    "description": "Oyuncu performans veri satırı"
                },
                {
                    "title": "Final Rapor",
                    "value": data["final_reports_count"],
                    "description": "Kaydedilmiş final futbolcu raporu"
                },
                {
                    "title": "Scout Kararı",
                    "value": data["scout_decisions_count"],
                    "description": "Kaydedilmiş scout karar analizi"
                },
                {
                    "title": "Sakatlık Analizi",
                    "value": data["injury_assessments_count"],
                    "description": "Kaydedilmiş sakatlık risk analizi"
                },
                {
                    "title": "Finansal Analiz",
                    "value": data["financial_assessments_count"],
                    "description": "Kaydedilmiş maliyet/değer analizi"
                }
            ]
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e)
        }


# ============================================================
# SON ANALİZLER
# ============================================================

def son_final_raporlari_getir(limit=10):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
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
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "reports": []
        }


# ============================================================
# EN İYİ TRANSFER ADAYLARI
# ============================================================

def en_iyi_transfer_adaylari_getir(limit=10, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "count": 0,
                "candidates": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        where_sql, params = filtre_where_olustur(season, competition)

        sql = f"""
            SELECT
                id,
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
            {where_sql}
            ORDER BY final_scout_score DESC, total_risk_score ASC
            LIMIT %s;
        """

        params.append(limit)

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        candidates = []

        for row in rows:
            candidates.append(
                {
                    "id": row[0],
                    "player_name": row[1],
                    "season": row[2],
                    "competition": row[3],
                    "position_group": row[4],
                    "final_scout_score": safe_float(row[5]),
                    "role_score": safe_float(row[6]),
                    "data_confidence_score": safe_float(row[7]),
                    "total_risk_score": safe_float(row[8]),
                    "decision_label": row[9],
                    "priority_level": row[10],
                    "created_at": row[11]
                }
            )

        return {
            "ok": True,
            "count": len(candidates),
            "candidates": json_safe(candidates)
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "candidates": []
        }


# ============================================================
# RİSKLİ ADAYLAR
# ============================================================

def riskli_adaylar_getir(limit=10, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "count": 0,
                "players": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        where_sql, params = filtre_where_olustur(season, competition)

        if where_sql == "":
            where_sql = "WHERE total_risk_score >= 55"
        else:
            where_sql += " AND total_risk_score >= 55"

        sql = f"""
            SELECT
                id,
                player_name,
                season,
                competition,
                position_group,
                final_scout_score,
                total_risk_score,
                injury_risk_score,
                financial_risk_score,
                decision_label,
                priority_level,
                created_at
            FROM final_player_reports
            {where_sql}
            ORDER BY total_risk_score DESC, final_scout_score DESC
            LIMIT %s;
        """

        params.append(limit)

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        players = []

        for row in rows:
            players.append(
                {
                    "id": row[0],
                    "player_name": row[1],
                    "season": row[2],
                    "competition": row[3],
                    "position_group": row[4],
                    "final_scout_score": safe_float(row[5]),
                    "total_risk_score": safe_float(row[6]),
                    "injury_risk_score": safe_float(row[7]),
                    "financial_risk_score": safe_float(row[8]),
                    "decision_label": row[9],
                    "priority_level": row[10],
                    "created_at": row[11]
                }
            )

        return {
            "ok": True,
            "count": len(players),
            "players": json_safe(players)
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "players": []
        }


# ============================================================
# VERİ EKSİĞİ OLAN OYUNCULAR
# ============================================================

def veri_eksigi_olan_oyuncular_getir(limit=10, season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "count": 0,
                "players": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        where_sql, params = filtre_where_olustur(season, competition)

        if where_sql == "":
            where_sql = "WHERE data_confidence_score < 60"
        else:
            where_sql += " AND data_confidence_score < 60"

        sql = f"""
            SELECT
                id,
                player_name,
                season,
                competition,
                position_group,
                final_scout_score,
                data_confidence_score,
                total_risk_score,
                decision_label,
                priority_level,
                created_at
            FROM final_player_reports
            {where_sql}
            ORDER BY data_confidence_score ASC, final_scout_score DESC
            LIMIT %s;
        """

        params.append(limit)

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        players = []

        for row in rows:
            players.append(
                {
                    "id": row[0],
                    "player_name": row[1],
                    "season": row[2],
                    "competition": row[3],
                    "position_group": row[4],
                    "final_scout_score": safe_float(row[5]),
                    "data_confidence_score": safe_float(row[6]),
                    "total_risk_score": safe_float(row[7]),
                    "decision_label": row[8],
                    "priority_level": row[9],
                    "created_at": row[10]
                }
            )

        return {
            "ok": True,
            "count": len(players),
            "players": json_safe(players)
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "players": []
        }


# ============================================================
# POZİSYON DAĞILIMI
# ============================================================

def pozisyon_dagilimi_getir(season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "distribution": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        where_sql, params = filtre_where_olustur(season, competition)

        sql = f"""
            SELECT
                position_group,
                COUNT(*) AS count,
                AVG(final_scout_score) AS avg_final_score,
                AVG(total_risk_score) AS avg_risk_score
            FROM final_player_reports
            {where_sql}
            GROUP BY position_group
            ORDER BY COUNT(*) DESC;
        """

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        distribution = []

        for row in rows:
            distribution.append(
                {
                    "position_group": safe_text(row[0]),
                    "count": safe_int(row[1]),
                    "avg_final_score": safe_float(row[2]),
                    "avg_risk_score": safe_float(row[3])
                }
            )

        return {
            "ok": True,
            "distribution": json_safe(distribution)
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "distribution": []
        }


# ============================================================
# KARAR DAĞILIMI
# ============================================================

def karar_dagilimi_getir(season=None, competition=None):
    conn = get_connection()

    try:
        cursor = conn.cursor()

        if not final_reports_var_mi(cursor):
            cursor.close()
            conn.close()

            return {
                "ok": True,
                "distribution": [],
                "message": "final_player_reports tablosu henüz oluşmamış."
            }

        where_sql, params = filtre_where_olustur(season, competition)

        sql = f"""
            SELECT
                decision_label,
                COUNT(*) AS count,
                AVG(final_scout_score) AS avg_final_score,
                AVG(total_risk_score) AS avg_risk_score
            FROM final_player_reports
            {where_sql}
            GROUP BY decision_label
            ORDER BY COUNT(*) DESC;
        """

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        distribution = []

        for row in rows:
            distribution.append(
                {
                    "decision_label": safe_text(row[0]),
                    "count": safe_int(row[1]),
                    "avg_final_score": safe_float(row[2]),
                    "avg_risk_score": safe_float(row[3])
                }
            )

        return {
            "ok": True,
            "distribution": json_safe(distribution)
        }

    except Exception as e:
        try:
            conn.close()
        except:
            pass

        return {
            "ok": False,
            "error": repr(e),
            "distribution": []
        }


# ============================================================
# TAM DASHBOARD VERİSİ
# ============================================================

def dashboard_tam_veri_getir(season=None, competition=None):
    summary = dashboard_genel_ozet_getir()
    latest = son_final_raporlari_getir(limit=8)
    top_candidates = en_iyi_transfer_adaylari_getir(
        limit=10,
        season=season,
        competition=competition
    )
    risky_players = riskli_adaylar_getir(
        limit=10,
        season=season,
        competition=competition
    )
    missing_data = veri_eksigi_olan_oyuncular_getir(
        limit=10,
        season=season,
        competition=competition
    )
    position_distribution = pozisyon_dagilimi_getir(
        season=season,
        competition=competition
    )
    decision_distribution = karar_dagilimi_getir(
        season=season,
        competition=competition
    )

    return {
        "ok": True,
        "filters": {
            "season": season,
            "competition": competition
        },
        "summary": summary,
        "latest_reports": latest,
        "top_candidates": top_candidates,
        "risky_players": risky_players,
        "missing_data_players": missing_data,
        "position_distribution": position_distribution,
        "decision_distribution": decision_distribution
    }