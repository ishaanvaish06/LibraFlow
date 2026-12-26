"""Unit tests for SlidingWindowRateLimiter."""

from __future__ import annotations

from unittest.mock import MagicMock

from libflow.api.rate_limiter import SlidingWindowRateLimiter


def test_rate_limiter_in_memory_allows_and_blocks() -> None:
    rl = SlidingWindowRateLimiter(max_requests=2, window_seconds=10)
    assert rl.allow("u1") == (True, 0)
    assert rl.allow("u1") == (True, 0)
    allowed, retry_after = rl.allow("u1")
    assert allowed is False
    assert retry_after >= 1
    assert rl.allow("u2") == (True, 0)


def test_rate_limiter_redis_and_fallback() -> None:
    redis_mock = MagicMock()
    pipe = MagicMock()
    pipe.execute.return_value = [0, 1, 1, True]
    redis_mock.pipeline.return_value = pipe

    rl = SlidingWindowRateLimiter(max_requests=2, window_seconds=10, redis_client=redis_mock)
    assert rl.allow("u1") == (True, 0)

    pipe.execute.return_value = [0, 2, 1, True]
    assert rl.allow("u1") == (False, 10)

    # Fallback when Redis raises
    redis_mock.pipeline.side_effect = ConnectionError("down")
    assert rl.allow("u1") == (True, 0)
