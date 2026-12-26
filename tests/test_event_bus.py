"""Unit tests for InMemoryEventBus and RedisStreamsEventBus."""

from __future__ import annotations

import json
import threading
import time
from unittest.mock import MagicMock

import pytest

from libflow.distributed.event_bus import InMemoryEventBus, RedisStreamsEventBus


def test_in_memory_event_bus_pub_sub_and_error_isolation() -> None:
    bus = InMemoryEventBus()
    received = []

    def bad_handler(_payload: dict) -> None:
        raise RuntimeError("boom")

    def good_handler(payload: dict) -> None:
        received.append(payload)

    bus.subscribe("book.issued", bad_handler)
    bus.subscribe("book.issued", good_handler)

    msg_id = bus.publish("book.issued", {"copy_id": "C-1"})
    assert msg_id == "mem-1"
    assert received == [{"copy_id": "C-1"}]
    assert len(bus.published_events_history) == 1


def test_redis_streams_event_bus_publish_and_error() -> None:
    client = MagicMock()
    client.xadd.return_value = b"1700000000000-0"
    bus = RedisStreamsEventBus(client, stream_prefix="s:", group_name="g1")

    msg_id = bus.publish("test.topic", {"k": "v"})
    assert msg_id == "1700000000000-0"
    client.xadd.assert_called_once()

    client.xadd.side_effect = ConnectionError("redis down")
    with pytest.raises(ConnectionError):
        bus.publish("test.topic", {"k": "v"})


def test_redis_streams_event_bus_subscribe_consume_and_stop() -> None:
    client = MagicMock()
    done = threading.Event()
    received = []

    def handler(payload: dict) -> None:
        received.append(payload)
        done.set()

    def bad_handler(_payload: dict) -> None:
        raise ValueError("handler failure")

    ready = threading.Event()
    calls = {"n": 0}

    def fake_xreadgroup(*_args, **_kwargs):
        if not ready.wait(timeout=1.0):
            return []
        calls["n"] += 1
        if calls["n"] == 1:
            return [
                (
                    b"s:orders",
                    [
                        (
                            b"1-0",
                            {b"payload": json.dumps({"order_id": 42}).encode()},
                        )
                    ],
                )
            ]
        time.sleep(0.05)
        return []

    client.xreadgroup.side_effect = fake_xreadgroup

    bus = RedisStreamsEventBus(client, stream_prefix="s:", group_name="g1")
    bus.subscribe("orders", bad_handler)
    bus.subscribe("orders", handler)
    ready.set()

    assert done.wait(timeout=2.0)
    bus.stop_consumer()

    assert received == [{"order_id": 42}]
    client.xack.assert_called_with("s:orders", "g1", b"1-0")
