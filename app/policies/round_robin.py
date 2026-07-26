"""Cycles through candidates in a stable order, ignoring any live metrics.
The baseline policy: no signal beyond "spread load evenly"."""

from app.policies.base import ProviderCandidate, RoutingPolicy
from app.schemas.chat import ChatRequest


class RoundRobinPolicy(RoutingPolicy):
    def __init__(self) -> None:
        self._next_index = 0

    def select(self, request: ChatRequest, candidates: list[ProviderCandidate]) -> str:
        ordered = sorted(candidates, key=lambda c: c.name)
        chosen = ordered[self._next_index % len(ordered)]
        self._next_index += 1
        return chosen.name
