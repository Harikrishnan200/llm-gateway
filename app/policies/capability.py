"""
Routes based on what a request needs, not just what's available.

The required capability is read from `request.metadata["required_capability"]`
(e.g. "vision", "function_calling") — the API layer sets this based on the
incoming request shape (e.g. image content present -> "vision"). If no
requirement is set, any candidate qualifies and this degrades to picking
the lowest-latency match, so it composes cleanly with LeastLatencyPolicy
instead of needing its own arbitrary tie-break rule.
"""

from app.core.exceptions import NoProviderAvailableError
from app.policies.base import ProviderCandidate, RoutingPolicy
from app.schemas.chat import ChatRequest
from app.schemas.provider import ProviderCapability

REQUIRED_CAPABILITY_METADATA_KEY = "required_capability"


class CapabilityPolicy(RoutingPolicy):
    def select(self, request: ChatRequest, candidates: list[ProviderCandidate]) -> str:
        required = request.metadata.get(REQUIRED_CAPABILITY_METADATA_KEY)

        if required is None:
            qualifying = candidates
        else:
            capability = ProviderCapability(required)
            qualifying = [c for c in candidates if capability in c.capabilities]

        if not qualifying:
            raise NoProviderAvailableError(
                f"No provider supports required capability '{required}'"
            )

        chosen = min(qualifying, key=lambda c: (c.avg_latency_ms, c.name))
        return chosen.name
