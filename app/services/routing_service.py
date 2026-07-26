"""
RoutingService: orchestrates "handle this chat request" end to end.

This is the Application layer piece that gathers what the Domain layer
(PolicyEngine/policies) needs — the current candidate providers and their
live stats — and calls the chosen adapter via ProviderFactory.

Resilience is layered, each piece with a distinct job:
  - retry_with_backoff gives the *chosen* provider a couple of quick extra
    attempts for a transient failure (e.g. one dropped connection) before
    giving up on it.
  - CircuitBreakerRegistry tracks each provider's failure history across
    requests. Once a provider trips (repeated failures, not just one),
    it's skipped entirely until its cooldown elapses — replacing what used
    to be a one-shot `healthy` flag that never recovered.
  - If the chosen provider is still down after retries, RoutingService
    falls back to the next candidate the breaker allows, up to once per
    registered provider.

Caching (CacheService) is consulted only here, in .route() — never in
.stream(), since there's no meaningful way to replay a cached answer as a
stream. A cache hit short-circuits before any provider/policy involvement,
so it costs nothing beyond one Redis round trip.
"""

from app.core.circuit_breaker import CircuitBreakerRegistry
from app.core.exceptions import (
    NoProviderAvailableError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.core.retry import retry_with_backoff
from app.policies.base import ProviderCandidate
from app.policies.engine import PolicyEngine
from app.providers.base import ProviderPort
from app.providers.factory import ProviderFactory
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.provider import ProviderCapability
from app.services.cache_service import CacheService

# Errors worth retrying (within a provider) and falling back (across
# providers) on. Auth/invalid-request errors are excluded on purpose —
# retrying those wastes a call on a request that's wrong regardless of
# which provider or how many attempts handle it.
RETRYABLE_ERRORS = (ProviderTimeoutError, ProviderUnavailableError, ProviderRateLimitedError)


class RoutingService:
    def __init__(
        self,
        factory: ProviderFactory,
        engine: PolicyEngine,
        cache: CacheService | None = None,
        circuit_breakers: CircuitBreakerRegistry | None = None,
        retry_max_attempts: int = 3,
        retry_base_delay_seconds: float = 0.1,
        retry_max_delay_seconds: float = 2.0,
    ) -> None:
        self._factory = factory
        self._engine = engine
        self._cache = cache
        self._breakers = circuit_breakers or CircuitBreakerRegistry()
        self._retry_max_attempts = retry_max_attempts
        self._retry_base_delay_seconds = retry_base_delay_seconds
        self._retry_max_delay_seconds = retry_max_delay_seconds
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
            candidates = self._selectable_candidates(attempted)
            if not candidates:
                raise NoProviderAvailableError(
                    "All registered providers failed or are unhealthy for this request"
                )

            chosen_name = self._engine.select(request, candidates)
            attempted.add(chosen_name)
            provider = self._factory.get(chosen_name)
            breaker = self._breakers.get(chosen_name)

            async def call_provider(provider: ProviderPort = provider) -> ChatResponse:
                return await provider.chat(request)

            try:
                response = await retry_with_backoff(
                    call_provider,
                    retryable_exceptions=RETRYABLE_ERRORS,
                    max_attempts=self._retry_max_attempts,
                    base_delay_seconds=self._retry_base_delay_seconds,
                    max_delay_seconds=self._retry_max_delay_seconds,
                )
            except RETRYABLE_ERRORS:
                breaker.record_failure()
                continue

            breaker.record_success()
            self._candidates[chosen_name].avg_latency_ms = response.latency_ms
            return response

    def _selectable_candidates(self, attempted: set[str]) -> list[ProviderCandidate]:
        """A candidate is selectable if it hasn't been tried yet this request
        and its circuit breaker currently allows requests through. `healthy`
        on ProviderCandidate is synced from breaker state right before
        selection so policies (pure functions) never need to know breakers
        exist — they just see a bool, same as before."""
        selectable = []
        for candidate in self._candidates.values():
            if candidate.name in attempted:
                continue
            candidate.healthy = self._breakers.get(candidate.name).allow_request()
            if candidate.healthy:
                selectable.append(candidate)
        return selectable
