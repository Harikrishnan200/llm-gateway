"""
Per-provider circuit breaker: closed -> open -> half-open -> closed.

Why this exists instead of the one-shot "mark unhealthy" flag RoutingService
used before: that flag never recovered — once a provider failed once, it
stayed excluded from routing for the lifetime of the process. A circuit
breaker adds the two things a real production system needs: (1) it trips
only after a run of consecutive failures, not a single blip, and (2) it
automatically gives the provider another chance after a cooldown, instead
of requiring a restart.

State machine:
  CLOSED     — normal operation. `failure_threshold` consecutive failures
               trips it to OPEN.
  OPEN       — requests are rejected outright. After `reset_timeout_seconds`
               has elapsed, the *next* check transitions to HALF_OPEN.
  HALF_OPEN  — a single trial request is allowed through. Success closes
               the breaker (full reset); failure reopens it immediately
               and restarts the cooldown.

One breaker instance is not thread-safe across true parallelism, but is
safe under asyncio's single-threaded concurrency, which is all this
gateway runs under.
"""

import time
from collections.abc import Callable
from enum import Enum, auto


class CircuitState(Enum):
    CLOSED = auto()
    OPEN = auto()
    HALF_OPEN = auto()


class CircuitBreaker:
    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        reset_timeout_seconds: float = 30.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._failure_threshold = failure_threshold
        self._reset_timeout_seconds = reset_timeout_seconds
        self._monotonic = monotonic
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> CircuitState:
        return self._state

    def allow_request(self) -> bool:
        """Call before attempting a request. Handles the OPEN -> HALF_OPEN
        transition as a side effect of the cooldown having elapsed."""
        if self._state == CircuitState.OPEN:
            assert self._opened_at is not None
            if self._monotonic() - self._opened_at >= self._reset_timeout_seconds:
                self._state = CircuitState.HALF_OPEN
                return True
            return False
        return True

    def record_success(self) -> None:
        self._state = CircuitState.CLOSED
        self._consecutive_failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        if self._state == CircuitState.HALF_OPEN:
            self._trip()
            return

        self._consecutive_failures += 1
        if self._consecutive_failures >= self._failure_threshold:
            self._trip()

    def _trip(self) -> None:
        self._state = CircuitState.OPEN
        self._opened_at = self._monotonic()


class CircuitBreakerRegistry:
    """One CircuitBreaker per provider name, created lazily on first use so
    RoutingService doesn't need to know the full provider list up front."""

    def __init__(
        self,
        *,
        failure_threshold: int = 5,
        reset_timeout_seconds: float = 30.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._failure_threshold = failure_threshold
        self._reset_timeout_seconds = reset_timeout_seconds
        self._monotonic = monotonic
        self._breakers: dict[str, CircuitBreaker] = {}

    def get(self, provider_name: str) -> CircuitBreaker:
        if provider_name not in self._breakers:
            self._breakers[provider_name] = CircuitBreaker(
                failure_threshold=self._failure_threshold,
                reset_timeout_seconds=self._reset_timeout_seconds,
                monotonic=self._monotonic,
            )
        return self._breakers[provider_name]
