from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerRegistry, CircuitState


class FakeClock:
    def __init__(self, start: float = 0.0) -> None:
        self.now = start

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def __call__(self) -> float:
        return self.now


def test_starts_closed_and_allows_requests() -> None:
    breaker = CircuitBreaker()
    assert breaker.state == CircuitState.CLOSED
    assert breaker.allow_request() is True


def test_trips_open_after_consecutive_failures_reach_threshold() -> None:
    breaker = CircuitBreaker(failure_threshold=3)

    breaker.record_failure()
    breaker.record_failure()
    assert breaker.state == CircuitState.CLOSED

    breaker.record_failure()
    assert breaker.state == CircuitState.OPEN


def test_success_resets_consecutive_failure_count() -> None:
    breaker = CircuitBreaker(failure_threshold=3)

    breaker.record_failure()
    breaker.record_failure()
    breaker.record_success()
    breaker.record_failure()
    breaker.record_failure()

    # Only 2 consecutive failures since the reset — shouldn't trip yet.
    assert breaker.state == CircuitState.CLOSED


def test_open_breaker_rejects_requests_before_cooldown_elapses() -> None:
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout_seconds=10.0, monotonic=clock)

    breaker.record_failure()
    assert breaker.state == CircuitState.OPEN
    assert breaker.allow_request() is False

    clock.advance(5.0)
    assert breaker.allow_request() is False


def test_open_breaker_transitions_to_half_open_after_cooldown() -> None:
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout_seconds=10.0, monotonic=clock)

    breaker.record_failure()
    clock.advance(10.0)

    assert breaker.allow_request() is True
    assert breaker.state == CircuitState.HALF_OPEN


def test_half_open_success_closes_the_breaker() -> None:
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout_seconds=10.0, monotonic=clock)

    breaker.record_failure()
    clock.advance(10.0)
    breaker.allow_request()  # transitions to HALF_OPEN
    breaker.record_success()

    assert breaker.state == CircuitState.CLOSED
    assert breaker.allow_request() is True


def test_half_open_failure_reopens_immediately() -> None:
    clock = FakeClock()
    breaker = CircuitBreaker(failure_threshold=1, reset_timeout_seconds=10.0, monotonic=clock)

    breaker.record_failure()
    clock.advance(10.0)
    breaker.allow_request()  # transitions to HALF_OPEN
    breaker.record_failure()

    assert breaker.state == CircuitState.OPEN
    assert breaker.allow_request() is False


def test_registry_returns_same_breaker_instance_per_provider() -> None:
    registry = CircuitBreakerRegistry()

    assert registry.get("groq") is registry.get("groq")
    assert registry.get("groq") is not registry.get("claude")
