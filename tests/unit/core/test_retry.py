import pytest

from app.core.exceptions import ProviderInvalidRequestError, ProviderTimeoutError
from app.core.retry import retry_with_backoff


async def test_returns_result_on_first_success() -> None:
    calls = 0

    async def func():
        nonlocal calls
        calls += 1
        return "ok"

    result = await retry_with_backoff(func, retryable_exceptions=(ProviderTimeoutError,))

    assert result == "ok"
    assert calls == 1


async def test_retries_on_retryable_exception_then_succeeds() -> None:
    calls = 0

    async def func():
        nonlocal calls
        calls += 1
        if calls < 3:
            raise ProviderTimeoutError("p", "timed out")
        return "ok"

    result = await retry_with_backoff(
        func,
        retryable_exceptions=(ProviderTimeoutError,),
        max_attempts=3,
        base_delay_seconds=0.001,
        max_delay_seconds=0.005,
    )

    assert result == "ok"
    assert calls == 3


async def test_raises_after_exhausting_all_attempts() -> None:
    calls = 0

    async def func():
        nonlocal calls
        calls += 1
        raise ProviderTimeoutError("p", "always fails")

    with pytest.raises(ProviderTimeoutError):
        await retry_with_backoff(
            func,
            retryable_exceptions=(ProviderTimeoutError,),
            max_attempts=3,
            base_delay_seconds=0.001,
            max_delay_seconds=0.005,
        )

    assert calls == 3


async def test_does_not_retry_non_retryable_exception() -> None:
    calls = 0

    async def func():
        nonlocal calls
        calls += 1
        raise ProviderInvalidRequestError("p", "bad request")

    with pytest.raises(ProviderInvalidRequestError):
        await retry_with_backoff(func, retryable_exceptions=(ProviderTimeoutError,))

    assert calls == 1
