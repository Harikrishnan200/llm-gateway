"""Analytics endpoints. Cache stats today; routing/cost/latency analytics
join this router once RoutingService/AuditService exist to source them from."""

from fastapi import APIRouter, Depends

from app.api.deps import get_cache_service
from app.middleware.auth import Principal, get_current_principal
from app.schemas.cache import CacheStats
from app.services.cache_service import CacheService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/cache", response_model=CacheStats)
async def cache_stats(
    principal: Principal = Depends(get_current_principal),
    cache: CacheService = Depends(get_cache_service),
) -> CacheStats:
    return await cache.get_stats()
