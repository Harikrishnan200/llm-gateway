"""
POST /chat — the actual product surface. Everything built so far (auth,
routing policies, provider adapters, caching, retry, circuit breaker)
exists to make this one endpoint work correctly under failure.

Authentication is required (any role) but not yet role-restricted — RBAC
gating of specific models/providers is an admin-policy concern for a later
milestone, not something this endpoint decides on its own.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_routing_service
from app.core.exceptions import NoProviderAvailableError, ProviderError
from app.metrics.prometheus import (
    cache_requests_total,
    provider_requests_total,
    provider_tokens_total,
)
from app.middleware.auth import Principal, get_current_principal
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.routing_service import RoutingService

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    principal: Principal = Depends(get_current_principal),
    routing_service: RoutingService = Depends(get_routing_service),
) -> ChatResponse:
    try:
        response = await routing_service.route(request)
    except NoProviderAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except ProviderError as exc:
        # Auth/invalid-request errors are deliberately not retried or
        # fallen-back-on by RoutingService (see RETRYABLE_ERRORS), so they
        # reach here directly. 502: the gateway's upstream rejected the
        # request, which is a distinct failure mode from "no provider was
        # available at all" (503) or a malformed request from the caller.
        #
        # KNOWN LIMITATION: a "bad model" error is often provider-specific
        # (the model exists on a different provider) rather than truly
        # invalid everywhere, but today's routing policies have no concept
        # of which providers support which model names, so there's no
        # signal to fall back on — this is a real gap, not an oversight,
        # and belongs in a future "model registry" / capability-routing
        # milestone rather than a quick patch here.
        provider_requests_total.labels(provider=exc.provider, outcome="error").inc()
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    provider_requests_total.labels(provider=response.provider, outcome="success").inc()
    provider_tokens_total.labels(provider=response.provider, token_type="prompt").inc(
        response.usage.prompt_tokens
    )
    provider_tokens_total.labels(provider=response.provider, token_type="completion").inc(
        response.usage.completion_tokens
    )
    cache_requests_total.labels(result="hit" if response.cached else "miss").inc()

    return response
