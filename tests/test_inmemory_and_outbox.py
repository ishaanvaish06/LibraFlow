"""Comprehensive unit tests for inmemory repositories and outbox."""

from __future__ import annotations

import threading
import time
from unittest.mock import MagicMock

from libflow.core.book import BookCopy
from libflow.core.branch import LibraryBranch
from libflow.core.factory import BookFactory, UserFactory
from libflow.distributed.event_bus import InMemoryEventBus
from libflow.storage.inmemory import (
    InMemoryBookRepository,
    InMemoryBranchRepository,
    InMemoryCirculationRecordRepository,
    InMemoryUserRepository,
    build_in_memory_repositories,
)
from libflow.storage.outbox import InMemoryOutboxRepository, OutboxRelay


def test_in_memory_book_repository_crud_and_locking() -> None:
    repo = InMemoryBookRepository()
    phys = BookFactory.create_book(format_type="physical", isbn="ISBN-1", title="Book 1")
    copy = BookCopy(copy_id="C-1", book_isbn="ISBN-1", branch_id="BR-1")
    phys.add_copy(copy)

    ebook = BookFactory.create_book(format_type="ebook", isbn="ISBN-2", title="Ebook 1")

    repo.save_book(phys)
    repo.save_book(ebook)
    assert repo.get_book("ISBN-1") is phys
    assert len(repo.list_books()) == 2
    assert repo.count_copies_for_isbn("ISBN-1") == 1
    assert repo.get_copy("C-1") is copy
    assert len(repo.list_copies()) == 1

    copy2 = BookCopy(copy_id="C-2", book_isbn="ISBN-1", branch_id="BR-1")
    repo.save_copy(copy2)
    assert repo.count_copies_for_isbn("ISBN-1") == 2

    with repo.locking_section("C-1"):
        pass

    repo.delete_book("ISBN-1")
    assert repo.get_book("ISBN-1") is None
    assert repo.get_copy("C-1") is None
    repo.delete_book("MISSING")  # no-op


def test_in_memory_user_branch_and_record_repos() -> None:
    book_repo, user_repo, branch_repo, record_repo = build_in_memory_repositories()
    assert isinstance(book_repo, InMemoryBookRepository)
    assert isinstance(user_repo, InMemoryUserRepository)
    assert isinstance(branch_repo, InMemoryBranchRepository)
    assert isinstance(record_repo, InMemoryCirculationRecordRepository)

    user = UserFactory.create_user(
        role="student", user_id="U-1", name="Alice", email="a@b.com", branch_id="BR-1"
    )
    user_repo.save_user(user)
    assert user_repo.user_exists("U-1") is True
    assert user_repo.get_user("U-1") is user
    assert len(user_repo.list_users()) == 1

    branch = LibraryBranch(
        branch_id="BR-1", name="Main", city="Pune", address="1 Rd", phone="123"
    )
    branch_repo.save_branch(branch)
    assert branch_repo.get_branch("BR-1") is branch
    assert len(branch_repo.list_branches()) == 1

    record_repo.save_record({"transaction_id": "T-1", "type": "ISSUE"})
    assert record_repo.count() == 1
    assert record_repo.list_records() == [{"transaction_id": "T-1", "type": "ISSUE"}]


def test_in_memory_outbox_repository_and_relay() -> None:
    outbox = InMemoryOutboxRepository()
    evt1 = outbox.save_event("book.issued", {"copy_id": "C-1"})
    evt2 = outbox.save_event("book.returned", {"copy_id": "C-2"})

    # Non-claiming fetch leaves status PENDING
    pending = outbox.fetch_pending(limit=10, claim=False)
    assert len(pending) == 2

    # Claiming fetch marks PROCESSING
    claimed = outbox.fetch_pending(limit=1, claim=True)
    assert len(claimed) == 1
    assert claimed[0]["event_id"] == evt1["event_id"]

    outbox.mark_published(evt1["event_id"])
    # Retry < 5 returns to PENDING; >= 5 becomes FAILED
    for _ in range(4):
        outbox.mark_failed(evt2["event_id"], "err")
    assert len(outbox.fetch_pending(limit=10, claim=False)) == 1
    outbox.mark_failed(evt2["event_id"], "err5")
    assert len(outbox.fetch_pending(limit=10, claim=False)) == 0


def test_outbox_relay_publish_and_background_loop() -> None:
    outbox = InMemoryOutboxRepository()
    bus = InMemoryEventBus()
    received = []
    done = threading.Event()

    def handler(payload: dict) -> None:
        received.append(payload)
        done.set()

    bus.subscribe("t1", handler)
    outbox.save_event("t1", {"x": 1})

    relay = OutboxRelay(outbox, bus, poll_interval=0.02)
    relay.start()
    assert done.wait(timeout=2.0)
    relay.stop()
    assert received == [{"x": 1}]

    # Failure path in publish_pending_once
    failing_bus = MagicMock()
    failing_bus.publish.side_effect = RuntimeError("broker down")
    outbox.save_event("t1", {"x": 2})
    relay2 = OutboxRelay(outbox, failing_bus, poll_interval=0.02)
    assert relay2.publish_pending_once() == 0
    time.sleep(0.01)
