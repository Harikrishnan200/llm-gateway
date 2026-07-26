import pytest

from app.core.exceptions import NoProviderAvailableError
from app.policies.base import ProviderCandidate
from app.policies.engine import PolicyEngine
from app.policies.least_latency import LeastLatencyPolicy
from app.policies.round_robin import RoundRobinPolicy
from app.schemas.chat import ChatMessage, ChatRequest

REQUEST = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="m")


def test_filters_out_unhealthy_candidates_before_delegating() -> None:
    engine = PolicyEngine(LeastLatencyPolicy())
    candidates = [
        ProviderCandidate(name="down", avg_latency_ms=1.0, healthy=False),
        ProviderCandidate(name="up", avg_latency_ms=999.0, healthy=True),
    ]

    assert engine.select(REQUEST, candidates) == "up"


def test_raises_when_all_candidates_unhealthy() -> None:
    engine = PolicyEngine(LeastLatencyPolicy())
    candidates = [ProviderCandidate(name="down", healthy=False)]

    with pytest.raises(NoProviderAvailableError):
        engine.select(REQUEST, candidates)


def test_set_policy_swaps_active_strategy_at_runtime() -> None:
    engine = PolicyEngine(RoundRobinPolicy())
    candidates = [
        ProviderCandidate(name="slow", avg_latency_ms=500.0),
        ProviderCandidate(name="fast", avg_latency_ms=1.0),
    ]

    engine.set_policy(LeastLatencyPolicy())

    assert engine.active_policy.__class__ is LeastLatencyPolicy
    assert engine.select(REQUEST, candidates) == "fast"
