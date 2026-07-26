from app.policies.base import ProviderCandidate
from app.policies.least_latency import LeastLatencyPolicy
from app.schemas.chat import ChatMessage, ChatRequest

REQUEST = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="m")


def test_selects_candidate_with_lowest_latency() -> None:
    policy = LeastLatencyPolicy()
    candidates = [
        ProviderCandidate(name="slow", avg_latency_ms=500.0),
        ProviderCandidate(name="fast", avg_latency_ms=50.0),
        ProviderCandidate(name="medium", avg_latency_ms=200.0),
    ]

    assert policy.select(REQUEST, candidates) == "fast"


def test_ties_broken_deterministically_by_name() -> None:
    policy = LeastLatencyPolicy()
    candidates = [
        ProviderCandidate(name="zeta", avg_latency_ms=100.0),
        ProviderCandidate(name="alpha", avg_latency_ms=100.0),
    ]

    assert policy.select(REQUEST, candidates) == "alpha"
