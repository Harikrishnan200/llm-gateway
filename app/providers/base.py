"""
ProviderPort: the single contract every LLM provider adapter must implement.

This is the seam in the whole architecture. Routing, caching, retries, and
the circuit breaker are all written against this interface and must never
import a concrete adapter (GeminiAdapter, ClaudeAdapter, ...) directly —
they receive one via the ProviderFactory. That's what makes "add a 6th
provider" a change confined entirely to app/providers/, and what makes
routing logic testable with a fake adapter instead of real API calls.

Adapters are expected to:
  - translate ChatRequest/EmbeddingRequest into their SDK's native shape
  - translate the SDK's response back into ChatResponse/EmbeddingResponse
  - raise the app.core.exceptions hierarchy on failure, never a raw SDK
    exception, so upstream retry/circuit-breaker logic can reason about
    failure *meaning* generically across all five providers
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    StreamChunk,
)
from app.schemas.provider import ProviderCapability, ProviderHealth


class ProviderPort(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Stable identifier used in routing config, metrics labels, and audit logs."""

    @property
    @abstractmethod
    def capabilities(self) -> set[ProviderCapability]:
        """What this provider can do — drives capability-based routing."""

    @abstractmethod
    async def chat(self, request: ChatRequest) -> ChatResponse: ...

    @abstractmethod
    def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        """Yields incremental chunks. Implementations must still raise from the
        app.core.exceptions hierarchy on failure, including mid-stream."""

    @abstractmethod
    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse: ...

    @abstractmethod
    async def health_check(self) -> ProviderHealth:
        """Cheap liveness probe used by the health monitor service, independent
        of whether any real traffic has been routed to this provider recently."""
