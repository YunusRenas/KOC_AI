from typing import Optional

from fastapi import APIRouter, Query

from unified_player_report_service import UnifiedPlayerReportService


router = APIRouter(
    prefix="/api/v1/unified/player-report",
    tags=["Unified Player Scout Report"]
)


def _to_number(value, default=0):
    if value is None:
        return default

    try:
        return float(value)
    except Exception:
        return default


def _load_score_service():
    try:
        from unified_scout_score_service import UnifiedScoutScoreService

        return UnifiedScoutScoreService()
    except Exception:
        return None


def _load_team_fit_service():
    try:
        from unified_team_fit_service import UnifiedTeamFitService

        return UnifiedTeamFitService()
    except Exception:
        return None


def _apply_player_report_filter(players, filter_mode):
    if filter_mode == "performance":
        return [
            player for player in players
            if player.get("has_performance_data")
        ]

    if filter_mode == "transfermarkt":
        return [
            player for player in players
            if player.get("has_transfermarkt_source")
        ]

    if filter_mode == "strong":
        return [
            player for player in players
            if player.get("has_performance_data")
            and player.get("has_transfermarkt_source")
        ]

    return players


def _safe_score_players(players):
    score_service = _load_score_service()

    if score_service is None:
        return players

    try:
        return score_service.score_players(players)
    except Exception:
        return players


def _build_score_input_from_report(report):
    profile = report.get("profile") or {}
    performance = report.get("performance_summary") or {}
    sources = report.get("sources") or []

    player = dict(profile)

    performance_keys = [
        "total_appearances",
        "total_starts",
        "total_minutes",
        "total_goals",
        "total_assists",
        "total_yellow_cards",
        "total_red_cards",
        "goal_contributions",
        "goals_per_90",
        "assists_per_90",
        "goal_contributions_per_90",
        "season_count"
    ]

    for key in performance_keys:
        player[key] = performance.get(key)

    source_codes = profile.get("source_codes")

    if not source_codes:
        source_codes = ", ".join(
            [
                str(source.get("source_code"))
                for source in sources
                if source.get("source_code")
            ]
        )

    player["source_codes"] = source_codes

    source_text = str(source_codes or "").upper()

    total_minutes = _to_number(player.get("total_minutes"), 0)
    total_appearances = _to_number(player.get("total_appearances"), 0)

    player["has_transfermarkt_source"] = "TRANSFERMARKT" in source_text
    player["has_performance_data"] = total_minutes > 0 or total_appearances > 0

    return player


def _attach_score_v2_to_report(report):
    if not report.get("ok"):
        return report

    score_service = _load_score_service()

    if score_service is None:
        return report

    try:
        score_input = _build_score_input_from_report(report)
        score_result = score_service.calculate_score(score_input)

        profile = report.get("profile") or {}

        profile["scout_score_v2"] = score_result.get("score")
        profile["scout_grade_v2"] = score_result.get("grade")
        profile["position_group_v2"] = score_result.get("position_group")
        profile["score_level_v2"] = score_result.get("score_level")
        profile["confidence_level_v2"] = score_result.get("confidence_level")

        report["profile"] = profile
        report["scout_score_v2"] = score_result
        report["decision_v2"] = score_result.get("decision")

        return report

    except Exception as error:
        report["scout_score_v2_error"] = str(error)
        return report


@router.get("/health")
def player_report_health():
    return {
        "ok": True,
        "module": "Unified Player Scout Report API",
        "available_filter_modes": [
            "all",
            "performance",
            "transfermarkt",
            "strong"
        ],
        "team_fit_endpoints": [
            "/api/v1/unified/player-report/team-fit/health",
            "/api/v1/unified/player-report/team-fit/teams",
            "/api/v1/unified/player-report/team-fit/weight-profiles",
            "/api/v1/unified/player-report/team-fit/analyze"
        ],
        "message": "Oyuncu scout raporu endpointleri aktif."
    }


@router.get("/search")
def search_players_for_report(
    keyword: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    filter_mode: str = Query(default="all")
):
    try:
        service = UnifiedPlayerReportService()

        safe_filter_mode = (filter_mode or "all").strip().lower()

        if safe_filter_mode not in ["all", "performance", "transfermarkt", "strong"]:
            safe_filter_mode = "all"

        safe_keyword = None

        if keyword and keyword.strip():
            safe_keyword = keyword.strip()

        search_limit = limit

        if safe_filter_mode != "all":
            search_limit = max(limit, 100)

        result = service.search_players_for_report(
            keyword=safe_keyword,
            limit=search_limit
        )

        if not result.get("ok"):
            result["filter_mode"] = safe_filter_mode
            return result

        players = result.get("data", [])

        filtered_players = _apply_player_report_filter(
            players=players,
            filter_mode=safe_filter_mode
        )

        scored_players = _safe_score_players(filtered_players)
        scored_players = scored_players[:limit]

        return {
            "ok": True,
            "count": len(scored_players),
            "filter_mode": safe_filter_mode,
            "data": scored_players,
            "message": "Rapor için oyuncular getirildi. Backend filtreleri güvenli şekilde uygulandı."
        }

    except Exception as error:
        return {
            "ok": False,
            "count": 0,
            "filter_mode": filter_mode,
            "data": [],
            "message": str(error)
        }


@router.get("/team-fit/health")
def team_fit_health():
    service = _load_team_fit_service()

    if service is None:
        return {
            "ok": False,
            "module": "Unified Team Fit API",
            "message": "UnifiedTeamFitService yüklenemedi."
        }

    return {
        "ok": True,
        "module": "Unified Team Fit API",
        "endpoints": [
            "/api/v1/unified/player-report/team-fit/teams",
            "/api/v1/unified/player-report/team-fit/weight-profiles",
            "/api/v1/unified/player-report/team-fit/analyze"
        ],
        "message": "Takım uyumu endpointleri aktif."
    }


@router.get("/team-fit/weight-profiles")
def get_team_fit_weight_profiles():
    try:
        service = _load_team_fit_service()

        if service is None:
            return {
                "ok": False,
                "data": [],
                "message": "UnifiedTeamFitService yüklenemedi."
            }

        return service.get_available_weight_profiles()

    except Exception as error:
        return {
            "ok": False,
            "data": [],
            "message": str(error)
        }


@router.get("/team-fit/teams")
def search_teams_for_team_fit(
    keyword: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100)
):
    try:
        service = _load_team_fit_service()

        if service is None:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": "UnifiedTeamFitService yüklenemedi."
            }

        safe_keyword = None

        if keyword and keyword.strip():
            safe_keyword = keyword.strip()

        return service.search_teams(
            keyword=safe_keyword,
            limit=limit
        )

    except Exception as error:
        return {
            "ok": False,
            "count": 0,
            "data": [],
            "message": str(error)
        }


@router.get("/team-fit/analyze")
def analyze_team_fit(
    team_name: Optional[str] = Query(default=None),
    position_need: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    max_market_value: Optional[float] = Query(default=None),
    preferred_age_max: Optional[int] = Query(default=None),
    weight_profile_mode: Optional[str] = Query(default="auto"),
    limit: int = Query(default=30, ge=1, le=100)
):
    try:
        service = _load_team_fit_service()

        if service is None:
            return {
                "ok": False,
                "count": 0,
                "data": [],
                "message": "UnifiedTeamFitService yüklenemedi."
            }

        safe_team_name = None
        safe_position_need = None
        safe_keyword = None
        safe_weight_profile_mode = "auto"

        if team_name and team_name.strip():
            safe_team_name = team_name.strip()

        if position_need and position_need.strip():
            safe_position_need = position_need.strip()

        if keyword and keyword.strip():
            safe_keyword = keyword.strip()

        if weight_profile_mode and weight_profile_mode.strip():
            safe_weight_profile_mode = weight_profile_mode.strip()

        return service.analyze_team_fit(
            team_name=safe_team_name,
            position_need=safe_position_need,
            keyword=safe_keyword,
            max_market_value=max_market_value,
            preferred_age_max=preferred_age_max,
            limit=limit,
            weight_profile_mode=safe_weight_profile_mode
        )

    except Exception as error:
        return {
            "ok": False,
            "count": 0,
            "team_name": team_name,
            "position_need": position_need,
            "keyword": keyword,
            "max_market_value": max_market_value,
            "preferred_age_max": preferred_age_max,
            "weight_profile_mode": weight_profile_mode,
            "data": [],
            "message": str(error)
        }


@router.get("/{player_id}")
def get_player_scout_report(player_id: int):
    try:
        service = UnifiedPlayerReportService()

        report = service.get_player_report(
            player_id=player_id
        )

        return _attach_score_v2_to_report(report)

    except Exception as error:
        return {
            "ok": False,
            "player_id": player_id,
            "profile": None,
            "performance_summary": {},
            "season_stats": [],
            "market_values": [],
            "transfers": [],
            "sources": [],
            "strengths": [],
            "risks": [],
            "decision": {},
            "message": str(error)
        }