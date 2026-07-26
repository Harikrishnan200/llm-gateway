import pytest

from app.core.exceptions import NoProviderAvailableError
from app.policies.base import ProviderCandidate
from app.policies.capability import REQUIRED_CAPABILITY_METADATA_KEY, CapabilityPolicy
from app.schemas.chat import ChatMessage, ChatRequest
from app.schemas.provider import ProviderCapability


def make_request(required_capability: str | None = None) -> ChatRequest:
    metadata = {}
    if required_capability is not None:
        metadata[REQUIRED_CAPABILITY_METADATA_KEY] = required_capability
    return ChatRequest(
        messages=[ChatMessage(role="user", content="hi")], model="m", metadata=metadata
    )


def test_filters_to_candidates_with_required_capability() -> None:
    policy = CapabilityPolicy()
    candidates = [
        ProviderCandidate(name="chat-only", capabilities={ProviderCapability.CHAT}),
        ProviderCandidate(
            name="vision-capable",
            capabilities={ProviderCapability.CHAT, ProviderCapability.VISION},
        ),
    ]

    chosen = policy.select(make_request("vision"), candidates)

    assert chosen == "vision-capable"


def test_raises_when_no_candidate_supports_capability() -> None:
    policy = CapabilityPolicy()
    candidates = [ProviderCandidate(name="chat-only", capabilities={ProviderCapability.CHAT})]

    with pytest.raises(NoProviderAvailableError):
        policy.select(make_request("vision"), candidates)


def test_no_requirement_falls_back_to_lowest_latency() -> None:
    policy = CapabilityPolicy()
    candidates = [
        ProviderCandidate(name="slow", avg_latency_ms=500.0),
        ProviderCandidate(name="fast", avg_latency_ms=10.0),
    ]

    assert policy.select(make_request(), candidates) == "fast"
