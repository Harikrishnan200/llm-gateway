"""
PolicyEngine: the single entry point routing calls into.

Two responsibilities kept here rather than in individual policies:
  1. Filtering out unhealthy candidates — every policy would otherwise need
     to reimplement this check, and a policy author could forget it.
  2. Holding the *active* policy as swappable state, so an admin action
     ("switch to least-latency") is one method call, not a restart.

Policies themselves stay dumb strategies operating only on pre-filtered,
healthy candidates.
"""

from app.core.exceptions import NoProviderAvailableError
from app.policies.base import ProviderCandidate, RoutingPolicy
from app.schemas.chat import ChatRequest


class PolicyEngine:
    def __init__(self, policy: RoutingPolicy) -> None:
        self._policy = policy

    def set_policy(self, policy: RoutingPolicy) -> None:
        self._policy = policy

    @property
    def active_policy(self) -> RoutingPolicy:
        return self._policy

    def select(self, request: ChatRequest, candidates: list[ProviderCandidate]) -> str:
        healthy = [c for c in candidates if c.healthy]
        if not healthy:
            raise NoProviderAvailableError("No healthy provider available for this request")
        return self._policy.select(request, healthy)
