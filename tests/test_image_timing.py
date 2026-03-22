"""Tests for 38-4: Image timing — render with narration not after, clear stale images.

Images currently render AFTER narration is delivered, and stale images from
previous turns leak through. These tests define the contracts needed to fix both.

AC1: Images render simultaneously with narration, not after
AC2: Stale images from previous turns are discarded/flushed
AC3: turn_id tracking prevents cross-turn image leakage
"""

import asyncio
from pathlib import Path

import pytest

from sidequest.renderer.base import Renderer
from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import RenderQueue
from sidequest.renderer.stale import is_discardable


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class SlowRenderer(Renderer):
    """Renderer that takes a configurable delay — simulates GPU work."""

    def __init__(self, delay: float = 0.3) -> None:
        self._delay = delay

    async def render(self, cue: StageCue) -> RenderResult:
        await asyncio.sleep(self._delay)
        return RenderResult(
            image_path=Path("/dev/null"),
            width=512,
            height=512,
            generation_time_ms=int(self._delay * 1000),
            tier=cue.tier,
            cue=cue,
            worker="slow",
        )

    async def warm_up(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass

    @property
    def name(self) -> str:
        return "slow"

    def supports_tier(self, tier: RenderTier) -> bool:
        return True


# ---------------------------------------------------------------------------
# AC1: Images render simultaneously with narration, not after
# ---------------------------------------------------------------------------


class TestSimultaneousDelivery:
    """Narration and image delivery must be concurrent, not sequential."""

    @pytest.mark.asyncio
    async def test_render_queue_returns_awaitable_for_concurrent_delivery(self):
        """submit() should return a future/event so callers can gather
        narration delivery and image delivery concurrently.

        Currently RenderQueue.submit() returns None — it just enqueues.
        We need a way to await the render result inline so the orchestrator
        can asyncio.gather(send_narration, await_render) instead of
        fire-and-forget.
        """
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="Tavern", turn_id=1)
        future = await queue.submit(cue)

        # submit() must return an awaitable future so the caller can wait
        # for THIS specific render to complete (for concurrent gather).
        assert future is not None, (
            "submit() must return a Future/Event for concurrent delivery"
        )

        await queue.stop()

    @pytest.mark.asyncio
    async def test_submit_with_notify_fires_when_render_completes(self):
        """submit() with notify=True should set an event when the cue's
        render finishes, enabling the caller to gather narration + render."""
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="Forest", turn_id=1)
        future = await queue.submit(cue)

        # The future should resolve once rendering is done
        assert future is not None
        await asyncio.wait_for(future, timeout=2.0)
        assert len(results) == 1

        await queue.stop()


# ---------------------------------------------------------------------------
# AC2: Stale images from previous turns are discarded/flushed
# ---------------------------------------------------------------------------


class TestQueueFlush:
    """RenderQueue must support flushing pending cues when a new turn starts."""

    @pytest.mark.asyncio
    async def test_flush_clears_pending_cues(self):
        """flush() should discard all pending (not-yet-processing) cues."""
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(SlowRenderer(delay=0.5), on_complete=on_complete)
        await queue.start()

        # Submit several cues — first one starts processing immediately,
        # rest are pending in the queue
        for i in range(5):
            await queue.submit(
                StageCue(tier=RenderTier.PORTRAIT, subject=f"Stale {i}", turn_id=1)
            )

        # Let first cue start processing
        await asyncio.sleep(0.05)

        # Flush should clear pending cues (the one being processed may finish)
        await queue.flush()

        # Wait for any in-flight render to complete
        await asyncio.sleep(0.6)
        await queue.stop()

        # At most 1 result (the one already being processed when flush was called)
        assert len(results) <= 1, (
            f"Expected at most 1 result after flush, got {len(results)}"
        )

    @pytest.mark.asyncio
    async def test_flush_method_exists(self):
        """RenderQueue must expose a flush() method."""
        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)
        assert hasattr(queue, "flush"), "RenderQueue must have a flush() method"
        assert callable(getattr(queue, "flush"))


class TestStaleImageDiscard:
    """Stale render results from old turns must not be delivered."""

    @pytest.mark.asyncio
    async def test_all_non_tactical_tiers_discardable_when_stale(self):
        """Every tier except TACTICAL_SKETCH should be discardable when from
        an old turn. Currently only TEXT_OVERLAY is in the discardable set."""
        stale_tiers = [
            RenderTier.SCENE_ILLUSTRATION,
            RenderTier.PORTRAIT,
            RenderTier.LANDSCAPE,
            RenderTier.CARTOGRAPHY,
        ]
        for tier in stale_tiers:
            cue = StageCue(tier=tier, subject="test", turn_id=1)
            result = RenderResult(
                image_path=Path("/dev/null"),
                width=0, height=0,
                generation_time_ms=0,
                tier=tier,
                cue=cue,
                worker="test",
            )
            assert is_discardable(result), (
                f"{tier.value} should be discardable when stale, but is_discardable returned False"
            )

    @pytest.mark.asyncio
    async def test_tactical_sketch_not_discardable(self):
        """TACTICAL_SKETCH should never be discarded — combat context matters."""
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH, subject="Battle map", turn_id=1
        )
        result = RenderResult(
            image_path=Path("/dev/null"),
            width=0, height=0,
            generation_time_ms=0,
            tier=RenderTier.TACTICAL_SKETCH,
            cue=cue,
            worker="test",
        )
        assert not is_discardable(result), (
            "TACTICAL_SKETCH must never be discardable"
        )


# ---------------------------------------------------------------------------
# AC3: turn_id tracking prevents cross-turn image leakage
# ---------------------------------------------------------------------------


class TestTurnIdFiltering:
    """RenderQueue must filter out cues from stale turns."""

    @pytest.mark.asyncio
    async def test_queue_skips_stale_turn_cues_after_advance(self):
        """After advance_turn(new_turn_id), cues with old turn_ids should
        be skipped without rendering or calling on_complete."""
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(SlowRenderer(delay=0.2), on_complete=on_complete)
        await queue.start()

        # Submit cues for turn 1
        for i in range(3):
            await queue.submit(
                StageCue(
                    tier=RenderTier.SCENE_ILLUSTRATION,
                    subject=f"Turn1 scene {i}",
                    turn_id=1,
                )
            )

        # Player acts fast — advance to turn 2 before renders finish
        await asyncio.sleep(0.05)
        queue.advance_turn(2)

        # Submit cue for turn 2
        await queue.submit(
            StageCue(
                tier=RenderTier.SCENE_ILLUSTRATION,
                subject="Turn2 scene",
                turn_id=2,
            )
        )

        # Wait for processing
        await asyncio.sleep(1.0)
        await queue.stop()

        # Only turn 2 results (and possibly the one turn-1 cue already rendering)
        turn2_results = [r for r in results if r.cue.turn_id == 2]
        turn1_results = [r for r in results if r.cue.turn_id == 1]

        assert len(turn2_results) == 1, "Turn 2 cue must be rendered"
        assert len(turn1_results) <= 1, (
            f"At most 1 turn-1 result (in-flight), got {len(turn1_results)}"
        )

    @pytest.mark.asyncio
    async def test_advance_turn_method_exists(self):
        """RenderQueue must expose advance_turn(turn_id) for turn tracking."""
        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)
        assert hasattr(queue, "advance_turn"), (
            "RenderQueue must have an advance_turn() method"
        )
        assert callable(getattr(queue, "advance_turn"))

    @pytest.mark.asyncio
    async def test_current_turn_id_property(self):
        """RenderQueue should expose current_turn_id for introspection."""
        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)

        assert hasattr(queue, "current_turn_id"), (
            "RenderQueue must expose current_turn_id"
        )

        # Initial turn should be 0
        assert queue.current_turn_id == 0

    @pytest.mark.asyncio
    async def test_advance_turn_updates_current_turn_id(self):
        """advance_turn() should update current_turn_id."""
        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)
        queue.advance_turn(5)
        assert queue.current_turn_id == 5

    @pytest.mark.asyncio
    async def test_on_complete_not_called_for_stale_results(self):
        """on_complete must NOT fire for renders whose turn_id < current_turn_id."""
        delivered: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            delivered.append(result)

        queue = RenderQueue(SlowRenderer(delay=0.15), on_complete=on_complete)
        await queue.start()

        # Submit old-turn cue, then immediately advance
        await queue.submit(
            StageCue(tier=RenderTier.PORTRAIT, subject="Old portrait", turn_id=1)
        )
        queue.advance_turn(3)

        # Wait for render to finish
        await asyncio.sleep(0.5)
        await queue.stop()

        stale = [r for r in delivered if r.cue.turn_id < 3]
        assert len(stale) == 0, (
            f"Stale results must not be delivered, got {len(stale)}"
        )
