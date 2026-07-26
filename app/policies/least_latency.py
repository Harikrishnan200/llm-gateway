"""Picks whichever candidate currently has the lowest observed average
latency. Reacts to real provider performance rather than a fixed rotation."""

from app.policies.base import ProviderCandidate, RoutingPolicy
from app.schemas.chat import ChatRequest


class LeastLatencyPolicy(RoutingPolicy):
    def select(self, request: ChatRequest, candidates: list[ProviderCandidate]) -> str:
        # Tie-break on name so behavior is deterministic in tests and audit logs.
        chosen = min(candidates, key=lambda c: (c.avg_latency_ms, c.name))
        return chosen.name
