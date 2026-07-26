"""
RoutingService: orchestrates "handle this chat request" end to end.

This is the Application layer piece that gathers what the Domain layer
(PolicyEngine/policies) needs — the current candidate providers and their
live stats — and calls the chosen adapter via ProviderFactory. It also owns
the fallback behavior: if the chosen provider fails with a retryable error,
it's marked unhealthy and excluded, and the engine is asked again for a
different provider, up to once per registered candidate.

Candidate health/latency tracking here is intentionally simple (updated
from each call's own outcome). It's superseded by a dedicated
HealthMonitorService in a later milestone that probes providers
independently of live traffic; RoutingService will consume that service's
data instead of tracking it locally once that lands.

Caching (CacheService) is consulted only here, in .route() — never in
.stream(), since there's no meaningful way to replay a cached answer as a
stream. A cache hit short-circuits before any provider/policy involvement,
so it costs nothing beyond one Redis round trip.
"""

from app.core.exceptions import (
    NoProviderAvailableError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.policies.base import ProviderCandidate
from app.policies.engine import PolicyEngine
from app.providers.factory import ProviderFactory
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.provider import ProviderCapability
from app.services.cache_service import CacheService

# Errors worth retrying against a different provider. Auth/invalid-request
# errors are excluded on purpose — retrying those against another provider
# wastes a call on a request that's wrong regardless of which provider gets it.
RETRYABLE_ERRORS = (ProviderTimeoutError, ProviderUnavailableError, ProviderRateLimitedError)


class RoutingService:
    def __init__(
        self,
        factory: ProviderFactory,
        engine: PolicyEngine,
        cache: CacheService | None = None,
    ) -> None:
        self._factory = factory
        self._engine = engine
        self._cache = cache
        self._candidates: dict[str, ProviderCandidate] = {}

    def register_provider(
        self,
        name: str,
        capabilities: set[ProviderCapability],
        initial_latency_ms: float = 100.0,
    ) -> None:
        """Called at composition-root/startup time for each enabled provider."""
        self._candidates[name] = ProviderCandidate(
            name=name,
            capabilities=capabilities,
            avg_latency_ms=initial_latency_ms,
        )

    async def route(self, request: ChatRequest) -> ChatResponse:
        if self._cache is not None:
            cached_response = await self._cache.get(request)
            if cached_response is not None:
                return cached_response

        response = await self._route_uncached(request)

        if self._cache is not None:
            await self._cache.set(request, response)

        return response

    async def _route_uncached(self, request: ChatRequest) -> ChatResponse:
        attempted: set[str] = set()

        while True:
            candidates = [c for c in self._candidates.values() if c.name not in attempted]
            if not candidates:
                raise NoProviderAvailableError(
                    "All registered providers failed or are unhealthy for this request"
                )

            chosen_name = self._engine.select(request, candidates)
            attempted.add(chosen_name)
            provider = self._factory.get(chosen_name)

            try:
                response = await provider.chat(request)
            except RETRYABLE_ERRORS:
                self._candidates[chosen_name].healthy = False
                continue

            self._candidates[chosen_name].avg_latency_ms = response.latency_ms
            return response
