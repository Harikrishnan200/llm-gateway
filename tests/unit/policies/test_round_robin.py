from app.policies.base import ProviderCandidate
from app.policies.round_robin import RoundRobinPolicy
from app.schemas.chat import ChatMessage, ChatRequest

REQUEST = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="m")


def make_candidates(*names: str) -> list[ProviderCandidate]:
    return [ProviderCandidate(name=n) for n in names]


def test_cycles_through_candidates_in_order() -> None:
    policy = RoundRobinPolicy()
    candidates = make_candidates("b", "a", "c")

    selections = [policy.select(REQUEST, candidates) for _ in range(4)]

    # Ordered alphabetically internally: a, b, c, then wraps to a
    assert selections == ["a", "b", "c", "a"]


def test_single_candidate_always_chosen() -> None:
    policy = RoundRobinPolicy()
    candidates = make_candidates("only")

    for _ in range(3):
        assert policy.select(REQUEST, candidates) == "only"
