"""
RoutingPolicy: the strategy interface for "given several viable providers,
pick one."

Kept separate from RoutingService on purpose: a policy is a pure decision
function over data it's handed (no I/O, no provider calls, no DB access),
which is what makes every policy unit-testable with a handful of
ProviderCandidate objects and zero mocking. RoutingService is the outer
orchestrator that gathers those candidates (from health monitoring, config,
circuit breaker state) and calls whichever policy is currently active.

Swapping the active policy (round-robin -> least-latency, etc.) is therefore
a config change handled by PolicyEngine, never a code change here.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.schemas.chat import ChatRequest
from app.schemas.provider import ProviderCapability


@dataclass
class ProviderCandidate:
    """A provider's current standing, as known to the routing engine at
    decision time. Mutable and process-local — this is routing engine state,
    not a wire DTO, so it lives next to the policies that consume it rather
    than in app/schemas."""

    name: str
    capabilities: set[ProviderCapability] = field(default_factory=set)
    healthy: bool = True
    avg_latency_ms: float = 0.0
    cost_per_1k_tokens: float = 0.0


class RoutingPolicy(ABC):
    @abstractmethod
    def select(self, request: ChatRequest, candidates: list[ProviderCandidate]) -> str:
        """Return the chosen provider's name. `candidates` is guaranteed
        non-empty and pre-filtered to healthy providers by PolicyEngine —
        policies never need to check `candidate.healthy` themselves."""
