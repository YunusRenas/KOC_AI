from fastapi import APIRouter, Query

from unified_player_compare_service import UnifiedPlayerCompareService


router = APIRouter(
    prefix="/api/v1/unified/compare",
    tags=["Unified Player Compare"]
)


@router.get("/health")
def player_compare_health():
    return {
        "ok": True,
        "module": "Unified Player Compare API",
        "message": "Oyuncu karşılaştırma endpointleri aktif."
    }


@router.get("/candidates")
def search_compare_candidates(
    keyword: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500)
):
    service = UnifiedPlayerCompareService()

    return service.search_players_for_compare(
        keyword=keyword,
        limit=limit
    )


@router.get("/profile/{player_id}")
def get_compare_player_profile(player_id: int):
    service = UnifiedPlayerCompareService()

    player = service.get_player_compare_profile(
        player_id=player_id
    )

    if not player:
        return {
            "ok": False,
            "player": None,
            "message": "Oyuncu bulunamadı."
        }

    return {
        "ok": True,
        "player": player,
        "message": "Karşılaştırma oyuncu profili getirildi."
    }


@router.get("/compare")
def compare_two_players(
    player_1_id: int = Query(..., ge=1),
    player_2_id: int = Query(..., ge=1)
):
    service = UnifiedPlayerCompareService()

    return service.compare_players(
        player_1_id=player_1_id,
        player_2_id=player_2_id
    )