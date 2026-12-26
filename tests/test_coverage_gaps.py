"""Targeted unit tests for uncovered paths in idempotency, risk_seed, and inmemory storage."""

from __future__ import annotations

import json
import time
from unittest.mock import MagicMock

import numpy as np

from libflow.ai.risk_seed import generate_seed_training_data
from libflow.api.idempotency import IdempotencyStore


def test_generate_seed_training_data_shapes_and_types() -> None:
    X, y = generate_seed_training_data(n_samples=30, random_state=123)
    assert X.shape == (30, 6)
    assert y.shape == (30,)
    assert set(np.unique(y)).issubset({0, 1})


def test_idempotency_store_in_memory_expiry_and_clear() -> None:
    store = IdempotencyStore(ttl_seconds=1)
    assert store.set_in_progress("k1", timeout_seconds=0, user_id="u1") is True
    time.sleep(0.02)
    # Expired entry is cleaned up and returns None
    assert store.get("k1", user_id="u1") is None
    # Can re-acquire after expiry
    assert store.set_in_progress("k1", timeout_seconds=10, user_id="u1") is True
    assert store.set_in_progress("k1", timeout_seconds=10, user_id="u1") is False

    store.set_completed("k1", 200, {"ok": True}, user_id="u1")
    cached = store.get("k1", user_id="u1")
    assert cached == {"status": "COMPLETED", "status_code": 200, "response_body": {"ok": True}}

    store.clear("k1", user_id="u1")
    assert store.get("k1", user_id="u1") is None


def test_idempotency_store_redis_path_and_fallback() -> None:
    redis_mock = MagicMock()
    redis_mock.get.return_value = json.dumps({"status": "COMPLETED", "status_code": 201}).encode()
    redis_mock.set.return_value = True

    store = IdempotencyStore(redis_client=redis_mock, ttl_seconds=60)
    assert store.get("rk", user_id="u1") == {"status": "COMPLETED", "status_code": 201}
    assert store.set_in_progress("rk", timeout_seconds=10, user_id="u1") is True
    store.set_completed("rk", 201, {"id": 1}, user_id="u1")
    store.clear("rk", user_id="u1")
    redis_mock.delete.assert_called_once_with("idemp:u1:rk")

    # Fallback to in-memory when Redis raises
    redis_mock.get.side_effect = ConnectionError("down")
    redis_mock.set.side_effect = ConnectionError("down")
    redis_mock.delete.side_effect = ConnectionError("down")
    assert store.set_in_progress("rk2", timeout_seconds=10) is True
    store.set_completed("rk2", 200, {"ok": True})
    assert store.get("rk2") is not None
    store.clear("rk2")
    assert store.get("rk2") is None
