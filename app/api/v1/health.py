"""Liveness/readiness endpoint. Kept dependency-free for now — routing/provider
health checks land here in a later milestone once those components exist."""

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
