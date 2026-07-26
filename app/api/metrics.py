"""GET /metrics — deliberately NOT under /api/v1 and NOT authenticated.
Prometheus scrapers expect a fixed, well-known path, and metrics scraping
is an infra/ops concern (typically network-isolated at the scrape-config
level), not part of the versioned API surface."""

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

router = APIRouter()


@router.get("/metrics")
async def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
