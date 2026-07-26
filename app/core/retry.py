"""
Exponential backoff with jitter for a single provider call.

This retries within one provider — it's the layer underneath the circuit
breaker, not a replacement for it: a timeout might just be a network blip
worth retrying immediately, but a provider that's actually down should trip
the breaker rather than have RoutingService retry it forever. RoutingService
composes both: retry_with_backoff() gets a few quick attempts against the
chosen provider; if those are all exhausted, the failure is reported to
the circuit breaker and routing falls back to the next candidate.

Jitter (a random fraction of the computed delay) avoids every concurrent
request retrying in lockstep and re-hammering a recovering provider at the
same instant — the "thundering herd" problem.
"""

import asyncio
import random
from collections.abc import Awaitable, Callable


async def retry_with_backoff[T](
    func: Callable[[], Awaitable[T]],
    *,
    retryable_exceptions: tuple[type[Exception], ...],
    max_attempts: int = 3,
    base_delay_seconds: float = 0.1,
    max_delay_seconds: float = 2.0,
) -> T:
    last_exception: Exception | None = None

    for attempt in range(max_attempts):
        try:
            return await func()
        except retryable_exceptions as exc:
            last_exception = exc
            if attempt == max_attempts - 1:
                break
            delay = min(base_delay_seconds * (2**attempt), max_delay_seconds)
            await asyncio.sleep(random.uniform(0, delay))

    assert last_exception is not None
    raise last_exception
