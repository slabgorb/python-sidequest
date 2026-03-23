"""Tests for LoreIndexWorker — Story 53-6.

Async background queue for embedding and indexing lore fragments during play.
The worker uses asyncio.Queue to decouple lore production (apply_patch) from
embedding/indexing so the game loop never blocks.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: enqueue() is non-blocking (synchronous, < 1ms per call)
  AC2: Worker loop processes enqueued fragments
  AC3: Error in embed does not crash the worker
  AC4: stop() shuts down cleanly
  AC5: LoreFragment has required fields (covered by existing model tests)
  AC6: create_task is used (not asyncio.run or threading)

Rule-enforcement tests:
  R1: No silent exception swallowing (logging check #1)
  R2: Type annotations at boundaries (check #3)
  R3: Async/await pitfalls — no blocking calls (check #9)
  R4: Resource leaks — task cleanup (check #7)
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from typing import Callable
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.lore.models import LoreFragment
from sidequest.lore.worker import LoreIndexWorker


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fragment(id_: str = "frag-1", content: str = "Test lore.", source: str = "lore_established") -> LoreFragment:
    """Build a minimal LoreFragment for testing."""
    return LoreFragment(
        id=id_,
        source=source,
        content=content,
        token_estimate=len(content.split()),
    )


async def _noop_embed(text: str) -> list[float]:
    """No-op embedding stub — returns a zero vector."""
    return [0.0] * 384


async def _boom_on_second_embed(text: str, *, _counter: dict | None = None) -> list[float]:
    """Embedding that raises on the 2nd call."""
    if _counter is None:
        _counter = {"n": 0}
    _counter["n"] += 1
    if _counter["n"] == 2:
        raise ValueError("Embedding failed on purpose")
    return [0.0] * 384


# ---------------------------------------------------------------------------
# AC1: enqueue() is non-blocking
# ---------------------------------------------------------------------------


class TestEnqueueNonBlocking:
    """AC1: enqueue() must be synchronous and complete in < 1ms per call."""

    def test_enqueue_is_sync(self) -> None:
        """enqueue() is a regular function, not a coroutine."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        assert not asyncio.iscoroutinefunction(worker.enqueue)

    def test_enqueue_1000_under_100ms(self) -> None:
        """Bulk enqueue of 1000 fragments completes in < 100ms without worker running."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        start = time.monotonic()
        for i in range(1000):
            worker.enqueue(_fragment(id_=f"frag-{i}"))
        elapsed = time.monotonic() - start
        assert elapsed < 0.1, f"1000 enqueues took {elapsed:.3f}s — should be < 0.1s"

    def test_enqueue_returns_none(self) -> None:
        """enqueue() has no meaningful return — it's fire-and-forget."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        result = worker.enqueue(_fragment())
        assert result is None

    def test_enqueue_accepts_lore_fragment(self) -> None:
        """enqueue() accepts a LoreFragment, not raw strings or dicts."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        frag = _fragment()
        # Should not raise
        worker.enqueue(frag)


# ---------------------------------------------------------------------------
# AC2: Worker loop processes enqueued fragments
# ---------------------------------------------------------------------------


class TestWorkerProcessing:
    """AC2: After start(), enqueued fragments are embedded and stored."""

    async def test_single_fragment_processed(self) -> None:
        """Enqueue one fragment, verify it gets processed."""
        processed = []

        async def tracking_embed(text: str) -> list[float]:
            processed.append(text)
            return [0.0] * 384

        store = MagicMock()
        store.insert = AsyncMock()

        worker = LoreIndexWorker(embed_fn=tracking_embed, store=store)
        worker.start()
        worker.enqueue(_fragment(content="The dark forest looms."))

        # Wait for processing with timeout
        await asyncio.wait_for(worker.join(), timeout=2.0)

        assert len(processed) == 1
        assert "The dark forest looms." in processed[0]

    async def test_multiple_fragments_all_processed(self) -> None:
        """Enqueue N fragments, all N are processed."""
        n = 10
        processed_ids: list[str] = []

        async def tracking_embed(text: str) -> list[float]:
            return [0.0] * 384

        store = MagicMock()

        async def tracking_insert(fragment, embedding):
            processed_ids.append(fragment.id)

        store.insert = tracking_insert

        worker = LoreIndexWorker(embed_fn=tracking_embed, store=store)
        worker.start()

        for i in range(n):
            worker.enqueue(_fragment(id_=f"frag-{i}"))

        await asyncio.wait_for(worker.join(), timeout=5.0)

        assert len(processed_ids) == n
        assert set(processed_ids) == {f"frag-{i}" for i in range(n)}

    async def test_fragments_processed_in_order(self) -> None:
        """Fragments are processed FIFO — queue order preserved."""
        order: list[str] = []

        async def tracking_embed(text: str) -> list[float]:
            return [0.0] * 384

        store = MagicMock()

        async def tracking_insert(fragment, embedding):
            order.append(fragment.id)

        store.insert = tracking_insert

        worker = LoreIndexWorker(embed_fn=tracking_embed, store=store)
        worker.start()

        ids = ["first", "second", "third"]
        for fid in ids:
            worker.enqueue(_fragment(id_=fid))

        await asyncio.wait_for(worker.join(), timeout=2.0)

        assert order == ids

    async def test_worker_calls_embed_then_store(self) -> None:
        """Processing pipeline: embed the content, then insert fragment + embedding."""
        embed_called = asyncio.Event()
        store_called = asyncio.Event()
        call_order: list[str] = []

        async def tracking_embed(text: str) -> list[float]:
            call_order.append("embed")
            embed_called.set()
            return [1.0] * 384

        store = MagicMock()

        async def tracking_insert(fragment, embedding):
            call_order.append("store")
            store_called.set()

        store.insert = tracking_insert

        worker = LoreIndexWorker(embed_fn=tracking_embed, store=store)
        worker.start()
        worker.enqueue(_fragment())

        await asyncio.wait_for(worker.join(), timeout=2.0)

        assert call_order == ["embed", "store"]


# ---------------------------------------------------------------------------
# AC3: Error in embed does not crash the worker
# ---------------------------------------------------------------------------


class TestErrorResilience:
    """AC3: Embed failures are logged and skipped — worker continues."""

    async def test_error_logged_and_worker_continues(self) -> None:
        """When embed raises, log warning and keep processing."""
        call_count = {"n": 0}
        stored_ids: list[str] = []

        async def flaky_embed(text: str) -> list[float]:
            call_count["n"] += 1
            if call_count["n"] == 2:
                raise ValueError("Embedding model exploded")
            return [0.0] * 384

        store = MagicMock()

        async def tracking_insert(fragment, embedding):
            stored_ids.append(fragment.id)

        store.insert = tracking_insert

        worker = LoreIndexWorker(embed_fn=flaky_embed, store=store)
        worker.start()

        worker.enqueue(_fragment(id_="ok-1"))
        worker.enqueue(_fragment(id_="boom"))
        worker.enqueue(_fragment(id_="ok-3"))

        await asyncio.wait_for(worker.join(), timeout=3.0)

        # First and third succeed, second is skipped
        assert "ok-1" in stored_ids
        assert "boom" not in stored_ids
        assert "ok-3" in stored_ids

    async def test_error_is_logged_at_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        """Failed embed logs a warning (not debug, not silent)."""
        call_count = {"n": 0}

        async def always_fail(text: str) -> list[float]:
            call_count["n"] += 1
            raise RuntimeError("oops")

        store = MagicMock()
        store.insert = AsyncMock()

        worker = LoreIndexWorker(embed_fn=always_fail, store=store)
        worker.start()
        worker.enqueue(_fragment(id_="fail-1"))

        # Give the worker time to process
        await asyncio.sleep(0.2)
        await worker.stop()

        warning_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(warning_records) >= 1, "Expected at least one warning log for embed failure"

    async def test_store_error_also_handled(self) -> None:
        """If store.insert raises, worker still continues."""
        stored_ids: list[str] = []
        call_count = {"n": 0}

        async def good_embed(text: str) -> list[float]:
            return [0.0] * 384

        store = MagicMock()

        async def flaky_insert(fragment, embedding):
            call_count["n"] += 1
            if call_count["n"] == 1:
                raise IOError("Disk full")
            stored_ids.append(fragment.id)

        store.insert = flaky_insert

        worker = LoreIndexWorker(embed_fn=good_embed, store=store)
        worker.start()

        worker.enqueue(_fragment(id_="store-fail"))
        worker.enqueue(_fragment(id_="store-ok"))

        await asyncio.wait_for(worker.join(), timeout=3.0)

        assert "store-ok" in stored_ids


# ---------------------------------------------------------------------------
# AC4: stop() shuts down cleanly
# ---------------------------------------------------------------------------


class TestCleanShutdown:
    """AC4: stop() cancels the background task without warnings."""

    async def test_stop_completes(self) -> None:
        """stop() awaitable and completes without error."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        await worker.stop()
        # Should not raise

    async def test_stop_after_processing(self) -> None:
        """Process a fragment, then stop cleanly."""
        store = MagicMock()
        store.insert = AsyncMock()

        worker = LoreIndexWorker(embed_fn=_noop_embed, store=store)
        worker.start()
        worker.enqueue(_fragment())
        await asyncio.wait_for(worker.join(), timeout=2.0)
        await worker.stop()

    async def test_task_is_done_after_stop(self) -> None:
        """After stop(), the internal asyncio.Task is done."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        await worker.stop()

        # The worker should expose some way to check task state
        assert not worker.is_running()

    async def test_double_stop_is_safe(self) -> None:
        """Calling stop() twice does not raise."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        await worker.stop()
        await worker.stop()  # Should not raise

    async def test_stop_without_start_is_safe(self) -> None:
        """Calling stop() before start() does not raise."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        await worker.stop()  # Should not raise

    async def test_no_pending_task_warnings(self) -> None:
        """stop() suppresses CancelledError — no asyncio warnings."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        # Enqueue something so the task is actively waiting
        worker.enqueue(_fragment())
        await asyncio.sleep(0.05)
        # stop() should handle CancelledError internally
        await worker.stop()


# ---------------------------------------------------------------------------
# AC6: create_task is used (not asyncio.run or threading)
# ---------------------------------------------------------------------------


class TestAsyncioDesign:
    """AC6: Worker uses asyncio.create_task, not threads."""

    def test_start_is_not_coroutine(self) -> None:
        """start() is a regular method that calls create_task internally."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        # start() should be sync (it calls create_task which needs a running loop)
        # but the method itself should not be a coroutine
        assert not asyncio.iscoroutinefunction(worker.start)

    def test_no_threading_import_in_worker(self) -> None:
        """worker.py must not use threading or concurrent.futures."""
        import sidequest.lore.worker as worker_module
        source = inspect.getsource(worker_module)
        assert "threading.Thread" not in source
        assert "concurrent.futures" not in source
        assert "asyncio.run(" not in source

    def test_run_loop_is_coroutine(self) -> None:
        """_run_loop must be an async method."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        assert asyncio.iscoroutinefunction(worker._run_loop)


# ---------------------------------------------------------------------------
# Rule enforcement: Python review checklist
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests enforcing project Python review checklist rules."""

    # R1: No silent exception swallowing (check #1)
    async def test_error_not_silently_swallowed(self, caplog: pytest.LogCaptureFixture) -> None:
        """Errors must be logged at WARNING or above, never silently passed."""
        async def fail_embed(text: str) -> list[float]:
            raise RuntimeError("kaboom")

        store = MagicMock()
        store.insert = AsyncMock()

        with caplog.at_level(logging.DEBUG, logger="sidequest.lore.worker"):
            worker = LoreIndexWorker(embed_fn=fail_embed, store=store)
            worker.start()
            worker.enqueue(_fragment())
            await asyncio.sleep(0.2)
            await worker.stop()

        # Must have at least one WARNING+ record — not just debug
        warning_plus = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert warning_plus, "Error was silently swallowed or logged at debug only"

    # R2: Type annotations at boundaries (check #3)
    def test_public_methods_have_type_annotations(self) -> None:
        """Public methods must have return type annotations."""
        public_methods = ["enqueue", "start", "stop", "is_running"]
        for method_name in public_methods:
            method = getattr(LoreIndexWorker, method_name, None)
            if method is None:
                pytest.fail(f"Missing method: {method_name}")
            hints = getattr(method, "__annotations__", {})
            assert "return" in hints, (
                f"{method_name}() missing return type annotation"
            )

    # R3: No blocking calls in async (check #9)
    def test_no_blocking_calls_in_async_code(self) -> None:
        """_run_loop must not contain time.sleep or blocking I/O."""
        import sidequest.lore.worker as worker_module
        source = inspect.getsource(worker_module)
        assert "time.sleep" not in source, "Blocking time.sleep found in async worker"

    # R4: embed_fn is injectable (constructor arg)
    def test_embed_fn_injectable(self) -> None:
        """Worker accepts embed_fn as a constructor parameter."""
        custom_calls: list[str] = []

        async def custom_embed(text: str) -> list[float]:
            custom_calls.append(text)
            return [0.0] * 384

        worker = LoreIndexWorker(embed_fn=custom_embed)
        # Worker was constructed — embed_fn accepted
        assert worker is not None

    # R5: store is injectable (constructor arg)
    def test_store_injectable(self) -> None:
        """Worker accepts store as a constructor parameter."""
        store = MagicMock()
        worker = LoreIndexWorker(embed_fn=_noop_embed, store=store)
        assert worker is not None


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    async def test_enqueue_after_stop_does_not_crash(self) -> None:
        """Enqueuing after stop should not raise (fragment is just dropped or queued)."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        await worker.stop()
        # Should not raise — behavior is undefined but must not crash
        worker.enqueue(_fragment())

    async def test_empty_content_fragment(self) -> None:
        """Fragment with empty content is still processed (embed decides what to do)."""
        stored: list[str] = []

        async def tracking_embed(text: str) -> list[float]:
            return [0.0] * 384

        store = MagicMock()

        async def tracking_insert(fragment, embedding):
            stored.append(fragment.id)

        store.insert = tracking_insert

        worker = LoreIndexWorker(embed_fn=tracking_embed, store=store)
        worker.start()
        worker.enqueue(_fragment(id_="empty", content=""))
        await asyncio.wait_for(worker.join(), timeout=2.0)
        assert "empty" in stored

    async def test_join_with_no_pending_work(self) -> None:
        """join() returns immediately when the queue is empty."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        worker.start()
        # No enqueue — join should return quickly
        await asyncio.wait_for(worker.join(), timeout=1.0)
        await worker.stop()

    def test_worker_uses_asyncio_queue(self) -> None:
        """Internal queue is asyncio.Queue, not a threading queue."""
        worker = LoreIndexWorker(embed_fn=_noop_embed)
        assert isinstance(worker._queue, asyncio.Queue)
